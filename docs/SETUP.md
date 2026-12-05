# Complete Setup Guide

Step-by-step instructions to install Python 3, set up and authorize **GAM7**, configure your Google Workspace tenant, and run your first automated onboarding batch on **Windows**, **macOS**, or **Linux**.

---

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Install Python 3.10+](#2-install-python-310)
3. [Install & Authorize GAM7](#3-install--authorize-gam7)
4. [Multi-Organization Setup (Optional)](#4-multi-organization-setup-optional)
5. [Prepare Your Google Workspace Tenant](#5-prepare-your-google-workspace-tenant)
6. [Clone & Configure the Repository](#6-clone--configure-the-repository)
7. [Run a Dry Run & Live Test](#7-run-a-dry-run--live-test)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Prerequisites

Before starting, make sure you have:

- A **Google Workspace Super Admin** account (or a delegated admin with User Management, Groups, and Gmail API permissions).
- A **Google Cloud** account enabled for your admin user (used once during GAM7 OAuth setup).
- **Git** installed (or download the repository as a ZIP file).
- **Python 3.10+** (uses the standard library only—no `pip install` or virtual environment required).

---

## 2. Install Python 3.10+

### Windows
1. Download the latest Python 3 installer from [python.org/downloads](https://www.python.org/downloads/).
2. On the first installer screen, check **"Add python.exe to PATH"**, then click **Install Now**.
3. Open **PowerShell** or **Command Prompt** and verify:
   ```powershell
   python --version
   ```

### macOS
1. Install via Homebrew (or download from [python.org/downloads](https://www.python.org/downloads/)):
   ```bash
   brew install python
   ```
2. Verify in **Terminal**:
   ```bash
   python3 --version
   ```

### Linux (Debian / Ubuntu)
```bash
sudo apt update && sudo apt install -y python3
python3 --version
```

---

## 3. Install & Authorize GAM7

### Step 3.1 — Install GAM7

- **Windows:** Download the latest `.msi` installer from the [GAM7 GitHub Releases](https://github.com/GAM-team/GAM/releases) page and run it. By default, GAM7 installs to `C:\GAM7` and adds itself to your system `PATH`. Restart your terminal after installing.
- **macOS / Linux:** Run the official installer script:
  ```bash
  bash <(curl -s -S -L [https://gam-shortn.appspot.com/gam-install](https://gam-shortn.appspot.com/gam-install))
  ```
  Restart your terminal (or run `source ~/.bashrc` / `source ~/.zshrc`) so `gam` is available on your `PATH`.

Verify the installation:
```bash
gam version
```

### Step 3.2 — Create the Google Cloud Project & APIs
Run the interactive setup wizard and sign in with your Google Workspace Super Admin account when prompted:
```bash
gam create project
```
This creates a Google Cloud project for GAM, enables the required Google Workspace APIs (Admin SDK, Gmail, Groups, etc.), and guides you through downloading your `client_secrets.json` file.

### Step 3.3 — Authorize Admin OAuth Access
Grant GAM permission to manage users, OUs, and groups:
```bash
gam oauth create
```
Select the required scopes (at minimum: **Admin Directory API**, **Groups**, and **Gmail**), open the authorization URL in your browser, and sign in with your Super Admin account.

### Step 3.4 — Enable Domain-Wide Delegation (Required for Sending Welcome Emails)
GAM uses a Service Account to send welcome emails through your admin or shared mailbox via the Gmail API.

1. Run the service account check against your admin email:
   ```bash
   gam user admin@yourdomain.org check serviceaccount
   ```
2. On the first run, GAM will print a **Client ID** and a direct link to **Google Admin Console → Security → Access and data control → API controls → Domain-wide Delegation**.
3. Open that link, click **Add new** (or **Authorize**), paste the Client ID and scopes shown by GAM, and click **Authorize**.
4. Wait 1–2 minutes, then re-run:
   ```bash
   gam user admin@yourdomain.org check serviceaccount
   ```
   All scopes should report `PASS`.

### Step 3.5 — Confirm Connection
```bash
gam info domain
```
Confirm the output displays `Primary Domain: yourdomain.org`.

---

## 4. Multi-Organization Setup (Optional)

If you manage multiple Google Workspace tenants from the same machine, configure separate GAM7 profiles so credentials never mix:

1. Create a separate config section in your `gam.cfg` (or initialize a new profile directory with `gam select <org_name> save`).
2. Before running `onboard_users.py` for a specific tenant, switch to that profile:
   ```bash
   gam select org2 save
   gam info domain
   ```
3. As a safety guardrail, `onboard_users.py` automatically compares `gam info domain` against the `"domain"` field in your JSON config and **aborts immediately** if they do not match.

---

## 5. Prepare Your Google Workspace Tenant

### Check Exact Organizational Unit (OU) Paths
Google Workspace requires exact OU paths—not display names. List all valid OUs in your domain:
```bash
gam print orgs
```
- The root organization is always `/`.
- Sub-OUs require a leading slash (e.g., `/Volunteers`, `/Staff/Remote`).

### Choose Your Shared Sender Mode (`shared_email`)
`onboard_users.py` automatically inspects `shared_email` at runtime:

| `shared_email` Type | How Emails Are Sent |
|---|---|
| **Licensed Workspace Mailbox** (e.g., an `itsupport@` user with Gmail) | Sent directly from `shared_email`. Copies stay in its Sent folder. |
| **Google Group** (e.g., an `itsupport@` group) | Sent via `fallback_admin_email` with `Reply-To` set to `shared_email`, plus an optional `bcc` or `cc` copy controlled by `it_notify_mode`. |

> **Security Note:** Setting `"it_notify_mode": "bcc"` or `"cc"` copies the full welcome email (including the temporary password) into the IT Google Group archive. Although `changepassword on` forces a reset at first login, set `"it_notify_mode": "none"` if your security policy prohibits temporary credentials in shared group archives.

---

## 6. Clone & Configure the Repository

### Step 6.1 — Clone the Repo
```bash
git clone [https://github.com/](https://github.com/)<your-username>/gam-workspace-onboarding.git
cd gam-workspace-onboarding
```

### Step 6.2 — Create Your Organization Config
Copy one of the example config files (`config.minimal.example.json` for a 3-column CSV, or `config.full.example.json` for strict OU and multi-field onboarding):

```bash
# macOS / Linux
cp config.full.example.json myorg.json

# Windows PowerShell
Copy-Item config.full.example.json myorg.json
```
*(All non-example `*.json` files are ignored by `.gitignore` so tenant settings are never committed.)*

Edit `myorg.json` with your tenant details:

| Key | Example | Description |
|---|---|---|
| `org_name` | `"Take Trips MES"` | Display name used in console logs and default email subject |
| `domain` | `"taketripsmes.org"` | Must match `gam info domain` exactly |
| `shared_email` | `"itsupport@taketripsmes.org"` | Shared IT mailbox or Google Group |
| `fallback_admin_email` | `"admin@taketripsmes.org"` | Licensed admin account used to send when `shared_email` is a Group |
| `email_subject` | `"Welcome - Login Instructions"` | Welcome email subject line |
| `template_file` | `"templates/welcome_email.html"` | Path to your HTML email template |
| `log_file` | `"onboarding.log"` | Local audit log file path |
| `required_columns` | `["FirstName", "LastName", "PersonalEmail", "OrgUnit"]` | Columns that must exist and be non-empty in the CSV |
| `default_ou` | `null` or `"/Volunteers"` | Fallback OU if `OrgUnit` is omitted; set to `null` to enforce strict per-row OUs |
| `use_personal_as_recovery` | `true` | Maps `PersonalEmail` to Workspace `recoveryemail` unless `SecondaryEmail` is provided |
| `it_notify_mode` | `"bcc"`, `"cc"`, or `"none"` | Controls whether `shared_email` receives a copy of welcome emails in Group mode |
| `skip_existing_users` | `true` | Skips users that already exist so batches can be safely re-run |

### Step 6.3 — Customize the Welcome Email Template
Open `templates/welcome_email.html` and update the organization name, colors, and support wording. Keep these three placeholders intact:

- `{{FIRST_NAME}}`
- `{{EMAIL}}`
- `{{PASSWORD}}`

### Step 6.4 — Prepare Your CSV Batch
Copy a sample CSV from `samples/`:
```bash
# macOS / Linux
cp samples/volunteers_full.example.csv new_users.csv

# Windows PowerShell
Copy-Item samples/volunteers_full.example.csv new_users.csv
```
*(All non-example `*.csv` files are ignored by `.gitignore`.)*

**CSV Formatting Rules:**
- **Any column order works:** The script reads columns by header name.
- **Minimal mode:** Only `FirstName`, `LastName`, and `PersonalEmail` are required (as long as `default_ou` is set in your JSON config).
- **Multiple groups:** Separate group emails in the `Groups` column with semicolons (`group1@domain.org;group2@domain.org`).
- **Addresses with commas:** Wrap the value in double quotes (`"123 Main St, Montreal, QC"`).
- **Recovery phone numbers:** Use E.164 international format (`+15145550199`).
- **Accents & apostrophes:** Automatically transliterated/stripped for the email address while preserved in the user's display name (e.g., `Jean-Luc O'Connor` → `jean-luc.oconnor@domain.org`).

---

## 7. Run a Dry Run & Live Test

### Step 7.1 — Always Run `--dry-run` First
Validates your active GAM domain, CSV headers, OU paths, recovery email resolution, and duplicate accounts without modifying Workspace:

```bash
# macOS / Linux
python3 onboard_users.py --config myorg.json --csv new_users.csv --dry-run

# Windows PowerShell / CMD
python onboard_users.py --config myorg.json --csv new_users.csv --dry-run
```

> **Tip:** If `gam` is not on your system `PATH`, pass `--gam-path "C:\GAM7\gam.exe"` (Windows) or `--gam-path ~/bin/gam7/gam` (macOS/Linux).

### Step 7.2 — Run a Single-User Live Test
Put one test row in `new_users.csv` with `PersonalEmail` pointing to a personal inbox you control, then run without `--dry-run`:

```bash
python3 onboard_users.py --config myorg.json --csv new_users.csv
```

### Step 7.3 — Verify Everything Worked
1. **Audit log:** Open `onboarding.log` and confirm `CREATED: ... | OU: ... | RECOVERY: ... | GROUPS: ... | EMAILED: ...`.
2. **Welcome email:** Check the test inbox (and Spam folder on the first run) to verify `{{FIRST_NAME}}`, `{{EMAIL}}`, and `{{PASSWORD}}` populated properly.
3. **Sign-in button:** Confirm the **Sign In to Your Account** link opens Google's Account Chooser pre-filled with the new Workspace email.
4. **IT copy:** If using `bcc` or `cc`, confirm the copy arrived in `shared_email` and that clicking **Reply** addresses `shared_email`.

### Step 7.4 — Delete the Test Account
```bash
gam delete user test.user@yourdomain.org
```

---

## 8. Troubleshooting

| Error / Issue | Cause & Fix |
|---|---|
| `'gam' (or 'gam.exe') not found in PATH` | Add GAM7 to your system `PATH` and restart your terminal, or pass `--gam-path /full/path/to/gam`. |
| `Active GAM domain is 'X', expected 'Y'` | Your active GAM profile does not match `"domain"` in your JSON config. Run `gam select <profile> save` first. |
| `Invalid OU '/ORG NAME'` | You used the OU's display name instead of its path. Run `gam print orgs` and use `/` for the root OU. |
| `Missing required CSV column(s)` | A column listed in `required_columns` is missing or misspelled in the CSV header row (headers are case-sensitive). |
| `Gmail API Service/App not enabled` | Domain-Wide Delegation is missing the Gmail scope, or `fallback_admin_email` does not have an active Gmail license. Re-run `gam user <admin> check serviceaccount`. |
| Welcome email lands in Spam | Automated messages containing temporary passwords often trigger personal Gmail filters on first run. Verify SPF, DKIM, and DMARC records are configured on your Workspace domain. |