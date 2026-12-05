# GAM7 Google Workspace Onboarding Automation

A cross-platform, zero-dependency Python 3 wrapper around **GAM7** for repeatable, auditable Google Workspace user onboarding across one or more organizations.

## Key Features

- **Cross-platform:** Runs natively on Windows (PowerShell/CMD), macOS, and Linux using only the Python 3 standard library. No `pip install` or virtual environments required.
- **Modular CSV input:** Reads columns by header name. Run with a 3-column CSV (`FirstName`, `LastName`, `PersonalEmail`) or include optional directory fields (`OrgUnit`, `Groups`, `SecondaryEmail`, `Phone`, `RecoveryPhone`, `Address`, `JobTitle`, `Department`).
- **Strict OU validation:** Verifies every Organizational Unit against Google Workspace before creating any accounts. Supports either a validated `default_ou` or strict per-row enforcement (`"default_ou": null`).
- **Automatic recovery email mapping:** Uses `PersonalEmail` as both the welcome email recipient and Workspace `recoveryemail` by default, with an optional `SecondaryEmail` override.
- **Smart sender detection:** Detects whether `shared_email` is a licensed Workspace mailbox or a Google Group, routing replies and optional `bcc`/`cc` copies to your IT team automatically.
- **Safe re-runs & dry-run mode:** Pre-flight checks validate the active GAM domain, CSV headers, OUs, and existing users before making changes.

---

## Repository Structure

```text
gam-workspace-onboarding/
├── onboard_users.py
├── config.minimal.example.json
├── config.full.example.json
├── templates/
│   └── welcome_email.html
├── samples/
│   ├── volunteers_minimal.example.csv
│   └── volunteers_full.example.csv
├── .gitignore
└── README.md

## Setup

New to GAM7 or setting this up for the first time? Follow the complete step-by-step guide in **[docs/SETUP.md](docs/SETUP.md)** (covers Windows, macOS, Linux, GAM7 authentication, and multi-organization configuration).