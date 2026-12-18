# Startup Finder

[![Latest release](https://img.shields.io/github/v/release/AtulSharmx/Internship-Automation?style=flat&color=287C78&label=release)](https://github.com/AtulSharmx/Internship-Automation/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-287C78?style=flat)](LICENSE)

**Find small startups on Wellfound, check that their websites respond, and collect verified and pattern-guessed contact emails in Excel.**

Startup Finder is a Windows desktop application that connects Wellfound startup discovery with Apollo email enrichment in one local workflow, with persistent deduplication, a SQLite Apollo credit ledger, and optional Telegram notifications.

## Table of contents

- [Demo](#demo)
- [What it does](#what-it-does)
- [Screenshots](#screenshots)
- [Download and install](#download-and-install)
  - [Method A: Download the released Windows app](#method-a-download-the-released-windows-app)
  - [Method B: Install from source](#method-b-install-from-source)
  - [Method C: Build the standalone EXE and local installer](#method-c-build-the-standalone-exe-and-local-installer)
- [User guide](#user-guide)
  - [First-time setup and sign-ins](#1-first-time-setup-and-sign-ins)
  - [Apollo browser mode vs. API mode](#2-apollo-browser-mode-vs-api-mode)
  - [Settings reference](#3-settings-reference)
  - [Discovery, duplicate skipping, and website checks](#4-discovery-duplicate-skipping-and-website-checks)
  - [Email discovery, pattern guessing, and credit tracking](#5-email-discovery-pattern-guessing-and-credit-tracking)
  - [Run progress, security checks, Continue, and Resume](#6-run-progress-security-checks-continue-and-resume)
  - [Excel outputs](#7-excel-outputs)
  - [Startups and Runs screens](#8-startups-and-runs-screens)
  - [Import your own company list](#9-import-your-own-company-list)
  - [Telegram notifications and commands](#10-telegram-notifications-and-commands)
  - [Reset a company in the ledger](#11-reset-a-company-in-the-ledger)
- [Troubleshooting](#troubleshooting)
- [Developer guide](#developer-guide)
- [Data, privacy, and security](#data-privacy-and-security)
- [Limitations and legal disclaimers](#limitations-and-legal-disclaimers)
- [Contributing and license](#contributing-and-license)

---

## Demo

A 69.7-second walkthrough of Startup Finder showing a run from Home through Wellfound discovery, website checks, Apollo email lookup, and Excel output.

<!-- media:videos:start -->
[![Watch product walkthrough — Startup Finder Demo](docs/media/videos/poster.jpg)](docs/media/videos/startup-finder-demo.mp4)

[Watch product walkthrough](docs/media/videos/startup-finder-demo.mp4) — Startup Finder Demo (MP4, 2.5 MB)
<!-- media:videos:end -->

> [!NOTE]
> GitHub Markdown does not play repository-relative `.mp4` files inline. Click the poster image above or **Watch product walkthrough** to open `docs/media/videos/startup-finder-demo.mp4` on GitHub.

---

## What it does

```mermaid
flowchart LR
    A[Wellfound browser profile] --> B[Find new startups in team-size range]
    B --> C[Verify each official website]
    C --> D{Find emails enabled?}
    D -- yes --> E[Apollo browser or API: reserve credit, reveal email]
    E --> F[Infer pattern, guess teammates, check MX]
    D -- no --> G[Compact Wellfound sheet]
    F --> H[Full Apollo Excel workbook]
    G --> I[Excel folder]
    H --> I
```

| Capability | Actual behavior |
|---|---|
| **Wellfound discovery** | Uses your own signed-in Edge or Chrome profile on Wellfound with your configured team-size buckets (`1-10` by default). Startups already marked verified in `startups.db` are skipped before opening their profiles. |
| **Website verification** | Performs one polite HTTP GET per company website (max 5 redirects, 256 KB sample), rejecting social/directory links, non-HTML responses, private/reserved IPs, and cross-domain redirects. |
| **Apollo browser or API mode** | Searches company people and leadership/talent titles, selects at most one revealable candidate, and reveals a work email either in your signed-in browser or via Apollo's official API (`api.apollo.io/api/v1`) when an API key is saved. |
| **Pattern guessing & MX check** | Infers the company local-part format from the revealed address, applies it to teammates, checks syntax and DNS MX records, and marks every guessed address as `guessed` (leaving masked/ambiguous cases blank). |
| **Credit ledger** | Writes `attempting` (`credit_spent = 1`) to SQLite before every paid lookup so crashes cannot cause silent double-charges and processed/attempting/unknown companies are never retried automatically. |
| **Excel output** | Writes a formatted 4-sheet Apollo workbook (`employees`, input sheet, `team_emails`, `Run summary`) when the email step runs, or a compact 4-column Wellfound `.xlsx` sheet when it does not. |
| **Own-list imports** | Upload `.xlsx`, `.xlsm`, `.csv`, or `.json` (up to 25 MB) to run only the Apollo email step with a chosen credit limit (`0-100`). |
| **History & recovery** | Tracks discovered startups, keeps up to 500 runs in `runs.jsonl`, and resumes interrupted Wellfound scans from their checkpoint. |
| **Optional Telegram** | Sends start/pause/finish/error alerts, attaches finished Excel workbooks, and accepts `/status`, `/run`, and `/stop` while the app is open. |

> [!IMPORTANT]
> **Apollo credit rules and limitations**
> - **Hard cap per run:** A Home discovery run requesting `N` new startups caps Apollo credit attempts at `N`. An own-list run uses the limit you enter (`0-100`, default `10`). A resumed run uses the saved **New startups per run** setting as its cap.
> - **Reserved before the lookup:** Immediately before clicking **Access email** (browser mode) or calling `/people/match` (API mode), the SQLite ledger commits the company as `attempting` with `credit_spent = 1`.
> - **Uncertain or failed reveals still count against the cap:** If a browser reveal fails to read an email or hits a challenge/login after clicking **Access email**, or if `/people/match` in API mode returns no `verified` work email, the company is marked `unknown` in the ledger. That reserved credit is **not refunded** and still counts toward the run's credit cap.
> - **No automatic second charge:** Companies with ledger status `processed`, `attempting`, or `unknown` are skipped automatically on future runs unless you explicitly clear them with **Settings > Advanced: let Apollo check a company again**.
> - **No candidate costs nothing:** If Apollo shows no revealable candidate (for example, all names are masked in browser mode or no contact has an available email), the company is recorded as `no_candidate` with `0` credits and skipped for 7 days.

---

## Screenshots

Captured at 2560×1600 using the app's built-in demo data (`STARTUP_FINDER_FAKE_ENGINES=1`).

<!-- media:screenshots:start -->
![Home screenshot: a finished run and what it found](docs/media/screenshots/home.png)

*Home: a finished run and what it found*

![Run details screenshot: what one run found and what it spent](docs/media/screenshots/run-details.png)

*Run details: what one run found and what it spent*

![Settings screenshot: search, email, browser and notification options](docs/media/screenshots/settings.png)

*Settings: search, email, browser and notification options*

![Startups screenshot: every startup found, with its website check](docs/media/screenshots/startups.png)

*Startups: every startup found, with its website check*

*The screenshots in this repository use the app's built-in demo data; the company names and domains are made up.*
<!-- media:screenshots:end -->

---

## Download and install

**Prerequisites for all methods:**
- **OS:** Windows 10 or Windows 11 (64-bit)
- **Browser:** Microsoft Edge or Google Chrome installed locally
- **WebView2:** Microsoft Edge WebView2 Runtime (preinstalled on Windows 11 and most Windows 10 machines)
- **Single instance:** Only one copy of Startup Finder can run at a time (`Local\StartupFinder` mutex)

### Method A: Download the released Windows app

The latest GitHub release is **v1.0.0** (published 2026-12-16). **No installer EXE is published in the release**—the release provides a single portable Windows ZIP archive.

| Release | Asset | Size | SHA-256 |
|---|---|---|---|
| [v1.0.0](https://github.com/AtulSharmx/Internship-Automation/releases/tag/v1.0.0) | [`StartupFinder-1.0.0-windows.zip`](https://github.com/AtulSharmx/Internship-Automation/releases/download/v1.0.0/StartupFinder-1.0.0-windows.zip) | 67,690,846 bytes (~64.6 MiB) | `5abba70608f0c2807bb4e235ebaf145f6666eea2a61697e6210b67c2e71859bb` |

**ZIP folder structure:** Extracting `StartupFinder-1.0.0-windows.zip` creates a top-level `StartupFinder\` directory containing `StartupFinder.exe` and the `_internal\` runtime folder (including Python libraries, UI files, and the Playwright driver). Keep `_internal\` in the same folder as `StartupFinder.exe`.

Run these PowerShell commands from the folder where you want to install the portable app (for example, `Set-Location $HOME\Apps`):

```powershell
# 1. Download the v1.0.0 portable Windows ZIP
$ProgressPreference = 'SilentlyContinue'
Invoke-WebRequest `
  -Uri "https://github.com/AtulSharmx/Internship-Automation/releases/download/v1.0.0/StartupFinder-1.0.0-windows.zip" `
  -OutFile "StartupFinder-1.0.0-windows.zip"

# 2. Verify the SHA-256 checksum matches 5abba70608f0c2807bb4e235ebaf145f6666eea2a61697e6210b67c2e71859bb
Get-FileHash .\StartupFinder-1.0.0-windows.zip -Algorithm SHA256

# 3. Extract the archive
Expand-Archive -Path .\StartupFinder-1.0.0-windows.zip -DestinationPath . -Force

# 4. Navigate into the extracted directory and confirm StartupFinder.exe and _internal exist
Set-Location .\StartupFinder
Get-ChildItem

# 5. Launch Startup Finder
.\StartupFinder.exe
```

> [!NOTE]
> **Windows SmartScreen:** `StartupFinder.exe` is not code-signed, so Windows Defender SmartScreen may display *"Windows protected your PC"* on the first launch. Only after confirming the `Get-FileHash` output matches the table above, click **More info** and then **Run anyway**.

Deleting the portable `StartupFinder\` folder removes the executable, but your databases, settings, and browser profiles stay in `%LOCALAPPDATA%\Startup Finder`.

### Method B: Install from source

Running from source requires **Python 3.14** (pinned in [`.python-version`](.python-version)) and **Git**.

1. If Python 3.14 or Git is not installed yet, install them in PowerShell and verify:

```powershell
winget install --id Python.Python.3.14 -e
winget install --id Git.Git -e
py -3.14 --version
git --version
```

2. Clone the repository, create a `.venv` virtual environment, activate it, install locked dependencies, and launch the app:

```powershell
git clone https://github.com/AtulSharmx/Internship-Automation.git
Set-Location Internship-Automation

py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt -r requirements-build.txt -r requirements-dev.txt -c requirements-lock.txt
python -m app
```

If PowerShell blocks `Activate.ps1` with an execution policy error, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or invoke the virtual environment interpreter directly without activating:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-lock.txt
.\.venv\Scripts\python.exe -m app
```

*(Installing only `requirements.txt` with `-c requirements-lock.txt` is sufficient if you only want to run the app without build or lint/dev tools.)*

### Method C: Build the standalone EXE and local installer

Building from source uses [`packaging\build.ps1`](packaging/build.ps1), which requires `.venv` at the repository root with `requirements.txt` and `requirements-build.txt` installed:

```powershell
# From the repository root (after creating .venv and installing requirements.txt + requirements-build.txt)
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

What [`packaging\build.ps1`](packaging/build.ps1) does:
1. Runs `pytest app/tests -q` and aborts if any test fails.
2. Runs PyInstaller using [`packaging\startup_finder.spec`](packaging/startup_finder.spec) to create `dist\StartupFinder\StartupFinder.exe` and `dist\StartupFinder\_internal\`.
3. Verifies that the Playwright Node driver (`playwright\driver`) is bundled inside `dist\StartupFinder\`.
4. Checks for **Inno Setup 6** (`ISCC.exe`) in standard user and Program Files paths. If installed (download from [jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php)), compiles [`packaging\installer.iss`](packaging/installer.iss) into `dist\StartupFinder-Setup.exe`.

Launch the locally built standalone EXE directly:

```powershell
.\dist\StartupFinder\StartupFinder.exe
```

Or run the locally built per-user installer (`.\dist\StartupFinder-Setup.exe`), which installs without an administrator prompt to `%LOCALAPPDATA%\Programs\Startup Finder` and optionally creates a desktop shortcut.

| Artifact | Origin | Contents / Install Location |
|---|---|---|
| **Released portable ZIP** (`StartupFinder-1.0.0-windows.zip`) | GitHub Releases (`v1.0.0`) | Extracts to `StartupFinder\StartupFinder.exe` + `_internal\` wherever you unzip it. |
| **Locally built application EXE** (`dist\StartupFinder\StartupFinder.exe`) | Local PyInstaller build via `packaging\build.ps1` | Portable folder in `dist\StartupFinder\`; requires `dist\StartupFinder\_internal\` beside it. |
| **Locally built installer EXE** (`dist\StartupFinder-Setup.exe`) | Local Inno Setup 6 build via `packaging\build.ps1` | Per-user Windows installer; installs into `%LOCALAPPDATA%\Programs\Startup Finder`. |

---

## User guide

### 1. First-time setup and sign-ins

On first launch, Startup Finder opens **Set up Startup Finder**:

1. **Sign in to Wellfound:** Click **Open Wellfound** (or **I'm already signed in** if the profile already has a session). Sign in inside the browser window that opens, then click **I have signed in** so the app verifies the session against `wellfound.com/jobs` and closes the sign-in window.
2. **Sign in to Apollo:** Click **Open Apollo**, sign in to your Apollo account, and click **I have signed in**. You can skip this step if you intend to use an Apollo API key in Settings.
3. **Telegram (optional):** Click **Set up in Settings** to configure bot notifications later.
4. Click **Continue to Startup Finder** to go to **Home**.

Your sign-ins live in Startup Finder's own browser profiles (`%LOCALAPPDATA%\Startup Finder\profiles\wellfound` and `profiles\apollo`), separate from your everyday browser. Any open sign-in window must be closed (clicking **I have signed in** or **Cancel** closes it) before starting a run. You can re-open sign-in windows anytime under **Settings > Browser and sign-ins**.

### 2. Apollo browser mode vs. API mode

Startup Finder supports two ways to query Apollo, controlled by **Settings > Email discovery > Apollo API key**:

| Aspect | Browser mode (no API key) | API mode (API key saved) |
|---|---|---|
| **How it connects** | Drives `https://app.apollo.io/` in the app's Edge/Chrome profile. | Calls `https://api.apollo.io/api/v1` directly over HTTPS; no browser opens. |
| **Window visibility** | Hidden off-screen by default; enable **Show the Apollo window while a run works** in Settings to keep it visible. | None (headless HTTP requests). |
| **People search** | Reads up to `People pages per company` (default `2`) plus leadership/talent titles. Skips contacts whose last name is masked (`masked_ok=False`). | Calls `/mixed_people/api_search` (30 results/page) + leadership/talent titles. Can select contacts whose search last name is obfuscated (`has_email=True`), because `/people/match` returns the full name. |
| **Email reveal** | Opens the candidate's profile and clicks **Access email** (handles confirmation modals if shown, reloads once if delayed). | Calls `/people/match` with `reveal_personal_emails=false`, `reveal_phone_number=false`, `run_waterfall_email=false`, and `run_waterfall_phone=false` (work email only). |
| **Credit tracking** | Reads `credits_before` / `credits_after` from the Apollo page when visible (falling back to `credits_before - 1` if the UI counter lags). | API responses do not expose remaining account balance (`credits_before` / `credits_after` are `null`), so the ledger tracks `credit_spent = 1` per lookup. |

To switch back from API mode to browser mode, click **Remove key** next to **Apollo API key** in Settings and press **Save settings**.

### 3. Settings reference

Open **Settings** from the bottom of the left navigation rail and click **Save settings** (cannot be saved while a run is active). Saved API keys and Telegram tokens are never returned to the UI in clear text.

| Group | Setting | Default | Range / Choices | Notes |
|---|---|---|---|---|
| **Search** | **Team size** | `1` to `10` (`SIZE_1_10`) | `1-10`, `11-50`, `51-200`, `201-500`, `501-1000`, `1001-5000`, `5000+` | Searches all buckets from smallest to largest; smallest cannot exceed largest. |
| **Search** | **New startups per run** | `25` | `1–200` | Initial value on Home; also used as the credit cap for **Resume that run** and Telegram `/run`. |
| **Search** | **Pause between pages** | `2` s | `0.5–60` | Delay between Wellfound page visits. |
| **Search** | **Retries per page** | `2` | `0–5` | Retries when a Wellfound company profile fails to load. |
| **Search** | **First retry startups whose website was missing last time** | On | On / Off | Reserves up to `min(candidates, max(1, N // 2))` slots for incomplete/unverified-website startups before finding new ones. |
| **Email discovery** | **Find emails after finding startups** | On | On / Off | Turn off to run Wellfound discovery + website checks only (writes a compact Wellfound sheet). |
| **Email discovery** | **People pages per company** | `2` | `1–5` | Number of Apollo people pages scanned per company before the leadership/talent title search. |
| **Email discovery** | **Apollo API key** | Blank | Optional | Switches email discovery from browser mode to Apollo API mode; encrypted with Windows DPAPI. |
| **Browser and sign-ins** | **Browser to use** | Microsoft Edge | `msedge` or `chrome` | Browser binary used for Wellfound and Apollo browser sessions. |
| **Browser and sign-ins** | **Show the Apollo window while a run works** | Off | On / Off | Keeps the Apollo browser window visible during browser-mode runs. |
| **Telegram** | **Bot token** | Blank | Optional | From `@BotFather`; encrypted with Windows DPAPI. |
| **Telegram** | **Chat id** | Blank | Numeric | Filled via **Find my chat** or entered manually; only this chat can issue commands. |
| **Telegram** | **Message me when a run finishes or needs me** | On | On / Off | Controls outbound notifications; bot commands still work while the app is open when token + chat id are saved. |
| **Files** | **Excel folder** | `Documents\Startup Finder` | Any writable folder | Follows your real Windows Documents path (including OneDrive redirection). Defaults to `%STARTUP_FINDER_HOME%\Excel` when `STARTUP_FINDER_HOME` is set. |

### 4. Discovery, duplicate skipping, and website checks

1. On **Home**, set **New startups** (`1–200`), leave **Find emails in Apollo** checked if you want email enrichment, and click **Start run**.
2. **Duplicate skipping:** Wellfound discovery skips companies already stored as `verified` in `startups.db` before opening their profile pages. If **First retry startups whose website was missing last time** is enabled, incomplete startups and unverified-website records are queued first (up to half the run budget, minimum 1).
3. **Website verification:** For each company within your configured team-size range, Startup Finder performs one HTTP GET (`verify.py`):
   - Rejects social/directory hosts (`linkedin.com`, `wellfound.com`, `crunchbase.com`, `x.com`, etc.) as `blocked`.
   - Resolves DNS and blocks `localhost`, private, loopback, link-local, or reserved IP addresses.
   - Requires a `2xx` HTTP response, HTML content (`<!doctype html` / `<html` / `text/html`), and a final URL on the same domain or a subdomain (max 5 redirects). Cross-domain redirects are recorded as `redirected` and excluded from Apollo enrichment.
4. Only startups with a confirmed team size in your range and `website_status == "verified"` (and not already blocked in the Apollo ledger) are passed to Apollo.

### 5. Email discovery, pattern guessing, and credit tracking

For each eligible company, Apollo runs:
1. **Free people collection:** Reads up to `People pages per company` pages plus a leadership/talent title search (`Founder`, `Co-Founder`, `CEO`, `CTO`, `Head of Talent`, `Head of People`, `Head of HR`, `Head of Recruiting`, `Talent Acquisition`, `People Operations`, `Recruiter`) and deduplicates contacts.
2. **Candidate selection:** Picks at most one revealable contact (`select_candidate`). If none exists, the company is saved as `no_candidate` (`credit_spent = 0`) and skipped for 7 days.
3. **Pre-lookup ledger reservation:** Before clicking **Access email** or calling `POST /people/match`, `begin_attempt` writes `status = "attempting"` and `credit_spent = 1` in `apollo.db`.
4. **Outcome handling:**
   - **Verified reveal:** Saves the revealed address as `source = "verified"`, infers the company's local-part pattern (e.g. `first.last`), applies it to teammates, validates syntax and domain DNS MX records (`MXChecker`), and marks the company `processed`.
   - **Failed or uncertain reveal (`unknown`):** If **Access email** was clicked or `/people/match` was called and no verified email was captured (including API `/people/match` returning an unverified/empty email, or a post-click challenge/login interruption), the company is marked `unknown`. **Important:** the credit was already reserved before the lookup, so it still counts toward the run's credit cap and is not refunded or automatically retried.
5. **Verified vs. guessed emails in Excel:**
   - **Green (`verified`):** Exact address revealed by Apollo for the selected contact.
   - **Yellow (`guessed`, high confidence):** Common company pattern (`first.last`, `first_last`, `first-last`, `firstlast`, `f.last`, `flast`, etc.) with valid syntax and MX records.
   - **Orange (`guessed`, low confidence):** Uncommon format (such as `lfirst` or `last.f`), partial-name guess from a masked last name, or a domain with DNS/MX warnings (`no_mx_record`, `domain_not_found`, `mx_lookup_failed`).
   - **Grey (blank cell):** Deliberate blank when a contact's last name is masked and the pattern requires a full last name, the name is incomplete, the revealed email uses a free provider (`gmail.com`, etc.), no pattern could be derived, or two people render to the same local part.

### 6. Run progress, security checks, Continue, and Resume

- **Live meter:** **Home** shows **This run** across four stages (`Find startups`, `Check websites`, `Find emails`, `Excel file`), **Apollo credits used** (`X of Y`), current company status, **Stop run** (stops after the current page/company and keeps all collected data), and the live **Activity** log.
- **Wellfound security check or sign-in wall:** The scan pauses at its checkpoint and displays a yellow **needs you** banner with **Show the Wellfound window** and **Continue**. Complete the check or sign in inside the browser window, then click **Continue**.
- **Apollo "Verify you are human" (Cloudflare Turnstile):** Browser mode automatically brings the Apollo window on-screen, shows a notice banner, and polls every 2 seconds (for up to 15 minutes) until you tick the box; once cleared, the run waits briefly and continues automatically (up to 3 verification checks per company).
- **Apollo widget error:** If Apollo's verification widget fails with `"Security challenge did not complete"` / `"widget error"` (nothing to tick), the run stops immediately instead of looping.
- **Apollo sign-in or plan wall:** Pauses and shows **Show the Apollo window** and **Continue** so you can sign in or choose the free plan before continuing.
- **Crash or shutdown recovery (`Resume that run`):** If Startup Finder closes or crashes while a Wellfound scan is still active, the next launch recovers the scan state and displays **Your last search stopped before it finished** with **Resume that run**. Clicking it resumes the Wellfound scan from its checkpoint and runs the email step using your current Settings (`find_emails` and `new_per_run` as the credit cap). Companies already recorded in `apollo.db` (`processed`, `attempting`, `unknown`) are never re-charged.

### 7. Excel outputs

When a run finishes or stops, Startup Finder writes one `.xlsx` workbook to your configured **Excel folder**. Use **Open Excel** on Home (or Run details) to open it in Excel, or **Show in folder** to reveal it in File Explorer.

| Workbook type | Filename pattern | When written | Contents |
|---|---|---|---|
| **Full Apollo workbook** | `<input_stem>_apollo_<run-id>.xlsx` | Whenever the Apollo email step runs (including own-list runs, even with credit limit `0`). | 1. `employees` (or `employee_list` if input already uses `employees`): colour-coded rows (green/yellow/orange/grey) with hover comments explaining every email or blank cell.<br>2. Original input sheet with `email`, `email_source`, and `notes` columns.<br>3. `team_emails`: per-person breakdown with `syntax/mx validation` and `confidence`.<br>4. `Run summary`: counts, colour legend, and blank reasons. |
| **Compact Wellfound sheet** | `wellfound-sheet-<timestamp>.xlsx` | When **Find emails after finding startups** is off, when discovery finds no eligible verified companies for Apollo, or when clicking **Startups > Export all**. | 4 columns: `Startup Name`, `Website`, `Platform`, `Members` for confirmed-size Wellfound companies. Contains no emails. |

Full Apollo workbooks are written atomically via a temp file and sanitize values starting with `=` as plain text (no formula execution). If the target workbook is open and locked in Excel, Startup Finder writes a complete timestamped fallback (`_<HHMMSS>.xlsx`) alongside it instead of failing.

### 8. Startups and Runs screens

- **Startups:** Lists all startups saved in `startups.db` newest-first (50 per page with **Show more**), with live **Search by name**, clickable website links, team size, **Website check** status, **Email** ledger status (`Looked up`, `No one to look up`, `Interrupted`, `Not looked up`, `Not yet`), **Found** date, and **Export all** (writes and opens a compact Wellfound `.xlsx` sheet).
- **Runs:** Lists up to 500 recent runs (`Started`, `Result`, `New startups` / `Own list`, `Emails`, `Credits`). Click any row (or **Details**) to open **Run details** with run metrics, any problem explanation with expandable **Technical details**, **Open Excel** / **Show in folder**, and the saved **Activity log** (up to 150 lines per run).

### 9. Import your own company list

Expand **Use my own list instead** on **Home** to run only the Apollo email step on your own company list:
- **Supported formats:** `.xlsx`, `.xlsm`, `.csv`, `.json` (non-empty, max 25 MB).
- **Required columns:** A company name column (e.g. `company_name`, `company`, `startup`, `organization`) and a website or domain column (`website`, `official_website`, `domain`, etc.). Multi-sheet workbooks automatically pick the first sheet containing those columns.
- **Credit limit:** Enter `0–100` (default `10`). A limit of `0` makes no paid Apollo lookups and builds the full Apollo workbook from any matching companies already in the ledger.
- Uploaded files and per-run import CSVs under `%LOCALAPPDATA%\Startup Finder\imports\` are pruned automatically after 90 days.

### 10. Telegram notifications and commands

1. Create a bot with `@BotFather` in Telegram and copy its bot token.
2. In **Settings > Telegram**, paste the **Bot token**, click **Find my chat**, and send `/start` to your bot in a private chat within 60 seconds (or enter your numeric **Chat id** and click **Test**).
3. Keep **Message me when a run finishes or needs me** checked and click **Save settings**.

While Startup Finder is open:
- **Outbound notifications** (controlled by the checkbox): run started, needs attention, finished (attaches the Excel file with caption `Your Excel file`), stopped, and error alerts.
- **Inbound commands** (accepted only from your configured `telegram_chat_id`, whenever token and chat id are saved):
  - `/status` — current stage, startup count, email/credit counts, and any pending prompt.
  - `/run` — starts a new discovery run using your saved **New startups per run** and **Find emails after finding startups** settings.
  - `/stop` — stops the active run after the current step while keeping collected data.
  - `/start` — used only to pair your chat via **Find my chat** (does not start a run).

Telegram polling runs only while the desktop app is open; commands sent while Startup Finder is closed are not processed.

### 11. Reset a company in the ledger

To allow Startup Finder to check a company in Apollo again (for example, after reviewing an `unknown` company manually):
1. Ensure no run is active.
2. Open **Settings > Advanced: let Apollo check a company again**.
3. Enter the company's website/domain (e.g. `linear.app`), type `RESET` in the confirmation box, and submit.

**Consequences:** This deletes the domain's rows from the `companies` and `people` tables in `apollo.db`. It removes the ledger block (`processed`, `attempting`, `unknown`, or `no_candidate`) and cached team records, meaning the next run that encounters that domain can spend **one additional Apollo credit** on it. It does not delete the startup from Wellfound's `startups.db`.

---

## Troubleshooting

- **EXE does not open or exits immediately:** Startup Finder enforces a single-instance Windows mutex (`Local\StartupFinder`); if a copy is already running, a second launch exits silently. Also ensure the `_internal\` folder is in the same directory as `StartupFinder.exe` and that Microsoft Edge WebView2 Runtime is installed.
- **Windows SmartScreen warning ("Windows protected your PC"):** The `v1.0.0` executable is not code-signed. Verify the ZIP's SHA-256 checksum matches `5abba70608f0c2807bb4e235ebaf145f6666eea2a61697e6210b67c2e71859bb`, then choose **More info > Run anyway**.
- **Python version or dependency install errors (from source):** Ensure Python 3.14 is installed (`py -3.14 --version`) and `.venv` was created with `py -3.14 -m venv .venv`. Locked dependencies in `requirements-lock.txt` target Python 3.14.
- **Browser does not launch ("Neither Microsoft Edge nor Google Chrome was found" or profile lock):** Install Microsoft Edge or Google Chrome, or switch **Browser to use** in Settings. Close any stray browser windows opened on Startup Finder's profile folders (`profiles\wellfound` or `profiles\apollo`). In development, set `APOLLO_CHROME_PATH` to a specific browser executable path.
- **Expired Wellfound login:** If a run pauses asking you to sign in to Wellfound, click **Show the Wellfound window**, sign in, and click **Continue** (or re-verify under **Settings > Browser and sign-ins > Sign in to Wellfound**).
- **Expired Apollo login:** In browser mode, if Apollo signs out mid-run, the run pauses with a login prompt. Click **Show the Apollo window**, sign in, and click **Continue** (or use **Settings > Browser and sign-ins > Sign in to Apollo** before starting).
- **Invalid Apollo API key (`401`):** Check that you pasted the full key in **Settings > Email discovery > Apollo API key** and clicked **Save settings**, or click **Remove key** + **Save settings** to fall back to browser mode.
- **Apollo API access restrictions (`403`):** Your Apollo plan or API key permissions do not allow `/mixed_people/api_search` or `/people/match`. Check endpoint permissions in Apollo (*Settings > Integrations > API Keys*), or remove the API key in Startup Finder to use browser mode.
- **Rate limits (`429`):** In Apollo API mode, HTTP 429 waits for `retry_after_seconds` (30s default, capped at 120s) up to 3 attempts total before stopping with a rate-limit error; wait a few minutes before retrying. On Wellfound/website checks, increase **Pause between pages** in Settings if sites respond with HTTP 429.
- **Security challenges (Turnstile / verification walls):** On Wellfound, clear the check in the Wellfound window and click **Continue**. On Apollo, enable **Show the Apollo window while a run works** if needed and tick the "Verify you are human" box; if Apollo shows a `"widget error"` (`Security challenge did not complete`), there is nothing to tick and the run stops cleanly—try again later or look up remaining companies manually.
- **Excel permission errors:** If a full Apollo workbook is open in Excel when the run writes to it, Startup Finder saves a complete fallback file named `<stem>_apollo_<run-id>_HHMMSS.xlsx` in the same folder. Close open workbooks before running again, or verify your **Excel folder** in Settings is writable.
- **Empty startup results:** All matching startups in your selected **Team size** range may already be verified in `startups.db`, your team-size filter may be too narrow, or Wellfound returned no cards matching the filter. Check the **Startups** tab or broaden **Team size** in Settings.
- **Unknown email results:** A company marked `unknown` (`Interrupted` in the Startups table) had a credit attempt recorded before a failed/unverified `/people/match` response (API mode) or a post-click capture/challenge error (browser mode). It will not be retried automatically. Review it manually in Apollo; only use **Settings > Advanced: let Apollo check a company again** if you want to spend another credit on it.
- **Resume banner does not appear after closing:** **Resume that run** appears only when Startup Finder starts up and finds a Wellfound scan that was still active (`running`, `paused`, `stopping`, or `interrupted`) when the app closed. Manually stopped, completed, or failed scans do not show the banner—just start a new run (existing companies and Apollo ledger rows remain saved).
- **Missing Telegram notifications or commands not working:** Startup Finder must be open (there is no background service). Confirm **Bot token** and numeric **Chat id** are saved, verify **Test** succeeds in Settings, ensure **Message me when a run finishes or needs me** is checked for outbound alerts, and send commands from the exact configured private chat.

Check `%LOCALAPPDATA%\Startup Finder\logs\app.log` and the **Runs > Details** view for diagnostic context (remove any personal names or domains before sharing logs).

---

## Developer guide

### Architecture and tech stack

- **Desktop shell:** `pywebview` (Edge WebView2 on Windows) opening a local server URL (`http://127.0.0.1:<port>/#<token>`), guarded by a per-launch `X-App-Token`, strict `Content-Security-Policy`, and a Windows single-instance mutex (`Local\StartupFinder`).
- **Backend & UI:** Python 3.14, FastAPI, Uvicorn, plain HTML/CSS/JS in [`app/ui/`](app/ui/) (no frontend build step).
- **Engines:**
  - [`wellfound/startup_agent/`](wellfound/startup_agent/): Playwright browser collector (`wellfound_browser.py`), checkpointed `ScanManager` (`jobs.py`), `WebsiteVerifier` (`verify.py` using `httpx`), SQLite `Store`, and dependency-free OOXML compact exporter (`xlsx.py`).
  - [`Apollo/apollo_tool/`](Apollo/apollo_tool/): Playwright browser driver (`apollo.py`), official REST API client (`apollo_api.py` using `httpx`), `RunManager` (`runner.py`), SQLite credit ledger (`db.py`), email pattern inference (`patterns.py`), DNS MX validation (`email_check.py` using `dnspython`), and `openpyxl` workbook generator (`excel_output.py`).
- **Packaging:** PyInstaller 6 (`onedir` mode) + optional Inno Setup 6 (`ISCC.exe`).

### Folder structure

```text
Internship-Automation/
├── app/                   # Desktop shell, FastAPI server, pipeline, settings, DPAPI, Telegram, UI, tests
├── Apollo/apollo_tool/    # Apollo browser/API clients, SQLite ledger, pattern inference, MX check, Excel writer
├── wellfound/startup_agent/ # Wellfound scan jobs, browser collector, website verifier, SQLite store, exports
├── packaging/             # PyInstaller spec (startup_finder.spec), Inno Setup script (installer.iss), build.ps1
├── scripts/               # dev.ps1 (lint/format/typecheck/tests) and update_readme_media.py (media sync)
├── docs/media/            # Screenshots, demo video, poster image, and media workflow docs
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── SECURITY.md
└── requirements*.txt      # Runtime, build, dev, and pinned lockfile (Python 3.14)
```

### Prerequisites and setup

```powershell
git clone https://github.com/AtulSharmx/Internship-Automation.git
Set-Location Internship-Automation

py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-build.txt -r requirements-dev.txt -c requirements-lock.txt

# Optional for full type-checking via scripts\dev.ps1:
npm install -g pyright
```

### Running locally and fake engine mode

Run the desktop app normally:

```powershell
python -m app
```

Run only the local web UI without creating a `pywebview` window (prints `http://127.0.0.1:<port>/#<token>`):

```powershell
python -m app --no-window --port 8765
```

To test UI flows safely without opening Wellfound/Apollo browsers or touching real credits or your real `%LOCALAPPDATA%\Startup Finder` directory, use the built-in fake engines with an isolated data directory:

```powershell
$env:STARTUP_FINDER_HOME = Join-Path $env:TEMP "startup-finder-dev"
$env:STARTUP_FINDER_FAKE_ENGINES = "1"
python -m app
```

Optional simulated trouble states (`STARTUP_FINDER_FAKE_TROUBLE`): `resume`, `challenge`, `check_failed`, `closed`, or `errors`. Remove development environment variables before running against real sites:

```powershell
Remove-Item Env:STARTUP_FINDER_FAKE_ENGINES -ErrorAction SilentlyContinue
Remove-Item Env:STARTUP_FINDER_FAKE_TROUBLE -ErrorAction SilentlyContinue
Remove-Item Env:STARTUP_FINDER_HOME -ErrorAction SilentlyContinue
```

### Tests, linting, formatting, and type checking

Run all checks (Ruff lint, Ruff format check, Pyright, and all three pytest suites) from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

Available `scripts\dev.ps1` tasks: `check` (default), `lint`, `format` (rewrites files), `typecheck`, and `test`.

Run individual checks or test suites directly:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
pyright

.\.venv\Scripts\python.exe -m pytest app\tests -q
Push-Location Apollo; ..\.venv\Scripts\python.exe -m pytest tests -q; Pop-Location
Push-Location wellfound; ..\.venv\Scripts\python.exe -m pytest -q; Pop-Location
```

### Media synchronization

To update the `README.md` screenshot and video blocks after adding files to `docs/media/screenshots/` or `docs/media/videos/`:

```powershell
py -3.14 scripts\update_readme_media.py
```

See [`docs/media/README.md`](docs/media/README.md) for naming, poster matching, and privacy rules.

### Environment variables

| Variable | Purpose |
|---|---|
| `STARTUP_FINDER_HOME` | Overrides the default `%LOCALAPPDATA%\Startup Finder` data folder (also sets default Excel folder to `%STARTUP_FINDER_HOME%\Excel`). |
| `STARTUP_FINDER_FAKE_ENGINES` | Set to `1` to load in-memory demo engines (`app/fakes.py`) with `*.example` companies and no browser/API calls. |
| `STARTUP_FINDER_FAKE_TROUBLE` | Used with fake engines (`resume`, `challenge`, `check_failed`, `closed`, `errors`) to exercise recovery and error UI paths. |
| `APOLLO_CHROME_PATH` | Optional explicit path to `msedge.exe` or `chrome.exe` for Apollo browser launches. |
| `APOLLO_*` | `app/engines.py` sets `APOLLO_PROFILE_DIR`, `APOLLO_DB_PATH`, `APOLLO_IMPORTS_DIR`, `APOLLO_UPLOADS_DIR`, `APOLLO_EXPORTS_DIR`, `APOLLO_LOGS_DIR`, `APOLLO_PEOPLE_PAGES`, `APOLLO_BROWSER`, and `APOLLO_HEADLESS=0` before importing `apollo_tool`. |

*(Startup Finder does not require `.env` files; manage user configuration in the Settings UI. Engine modules still call `load_dotenv()` on optional git-ignored `Apollo/.env` / `wellfound/.env` files for engine-level development, with app-managed paths and Settings taking precedence.)*

---

## Data, privacy, and security

Startup Finder stores all runtime data locally in `%LOCALAPPDATA%\Startup Finder` (or `%STARTUP_FINDER_HOME%` if set):

| Path | Contents |
|---|---|
| `settings.json` | User preferences; `apollo_api_key_protected` and `telegram_token_protected` are encrypted with Windows DPAPI (current Windows user/machine only). |
| `setup.json` | First-run sign-in flags (`wellfound`, `apollo`, `dismissed`). |
| `data\startups.db` | Wellfound SQLite store: discovered companies, website verification records, scan jobs, and checkpoints. |
| `data\apollo.db` | Apollo SQLite ledger: company statuses, credit flags, people rows, and run records. |
| `data\runs.jsonl` | Recent run summaries (capped at 500 runs, max 150 activity lines per run). |
| `profiles\wellfound`, `profiles\apollo` | App-owned Edge/Chrome user-data profiles storing site sign-ins. |
| `imports\`, `imports\uploads\` | Per-run CSV inputs and uploaded company lists (pruned after 90 days). |
| `logs\app.log` | Rotating log file (2 MB, 3 backups); app token, API key, and Telegram token are redacted, and `.png`/`.html` diagnostics are pruned after 30 days. |

- **No cloud backend:** Network traffic goes only to Wellfound, company websites being verified, DNS/MX resolvers, Apollo (browser or `api.apollo.io`), and Telegram if configured.
- **Security vulnerabilities:** Do not open a public GitHub issue for security bugs. Follow [`SECURITY.md`](SECURITY.md) to report vulnerabilities privately.

---

## Limitations and legal disclaimers

- **Windows only:** Designed for Windows 10/11 (64-bit) with Edge or Chrome. There is no background service, scheduler, auto-updater, or web-hosted version.
- **No affiliation:** This project is an independent tool and is **not affiliated with, endorsed by, or sponsored by Wellfound or Apollo.io**.
- **Automated access and Terms of Service:** Startup Finder automates your own Wellfound and Apollo browser sessions (or your Apollo API key). Both platforms restrict automated access in their Terms of Service; using automation on your accounts is at your own risk and may result in rate limits, challenges, or account restrictions.
- **No verification bypass:** Startup Finder never solves, clicks through, or bypasses CAPTCHAs, Cloudflare Turnstile checks, logins, or plan walls; it pauses or stops for manual user action.
- **Personal data responsibility:** Contact names and email addresses collected in SQLite and Excel files are stored locally on your machine. Pattern-guessed addresses are unverified candidates; validate them and follow applicable privacy and anti-spam laws before outreach.

---

## Contributing and license

- Contributions are welcome—open a short issue first to discuss the change and read [`CONTRIBUTING.md`](CONTRIBUTING.md) for ground rules and PR checks.
- Release notes are tracked in [`CHANGELOG.md`](CHANGELOG.md).
- Licensed under the [MIT License](LICENSE). Copyright (c) 2026 Atul Sharma.
