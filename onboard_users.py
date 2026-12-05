#!/usr/bin/env python3
"""
Cross-platform Google Workspace user onboarding script powered by GAM7.
Uses Python 3 standard library only (no pip install required).
"""

import argparse
import csv
import html
import json
import os
import re
import secrets
import shutil
import string
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

KNOWN_COLUMNS = {
    "FirstName",
    "LastName",
    "PersonalEmail",
    "OrgUnit",
    "Groups",
    "SecondaryEmail",
    "Phone",
    "RecoveryPhone",
    "Address",
    "JobTitle",
    "Department",
}


def find_gam(custom_path: str | None = None) -> str:
    if custom_path:
        if Path(custom_path).is_file():
            return custom_path
        sys.exit(f"Error: Specified GAM binary not found: {custom_path}")
    gam_bin = shutil.which("gam") or shutil.which("gam.exe")
    if not gam_bin:
        sys.exit("Error: 'gam' (or 'gam.exe') not found in PATH. Install GAM7 or pass --gam-path.")
    return gam_bin


def run_gam(gam_bin: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [gam_bin, *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def sanitize_for_email(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9._-]", "", ascii_text)


def normalize_ou(ou: str) -> str:
    ou = ou.strip()
    if not ou:
        return ""
    return ou if ou.startswith("/") else f"/{ou}"


def generate_password(length: int = 14) -> str:
    symbols = "!@#%^*"
    alphabet = string.ascii_letters + string.digits + symbols
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(symbols),
    ]
    rest = [secrets.choice(alphabet) for _ in range(max(length - len(required), 4))]
    chars = required + rest
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def log_event(log_file: Path, message: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(f"{timestamp} - {message}\n")


def get_active_domain(gam_bin: str) -> str:
    res = run_gam(gam_bin, ["info", "domain"])
    if res.returncode != 0:
        return ""
    for line in res.stdout.splitlines():
        if line.strip().startswith("Primary Domain:"):
            return line.split(":", 1)[1].strip()
    return ""


def detect_sender_mode(gam_bin: str, shared_email: str) -> str:
    if run_gam(gam_bin, ["info", "user", shared_email]).returncode == 0:
        return "mailbox"
    if run_gam(gam_bin, ["info", "group", shared_email]).returncode == 0:
        return "group"
    sys.exit(f"Error: '{shared_email}' was not found as a Workspace user or Google Group.")


def verify_ou_exists(gam_bin: str, org_unit: str) -> bool:
    if org_unit == "/":
        return True
    return run_gam(gam_bin, ["info", "org", org_unit]).returncode == 0


def user_exists(gam_bin: str, email: str) -> bool:
    return run_gam(gam_bin, ["info", "user", email]).returncode == 0


def render_template(template_text: str, first_name: str, email: str, password: str) -> str:
    safe_first = html.escape(first_name, quote=False)
    return (
        template_text.replace("{{FIRST_NAME}}", safe_first)
        .replace("{{EMAIL}}", email)
        .replace("{{PASSWORD}}", password)
    )


def build_create_user_args(
    new_email: str,
    first_name: str,
    last_name: str,
    temp_password: str,
    org_unit: str,
    recovery_email: str,
    row: dict[str, str],
) -> list[str]:
    args = [
        "create",
        "user",
        new_email,
        "firstname",
        first_name,
        "lastname",
        last_name,
        "password",
        temp_password,
        "org",
        org_unit,
        "changepassword",
        "on",
    ]
    if recovery_email:
        args += ["recoveryemail", recovery_email]

    phone = row.get("Phone", "").strip()
    if phone:
        args += ["phone", "type", "work", "value", phone]

    recovery_phone = row.get("RecoveryPhone", "").strip()
    if recovery_phone:
        args += ["recoveryphone", recovery_phone]

    address = row.get("Address", "").strip()
    if address:
        args += ["address", "type", "work", "unstructured", address]

    job_title = row.get("JobTitle", "").strip()
    department = row.get("Department", "").strip()
    if job_title or department:
        args.append("organization")
        if job_title:
            args += ["title", job_title]
        if department:
            args += ["department", department]
        args.append("primary")

    return args


def main() -> None:
    parser = argparse.ArgumentParser(description="Modular Google Workspace Onboarding via GAM7")
    parser.add_argument("--config", required=True, help="Path to organization JSON config file")
    parser.add_argument("--csv", required=True, help="Path to user onboarding CSV file")
    parser.add_argument("--dry-run", action="store_true", help="Validate everything without making changes")
    parser.add_argument("--gam-path", default=None, help="Optional explicit path to gam / gam.exe")
    args = parser.parse_args()

    config_path = Path(args.config)
    csv_path = Path(args.csv)
    if not config_path.is_file():
        sys.exit(f"Error: Config file not found: {config_path}")
    if not csv_path.is_file():
        sys.exit(f"Error: CSV file not found: {csv_path}")

    with config_path.open("r", encoding="utf-8") as fh:
        config = json.load(fh)

    org_name = config["org_name"]
    domain = config["domain"]
    shared_email = config["shared_email"]
    fallback_admin = config["fallback_admin_email"]
    email_subject = config.get("email_subject", f"Welcome to {org_name} - Login Instructions")
    template_path = Path(config.get("template_file", "templates/welcome_email.html"))
    log_file = Path(config.get("log_file", "onboarding.log"))
    required_columns = config.get("required_columns", ["FirstName", "LastName", "PersonalEmail"])
    default_ou = normalize_ou(config["default_ou"]) if config.get("default_ou") else ""
    use_personal_as_recovery = config.get("use_personal_as_recovery", True)
    it_notify_mode = config.get("it_notify_mode", "bcc").lower()  # "bcc", "cc", or "none"
    skip_existing = config.get("skip_existing_users", True)

    if not template_path.is_file():
        sys.exit(f"Error: HTML template not found: {template_path}")
    template_text = template_path.read_text(encoding="utf-8")

    # 1. Pre-flight GAM & Domain Verification
    gam_bin = find_gam(args.gam_path or config.get("gam_path"))
    active_domain = get_active_domain(gam_bin)
    if active_domain != domain:
        sys.exit(
            f"Error: Active GAM domain is '{active_domain or 'unknown'}', expected '{domain}'.\n"
            "Switch GAM profile (e.g., 'gam select <profile> save') and try again."
        )

    # 2. Detect Sender Mode
    sender_mode = detect_sender_mode(gam_bin, shared_email)
    if sender_mode == "mailbox":
        print(f"Sender mode: Direct mailbox ({shared_email})")
    else:
        notify_desc = f"{it_notify_mode.upper()} -> {shared_email}" if it_notify_mode in {"bcc", "cc"} else "No IT copy"
        print(f"Sender mode: Admin ({fallback_admin}) | Reply-To -> {shared_email} | {notify_desc}")

    # 3. Load CSV & Validate Headers
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh, restval="")
        headers = [h.strip() for h in (reader.fieldnames or []) if h]
        reader.fieldnames = headers

        missing_headers = [col for col in required_columns if col not in headers]
        if missing_headers:
            sys.exit(f"Error: Missing required CSV column(s): {', '.join(missing_headers)}")

        unknown_headers = [col for col in headers if col not in KNOWN_COLUMNS]
        if unknown_headers:
            print(f"WARNING: Unrecognized CSV column(s) will be ignored: {', '.join(unknown_headers)}")

        rows = [
            {k: (v.strip() if isinstance(v, str) else "") for k, v in row.items() if k}
            for row in reader
            if any((v or "").strip() for v in row.values())
        ]

    if not rows:
        sys.exit("No user rows found in CSV.")

    # 4. Batch-Validate All Unique OUs Up Front
    unique_ous = set()
    if default_ou:
        unique_ous.add(default_ou)
    for row in rows:
        ou_val = normalize_ou(row.get("OrgUnit", ""))
        if ou_val:
            unique_ous.add(ou_val)

    ou_validity = {ou: verify_ou_exists(gam_bin, ou) for ou in sorted(unique_ous)}
    for ou, is_valid in ou_validity.items():
        if not is_valid:
            print(f"WARNING: OU '{ou}' does not exist in {domain}. Rows targeting it will be skipped.")

    print(f"Starting onboarding for {org_name} ({len(rows)} rows | Dry Run: {args.dry_run})...\n")

    # 5. Process Rows
    for idx, row in enumerate(rows, start=2):
        missing_vals = [col for col in required_columns if not row.get(col)]
        if missing_vals:
            print(f"Row {idx} ERROR: Missing required value(s): {', '.join(missing_vals)}. Skipping.")
            if not args.dry_run:
                log_event(log_file, f"FAILED MISSING FIELDS (Row {idx}): {', '.join(missing_vals)}")
            continue

        first_name = row["FirstName"]
        last_name = row["LastName"]
        personal_email = row["PersonalEmail"]

        clean_first = sanitize_for_email(first_name)
        clean_last = sanitize_for_email(last_name)
        new_email = f"{clean_first}.{clean_last}@{domain}"

        # Resolve OU (strict when default_ou is empty/null)
        org_unit = normalize_ou(row.get("OrgUnit", "")) or default_ou
        if not org_unit:
            print(f"Row {idx} ERROR: Missing OrgUnit for {new_email} and no default_ou configured. Skipping.")
            if not args.dry_run:
                log_event(log_file, f"FAILED MISSING OU: {new_email} ({personal_email})")
            continue
        if not ou_validity.get(org_unit, False):
            print(f"Row {idx} ERROR: Invalid OU '{org_unit}' for {new_email}. Skipping.")
            if not args.dry_run:
                log_event(log_file, f"FAILED INVALID OU ({org_unit}): {new_email} ({personal_email})")
            continue

        # Resolve Recovery Email: SecondaryEmail -> PersonalEmail (if enabled) -> none
        secondary_email = row.get("SecondaryEmail", "").strip()
        if secondary_email:
            recovery_email = secondary_email
        elif use_personal_as_recovery:
            recovery_email = personal_email
        else:
            recovery_email = ""

        if recovery_email.lower() == new_email.lower():
            print(f"Row {idx} WARNING: Recovery email matches new Workspace email ({new_email}); omitting recoveryemail.")
            recovery_email = ""

        groups = [g.strip() for g in row.get("Groups", "").split(";") if g.strip()]

        # Idempotency check
        if skip_existing and user_exists(gam_bin, new_email):
            print(f"Row {idx} SKIP: User {new_email} already exists.")
            continue

        if args.dry_run:
            extras = [
                f"{col}={row[col]}"
                for col in ("Phone", "RecoveryPhone", "Address", "JobTitle", "Department")
                if row.get(col)
            ]
            extras_str = f" | Extras: {', '.join(extras)}" if extras else ""
            print(
                f"[DRY RUN] Row {idx} Valid -> Create: {new_email} | OU: {org_unit} | "
                f"Recovery: {recovery_email or 'NONE'} | Groups: {','.join(groups) or 'NONE'} | "
                f"Email: {personal_email}{extras_str}"
            )
            continue

        # Live Execution
        print(f"Processing Row {idx}: {new_email} (OU: {org_unit})...")
        temp_password = generate_password(14)

        create_args = build_create_user_args(
            new_email, first_name, last_name, temp_password, org_unit, recovery_email, row
        )
        create_res = run_gam(gam_bin, create_args)
        if create_res.returncode != 0:
            print(f"ERROR: Failed to create {new_email}:\n{create_res.stderr.strip()}")
            log_event(log_file, f"FAILED CREATE: {new_email} | OU: {org_unit} ({personal_email})")
            continue
        print(f"  Created: {new_email}")

        # Add to Groups
        group_results = []
        if groups:
            time.sleep(3)  # Brief directory propagation buffer
            for grp in groups:
                grp_res = run_gam(gam_bin, ["update", "group", grp, "add", "member", "user", new_email])
                if grp_res.returncode == 0:
                    group_results.append(grp)
                    print(f"  Added to group: {grp}")
                else:
                    group_results.append(f"FAILED({grp})")
                    print(f"  WARNING: Failed adding {new_email} to group {grp}: {grp_res.stderr.strip()}")
        group_status = ";".join(group_results) if group_results else "NONE"

        # Render HTML to a local temp file (compatible with native OS and WSL + gam.exe)
        temp_filename = f".tmp_email_{os.getpid()}_{secrets.token_hex(4)}.html"
        temp_file = Path.cwd() / temp_filename
        try:
            temp_file.write_text(
                render_template(template_text, first_name, new_email, temp_password),
                encoding="utf-8",
            )
            try:
                os.chmod(temp_file, 0o600)
            except OSError:
                pass

            if sender_mode == "mailbox":
                send_args = [
                    "user",
                    shared_email,
                    "sendemail",
                    "recipient",
                    personal_email,
                    "subject",
                    email_subject,
                    "htmlfile",
                    temp_filename,
                ]
            else:
                send_args = [
                    "user",
                    fallback_admin,
                    "sendemail",
                    "recipient",
                    personal_email,
                    "replyto",
                    shared_email,
                ]
                if it_notify_mode in {"bcc", "cc"}:
                    send_args += [it_notify_mode, shared_email]
                send_args += ["subject", email_subject, "htmlfile", temp_filename]

            send_res = run_gam(gam_bin, send_args)
            if send_res.returncode == 0:
                email_status = f"{personal_email} (via {shared_email})"
                print(f"  Sent welcome email to {personal_email}")
            else:
                email_status = f"FAILED({personal_email})"
                print(f"  WARNING: Welcome email failed:\n{send_res.stderr.strip()}")
        finally:
            if temp_file.exists():
                temp_file.unlink()

        log_event(
            log_file,
            f"CREATED: {new_email} | OU: {org_unit} | RECOVERY: {recovery_email or 'NONE'} | "
            f"GROUPS: {group_status} | EMAILED: {email_status}",
        )

    print(f"\nOnboarding complete. Review {log_file} for audit details.")


if __name__ == "__main__":
    main()