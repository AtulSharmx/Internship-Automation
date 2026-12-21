<div align="center">

# Startup Finder

**Find small startups on Wellfound, check their websites, and get one founder email per startup from Apollo, in a simple Excel sheet.**

[![Latest release](https://img.shields.io/github/v/release/AtulSharmx/Internship-Automation?style=flat&color=287C78&label=release)](https://github.com/AtulSharmx/Internship-Automation/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-287C78?style=flat)](LICENSE)

[Video Guide](#video-guide) · [Quick Start](#quick-start) · [What It Does](#what-it-does) · [Screenshots](#screenshots) · [How to Use](#how-to-use) · [Troubleshooting](#troubleshooting) · [License](#license)

</div>

---

## Video Guide

> Since `v1.1.0`, Apollo works through your API key only: no Apollo sign-in window and no "Verify you are human" check. The video shows the older Apollo sign-in step; use [Get your Apollo API key](#get-your-apollo-api-key) instead.

Watch the complete first-time setup and end-to-end walkthrough on YouTube — from launching `StartupFinder.exe` and signing in to Wellfound, to running discovery and opening your Excel results.

<div align="center">

[![Watch Full Setup Guide of Startup Finder on YouTube](https://i.ytimg.com/vi/0XhoUK0yf1I/maxresdefault.jpg)](https://youtu.be/0XhoUK0yf1I)

**[Watch Full Setup Guide on YouTube (FULL SETUP GUIDE OF INTERNSHIP AUTOMATION)](https://youtu.be/0XhoUK0yf1I)**

</div>

<details>
<summary>Repository demo clip (69.7s MP4, 2.5 MB)</summary>

<div align="center">

<!-- media:videos:start -->
[![Watch product walkthrough — Startup Finder Demo](docs/media/videos/poster.jpg)](docs/media/videos/startup-finder-demo.mp4)

[Watch product walkthrough](docs/media/videos/startup-finder-demo.mp4) — Startup Finder Demo (MP4, 2.5 MB)
<!-- media:videos:end -->

</div>

> GitHub does not play repository `.mp4` files inline. Click the thumbnail or **Watch product walkthrough** above to open the video file.

</details>

---

## Quick Start

Needs **Windows 10 or 11 (64-bit)**, **Microsoft Edge or Google Chrome** (for Wellfound), and an **Apollo API key** (for emails). No Python, no Git.

### Option 1: Download the Windows app (recommended)

1. Open the [latest release](https://github.com/AtulSharmx/Internship-Automation/releases/latest) and download `StartupFinder-1.1.0-windows.zip`.
2. Right-click the ZIP, choose **Extract All**, open the `StartupFinder` folder and double-click `StartupFinder.exe`.

Or paste this into **PowerShell** to download, extract and open it in one go:

```powershell
$ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest -Uri "https://github.com/AtulSharmx/Internship-Automation/releases/download/v1.1.0/StartupFinder-1.1.0-windows.zip" -OutFile "StartupFinder-1.1.0-windows.zip"; Expand-Archive .\StartupFinder-1.1.0-windows.zip -DestinationPath . -Force; Set-Location .\StartupFinder; .\StartupFinder.exe
```

- **First launch warning:** `StartupFinder.exe` is not code-signed, so Windows SmartScreen may pop up. Click **More info** -> **Run anyway**.
- **Keep `_internal\` next to `StartupFinder.exe`:** Both live inside the extracted `StartupFinder\` folder.
- **Check the download:** `Get-FileHash .\StartupFinder-1.1.0-windows.zip -Algorithm SHA256` must match the SHA-256 on the release page.
- **Mac:** not available yet.

### Option 2: Run from source (for developers)

Requires **Git** and **Python 3.14** (if missing, run `winget install Python.Python.3.14 Git.Git` first). This clones the repo, enters it, creates `.venv`, installs locked dependencies, and opens the app:

```powershell
git clone https://github.com/AtulSharmx/Internship-Automation.git; Set-Location Internship-Automation; py -3.14 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-lock.txt; .\.venv\Scripts\python.exe -m app
```

<details>
<summary>Option 3: Clone & build your own standalone EXE or installer locally (1 command)</summary>

This clones the repo, installs runtime + build dependencies, runs `packaging\build.ps1` (pytest + PyInstaller), and launches the locally built EXE at `dist\StartupFinder\StartupFinder.exe`:

```powershell
git clone https://github.com/AtulSharmx/Internship-Automation.git; Set-Location Internship-Automation; py -3.14 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt -c requirements-lock.txt; powershell -ExecutionPolicy Bypass -File packaging\build.ps1; .\dist\StartupFinder\StartupFinder.exe
```

If [Inno Setup 6](https://jrsoftware.org/isdl.php) (`ISCC.exe`) is installed, `packaging\build.ps1` also creates a per-user installer at `dist\StartupFinder-Setup.exe` (installs to `%LOCALAPPDATA%\Programs\Startup Finder` without an admin prompt).

| Package | Location |
|---|---|
| Released portable ZIP (`v1.1.0`) | `StartupFinder\StartupFinder.exe` + `_internal\` |
| Locally built PyInstaller EXE | `dist\StartupFinder\StartupFinder.exe` + `_internal\` |
| Locally built Inno Setup 6 installer | `dist\StartupFinder-Setup.exe` |

</details>

---

## What it does

```mermaid
flowchart LR
    A[Wellfound] --> B[Find new startups]
    B --> C[Check official websites]
    C --> D{Find emails?}
    D -- yes --> E[Apollo API: founder's work email]
    E --> F{Enough emails?}
    F -- no --> B
    F -- yes --> G[Excel: Startup, Domain, Name, Role, Email]
    D -- no --> H[Wellfound sheet]
```

- **Finds small startups on Wellfound:** Searches your team-size range (`1-10` by default) and skips startups found in earlier runs.
- **Checks every website:** Confirms each company's website really responds on its own domain before Apollo is asked anything.
- **Gets one founder email per startup from Apollo's API:** Founders and leaders first, **work email only** (no phone numbers, no personal emails).
- **Keeps going until it has your emails:** Ask for 10 emails and it looks at more startups until it has 10, Wellfound has nothing new, or 5 rounds have run.
- **Never charges twice:** Writes every lookup to a credit ledger (`apollo.db`) before the paid call, and never spends more credits than the number you asked for.
- **Simple Excel:** One sheet with `Startup`, `Domain`, `Name`, `Role`, `Email`, only for emails Apollo verified.

---

## Screenshots

Captured using the app's built-in demo data (`STARTUP_FINDER_FAKE_ENGINES=1`, with example `*.example` domains).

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

## How to Use

### 1. First-time setup
1. On **Set up Startup Finder**, click **Open Wellfound**, sign in inside the browser window, then click **I have signed in**.
2. Paste your Apollo API key (see below) and click **Test and save**. A green **Key works** means you are ready.
3. Click **Continue to Startup Finder**.

Your Wellfound login stays in Startup Finder's own browser profile under `%LOCALAPPDATA%\Startup Finder\profiles\`.

#### Get your Apollo API key
1. Sign in at [app.apollo.io](https://app.apollo.io) and open **Settings > Integrations > API Keys**.
2. Click **Create new key**, give it a name, and turn on **Set as master key**. A key without it cannot search people, and Apollo answers `403`.
3. Copy the key with no spaces, paste it in Startup Finder and click **Test key** (Settings) or **Test and save** (setup). The test is a free one-person search and spends no credit.

> [!NOTE]
> On Apollo's free plan, the API only works for accounts made with a **work email**. An account made with Gmail or another personal email gets `403` even with a master key.

### 2. Start a run
1. On **Home**, enter **Emails to find** (`1–200`, default `25`) and leave **Find emails in Apollo** checked. With it unchecked, the number means new startups.
2. Click **Start run**.
3. Follow live progress across the four stages (`Find startups`, `Check websites`, `Find emails`, `Excel file`), **Apollo credits used**, and the **Activity** log.
4. Click **Stop run** anytime to stop cleanly after the current page/company without losing saved results.

With **First retry startups whose website was missing last time** enabled in Settings, the scan gives up to half of its budget (`min(candidates, max(1, N // 2))`) to incomplete/unverified-website startups before finding new ones.

### 3. How Apollo is used & credits

Startup Finder calls `https://api.apollo.io/api/v1`: `/mixed_people/api_search` (free) to list people at the startup, then `/people/match` for one person, asking for the **work email only** (`reveal_personal_emails`, `reveal_phone_number` and waterfall flags all `false`). No Apollo window opens.

Each round asks Wellfound for twice the emails still missing, because many tiny startups have nobody in Apollo. A run stops when it has the emails, when Wellfound has nothing new, or after 5 rounds.

> [!IMPORTANT]
> **How Apollo credits and the ledger work**
> - **Credit cap:** A Home run for `N` emails never spends more than `N` credits. An own-list run caps at the limit you enter (`0–100`). A resumed run uses **Number per run** from Settings.
> - **Reserved before lookup:** Right before calling `/people/match`, the ledger writes `status = 'attempting'` with `credit_spent = 1`.
> - **Uncertain lookups are not refunded:** If `/people/match` returns no verified email, the company is marked `unknown`. That credit still counts against the run's cap and the company is not retried automatically.
> - **No candidate costs `0` credits:** If Apollo has nobody with an email at a startup, it is marked `no_candidate` (`0` credits) and the run moves on to the next startup.

### 4. Security checks, Continue & Resume
- **Never bypassed:** Startup Finder never solves or bypasses CAPTCHAs, Cloudflare checks or logins.
- **Wellfound check / login:** The scan pauses at its checkpoint; click **Show the Wellfound window**, complete the check or sign-in, then click **Continue**.
- **Resume after crash/close:** If the app closes while a Wellfound scan is active, the next launch shows **Your last search stopped before it finished** with **Resume that run**, continuing from the saved checkpoint.

### 5. Excel outputs, Startups, Runs & Own-list import
- **Open Excel / Show in folder:** Opens the generated `.xlsx` workbook or its folder (`Documents\Startup Finder` by default).
  - **Emails sheet (`startup_emails_<run-id>.xlsx`):** One sheet, `Emails`, with `Startup`, `Domain`, `Name`, `Role`, `Email`. Only emails Apollo verified in this run are listed; startups where Apollo had nobody are left out. Text starting with `=` is saved as plain text. If the file is open in Excel, a `_HHMMSS.xlsx` copy is saved beside it.
  - **Wellfound sheet (`wellfound-sheet-<timestamp>.xlsx`):** Written when emails are turned off, or via **Startups > Export all** (`Startup Name`, `Website`, `Platform`, `Members`).
- **Startups & Runs tabs:** Browse/search all discovered startups and their website/email status, or inspect up to 500 past runs and their 150-line activity logs.
- **Use my own list instead:** Expand on **Home** to upload `.xlsx`, `.xlsm`, `.csv`, or `.json` (≤ 25 MB) with company name and website/domain columns, set a credit limit (`0–100`), and run only the email step (`0` rebuilds from existing ledger data with no lookups). Uploaded files are pruned after 90 days.

### 6. Optional Telegram & Company Reset
- **Telegram:** Create a bot with `@BotFather`, paste the token in **Settings > Telegram**, click **Find my chat**, and send `/start` in private chat within 60s (or enter your numeric **Chat id** and click **Test**), then **Save settings**. While Startup Finder is open, it sends run alerts + finished Excel attachments (when notifications are on) and accepts `/status`, `/run`, and `/stop` only from your configured chat id.
- **Reset a company:** In **Settings > Advanced: let Apollo check a company again**, enter a domain and type `RESET` (blocked while a run is active). This deletes that domain from `apollo.db` (`companies` and `people`), allowing a future run to spend **another Apollo credit** on it (does not delete Wellfound `startups.db`).

<details>
<summary>All Settings reference</summary>

Open **Settings** and click **Save settings** (disabled during active runs). Saved API keys and Telegram tokens are encrypted with Windows DPAPI and never sent back to the UI in clear text.

| Setting | Default | Range / Options |
|---|---|---|
| Team size | `1` to `10` | `1-10`, `11-50`, `51-200`, `201-500`, `501-1000`, `1001-5000`, `5000+` |
| Number per run | `25` | `1–200`: emails to find (new startups when emails are off); also the credit cap on Resume and `/run` |
| Pause between pages | `2` s | `0.5–60` |
| Retries per page | `2` | `0–5` |
| First retry startups whose website was missing last time | On | On / Off |
| Find emails after finding startups | On | On / Off |
| People pages per company | `2` | `1–5` |
| Apollo API key | Blank | Needed for emails (DPAPI-encrypted); **Test key** checks it for free |
| Browser to use | `msedge` | `msedge` or `chrome` |
| Telegram bot token / chat id | Blank | Optional (token DPAPI-encrypted; numeric chat id) |
| Message me when a run finishes or needs me | On | On / Off (controls outbound alerts) |
| Excel folder | `Documents\Startup Finder` | Any folder (`%STARTUP_FINDER_HOME%\Excel` in dev override) |

</details>

---

## Troubleshooting

- **EXE doesn't open / exits right away:** Only one instance can run at a time (`Local\StartupFinder` mutex). Also keep `_internal\` beside `StartupFinder.exe` and ensure Microsoft Edge WebView2 Runtime is installed.
- **SmartScreen warning:** The app is unsigned; verify the ZIP hash, then choose **More info > Run anyway**.
- **Python / dependency errors:** Source runs require **Python 3.14** (`py -3.14 --version`).
- **Browser won't launch:** Ensure Edge or Chrome is installed, switch **Browser to use** in Settings, or close stray browser windows using Startup Finder's profile.
- **Expired Wellfound login:** Open the Wellfound window when prompted (or via **Settings > Browser and sign-in**), sign in, and click **Continue**.
- **Apollo does not accept the key:** Press **Test key** in Settings; the message includes Apollo's own words. `401` = the key is wrong (copy it again, no spaces). `403` = the key is not a master key, or the Apollo account was made with Gmail on the free plan (see [Get your Apollo API key](#get-your-apollo-api-key)). `429` = Apollo's rate limit; wait and run again.
- **Excel has fewer emails than asked:** Wellfound ran out of new startups in your team-size range, or 5 rounds passed. Widen **Team size** in Settings and run again.
- **Wellfound security check:** Complete it in the Wellfound window and click **Continue**.
- **Excel file locked / missing:** If the Excel file is open, a complete `_HHMMSS.xlsx` fallback is saved next to it. Check **Settings > Files > Excel folder**.
- **Empty startup results:** All startups in your team-size range may already be verified, or the range is too narrow; inspect the **Startups** tab or widen **Team size**.
- **`unknown` email status:** An Apollo lookup attempt failed or returned no verified email after reserving a credit; review manually in Apollo (never retried automatically unless you use **Advanced reset**).
- **Resume banner missing:** Appears only when an active scan (`running`, `paused`, `stopping`, `interrupted`) was interrupted by closing/crashing; manually stopped, finished, or failed runs just start fresh.
- **Telegram silent:** App must be open; verify **Test** and **Find my chat** in Settings and confirm **Message me when a run finishes or needs me** is enabled.

Logs live at `%LOCALAPPDATA%\Startup Finder\logs\app.log` (secrets redacted; check for company names before sharing).

---

<details>
<summary>Developer guide (architecture, tests, media sync, env vars, data paths)</summary>

### Architecture & stack
- **Desktop shell:** `pywebview` (Edge WebView2) + local FastAPI/Uvicorn server on `127.0.0.1` (`X-App-Token`, strict CSP, Windows mutex).
- **UI:** Plain HTML/CSS/JS in [`app/ui/`](app/ui/).
- **Engines:** [`wellfound/startup_agent/`](wellfound/startup_agent/) (Playwright collector, checkpointed `ScanManager`, `httpx` `WebsiteVerifier`, SQLite `Store`, OOXML exporter) and [`Apollo/apollo_tool/`](Apollo/apollo_tool/) (`ApolloApi` over `httpx`, `RunManager`, SQLite credit ledger, `openpyxl` writer).

### Run checks & fake-engine mode
Install dev tools with `.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt -r requirements-dev.txt -c requirements-lock.txt` and `npm install -g pyright`, then run:

```powershell
# Run lint, format check, pyright, and all 3 pytest suites (app, Apollo, wellfound)
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1

# Run UI safely with built-in demo data in an isolated temp folder
$env:STARTUP_FINDER_HOME = "$env:TEMP\startup-finder-dev"; $env:STARTUP_FINDER_FAKE_ENGINES = "1"; .\.venv\Scripts\python.exe -m app

# Sync README media blocks after adding files to docs/media/
py -3.14 scripts\update_readme_media.py
```

- **CLI flags:** `python -m app --no-window --port 8765` serves the local UI without a desktop window.
- **Env vars:** `STARTUP_FINDER_HOME`, `STARTUP_FINDER_FAKE_ENGINES=1`, `STARTUP_FINDER_FAKE_TROUBLE` (`resume`, `errors`, `badkey`), plus internal `APOLLO_*` overrides set by [`app/engines.py`](app/engines.py).
- **Local data (`%LOCALAPPDATA%\Startup Finder`):** `settings.json` (DPAPI-encrypted secrets), `setup.json`, `data\startups.db`, `data\apollo.db`, `data\runs.jsonl` (max 500 runs), `profiles\wellfound`, `imports\` (90-day pruning), `logs\app.log` (2 MB rotating, 30-day diagnostic pruning).

</details>

---

## Privacy & Legal Disclaimers

- **Local only:** Credentials (`apollo_api_key_protected`, `telegram_token_protected`) are encrypted with Windows DPAPI; people and company data stay on your machine. Uninstalling or deleting the portable folder leaves `%LOCALAPPDATA%\Startup Finder` intact—delete it manually to remove all local data.
- **No affiliation & Terms of Service:** Independent project, **not affiliated with or endorsed by Wellfound or Apollo.io**. Using automation on your accounts is at your own risk and subject to each platform's Terms of Service. Follow applicable privacy and outreach laws when you email anyone.
- **Security & Contributing:** Report security bugs privately via [`SECURITY.md`](SECURITY.md). See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CHANGELOG.md`](CHANGELOG.md).

### License

[MIT License](LICENSE) — Copyright (c) 2026 Atul Sharma.
