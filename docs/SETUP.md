# Complete Setup Guide

This guide walks through setting up Python, GAM7, Google Workspace permissions, and your first onboarding batch on Windows, macOS, or Linux.

---

## 1. Install Python 3.10+

This script uses the Python standard library only—no `pip install` or virtual environment is required.

- **Windows:** Download from [python.org/downloads](https://www.python.org/downloads/). During installation, check **"Add python.exe to PATH"**. Verify in PowerShell or CMD:
  ```powershell
  python --version

  macOS: Install via Homebrew (brew install python) or python.org/downloads. Verify in Terminal:

Bash
python3 --version
Linux (Debian/Ubuntu):

Bash
sudo apt update && sudo apt install -y python3
python3 --version
