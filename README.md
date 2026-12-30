<div align="center">

<img src="app/ui/icon.svg" width="72" alt="Startup Finder icon">

# Startup Finder

**Find startups that are hiring, get one founder's work email for each, and write to them from Gmail. A free app for Windows, Mac and Linux.**

[![Latest release](https://img.shields.io/github/v/release/AtulSharmx/Internship-Automation?style=flat&color=4F46E5&label=release)](https://github.com/AtulSharmx/Internship-Automation/releases/latest)
[![Windows, macOS and Linux](https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-4F46E5?style=flat)](#download)
[![License: MIT](https://img.shields.io/badge/license-MIT-4F46E5?style=flat)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/AtulSharmx/Internship-Automation?style=flat&color=f5c518&label=stars)](https://github.com/AtulSharmx/Internship-Automation/stargazers)
[![Downloads](https://img.shields.io/github/downloads/AtulSharmx/Internship-Automation/total?style=flat&color=2ea44f&label=downloads)](https://github.com/AtulSharmx/Internship-Automation/releases)

[Download for Windows](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-Setup.exe) · [Download for Mac](https://github.com/AtulSharmx/Internship-Automation/releases/latest)

Website: https://startupfinder.pages.dev/

![Startup Finder demo](docs/media/demo.gif)

[Video guide](https://youtu.be/CzZgp8IPOKw) | [Download](#download) | [Set up](#first-time-setup) | [How to use](#how-to-use) | [Credits](#apollo-credits) | [Troubleshooting](#troubleshooting) | [FAQ](#faq)

<br>

<a href="https://youtu.be/CzZgp8IPOKw"><img src="docs/media/video-thumbnail.png" width="860" alt="Watch the Startup Finder video guide on YouTube: from download to your first email, 12 minutes"></a>

**[Watch the full video guide on YouTube](https://youtu.be/CzZgp8IPOKw)** (12 min): install, add your Apollo key, connect Telegram, run a search and get the emails in Excel.

</div>

---

## What it does

You say how many emails you want. Startup Finder does the rest:

1. **Finds new startups** on [Wellfound](https://wellfound.com) in the team size you choose, plus **Y Combinator** startups that are hiring: active, 1 to 50 people, from batches of the last two years. A startup you already have is skipped, so every run brings new ones.
2. **Checks each website** really works before anything is spent on that company.
3. **Gets one work email per startup** from Apollo, using your own API key: the founder, the tech lead or the hiring person, as you choose.
4. **Saves an Excel file** with one simple sheet: Startup, Domain, Name, Role, Email.
5. **Writes the email for you.** On the Emails screen, **Write email** drafts a short note signed with your profile. **Open in Gmail** opens it ready to send. You read it and press Send yourself; the app never sends mail.
6. **Reminds you to follow up.** Mark an email as sent, and after 5 days with no answer a follow-up is ready to open in Gmail.

It keeps going round by round until it has the emails you asked for. When there are no new startups left, it tells you and shows how to find more.

```mermaid
flowchart LR
    W[Wellfound] --> F[New startups]
    Y[Y Combinator<br>hiring list] --> F
    F --> D[Skip duplicates]
    D --> C[Check websites]
    C --> A[Apollo API<br>one work email each]
    A --> E{Enough emails?}
    E -- no, next round --> F
    E -- yes --> X[Excel file]
    X --> G[Write email<br>Open in Gmail]
    G --> U[Follow-up<br>after 5 days]
```

---

## Download

You only download the app. No Python, no Git, no coding, nothing to clone.

### Windows

**Needs:** Windows 10 or 11 (64-bit), and Microsoft Edge or Google Chrome.

| | File | Use it when |
|---|---|---|
| **Installer** (recommended) | [`StartupFinder-Setup.exe`](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-Setup.exe) | You want a Start menu shortcut and an uninstaller, like any normal app. No admin rights needed. |
| Portable | [`StartupFinder-windows.zip`](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-windows.zip) | You want to run it from a folder without installing. |

**Installer:** download it, double-click, then **Next** until it finishes. Open **Startup Finder** from the Start menu.

**Portable:** right-click the ZIP, choose **Extract All**, open the `StartupFinder` folder and double-click `StartupFinder.exe`. Keep the `_internal` folder next to it. Or do it all from PowerShell:

```powershell
$ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest "https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-windows.zip" -OutFile StartupFinder-windows.zip; Expand-Archive .\StartupFinder-windows.zip -DestinationPath . -Force; .\StartupFinder\StartupFinder.exe
```

> [!NOTE]
> **"Windows protected your PC"?** The app is not code-signed yet, so SmartScreen warns about it the first time. Click **More info**, then **Run anyway**. To check the file is the real one, compare `Get-FileHash .\StartupFinder-Setup.exe` with the SHA-256 on the [release page](https://github.com/AtulSharmx/Internship-Automation/releases/latest).

### Mac

**Needs:** macOS 12 or later, and Google Chrome or Microsoft Edge (Safari cannot be driven by the app).

| Your Mac | File |
|---|---|
| Apple chip (M1, M2, M3, M4) | [`StartupFinder-mac-arm64.dmg`](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-mac-arm64.dmg) |
| Intel | [`StartupFinder-mac-x86_64.dmg`](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-mac-x86_64.dmg) |

Not sure which? Apple menu > **About This Mac**: "Chip: Apple M..." means Apple chip, "Processor: Intel" means Intel.

Open the `.dmg` and drag **Startup Finder** onto **Applications**. Then open it from Applications or Launchpad.

> [!NOTE]
> **"Apple could not verify Startup Finder"?** The app is not signed with a paid Apple developer account yet, so macOS blocks it the first time. Click **Done**, open **System Settings > Privacy & Security**, scroll down and click **Open Anyway** next to Startup Finder, then confirm. You only do this once.

### Linux

**Needs:** Ubuntu 24.04 or another recent 64-bit Linux desktop (x86_64) and a desktop keyring such as GNOME Keyring or KWallet. The browser comes with the app (Firefox); Google Chrome or Microsoft Edge are only needed if you choose them in Settings.

| | File | Use it when |
|---|---|---|
| **AppImage** | [`StartupFinder-x86_64.AppImage`](https://github.com/AtulSharmx/Internship-Automation/releases/latest/download/StartupFinder-x86_64.AppImage) | You want one file that runs on almost any distro, with nothing installed. |
| **.deb** (recommended on Ubuntu/Debian) | [`startup-finder_1.4.0_amd64.deb`](https://github.com/AtulSharmx/Internship-Automation/releases/latest) | You are on Ubuntu or Debian and want it in the app menu like any normal app. |

**AppImage:** download it, then run `chmod +x StartupFinder-x86_64.AppImage && ./StartupFinder-x86_64.AppImage`. It shows its window with the system's WebKit2GTK library: on Debian or Ubuntu install it once with `sudo apt install gir1.2-webkit2-4.1`.

**.deb:** download it, then run `sudo apt install ./startup-finder_1.4.0_amd64.deb` — it pulls in the WebKit2GTK library the app needs and the libraries its bundled Firefox uses. The version in the file name changes with each release: use the name of the file you actually downloaded. (`sudo dpkg -i startup-finder_1.4.0_amd64.deb` works too; if it complains about missing packages, run `sudo apt-get install -f`.)

**Browser:** Firefox is the default on Linux, and it **ships inside the app**: Playwright's own Firefox, not the Firefox from your distro's repositories. Installing or uninstalling the system Firefox changes nothing — the app always uses its own copy, which grew the Linux download from about 154 MB to about 263 MB. **Settings > Browser to use** can switch to Chrome or Edge instead; those you install yourself.

> [!NOTE]
> **"No keyring is available"?** Your API keys are kept in the desktop keyring, not in a file. Install one with `sudo apt install gnome-keyring libsecret-1-0`, then log out and back in so your login keyring is unlocked.

---

## What you need before you start

| Account | Why | Cost |
|---|---|---|
| **Wellfound** account | Most startups are found here, in your own signed-in browser window. | Free |
| **Apollo** account and **API key** | Finds the work email. Needs a **master key**, and on the free plan an account made with a **work email** (not Gmail). | Free plan has monthly credits; 1 credit per email found |
| **Groq** key *(optional)* | Makes each drafted email mention what that startup does. Without it you get a plain, good email. | Free |
| **Telegram** bot *(optional)* | Get a message when a run finishes or needs you. | Free |

---

## First-time setup

The app opens on **Set up Startup Finder**. It takes about five minutes.

1. **Sign in to Wellfound.** Click **Open Wellfound**, sign in in the window that opens, then click **I have signed in**. The sign-in stays saved on your laptop.
2. **Add your Apollo API key.** Paste it and click **Test and save**. A green **Key works** means you are ready. The test is free.
3. **Telegram** is optional; you can add it later in Settings.
4. Click **Continue to Startup Finder**. A short tour shows each part of the app; close it with **X** or Esc, and find it again under **Settings > Take the tour**.

### Get your Apollo API key

1. Sign in at [app.apollo.io](https://app.apollo.io) and open **Settings > Integrations > API Keys**.
2. Click **Create new key**, give it a name, and turn on **Set as master key**. Without it Apollo refuses people searches (error `403`).
3. Copy the key with no spaces and paste it into Startup Finder.

> [!IMPORTANT]
> On Apollo's free plan the API only works for accounts made with a **work email**. An account made with Gmail or another personal email gets `403` even with a master key.

---

## How to use

### 1. Start a run

On **Home**, in **Start a new run**:

- **Emails to find:** how many work emails you want (1 to 200).
- **Whose email:** Founder or CEO, Tech lead or CTO, or Hiring or HR. If a startup has nobody in that role, you get its founder.
- **Find emails in Apollo:** leave it on. Turn it off to only collect startups, with no credits spent.

Click **Start run**.

### 2. While it runs

The run card shows four steps (**Find startups**, **Check websites**, **Find emails**, **Excel file**), how long it has been running, and four live numbers: startups found, websites checked, emails found and Apollo credits used. The sidebar shows that a run is on, and for how long, from any screen.

- **Stop run** stops cleanly. Everything found so far is saved and written to Excel.
- If **Wellfound asks you to verify** or sign in again, a notice appears at the top of **Home**. Click **Show the Wellfound window**, finish the check there, then **Continue**. The app never gets past a security check for you.
- If the app closes in the middle, the next start offers **Resume run** to pick up where it stopped.

### 3. When it finishes

Click **Open Excel** or **Show in folder**. Files are saved in `Documents\Startup Finder` on Windows, `Documents/Startup Finder` on a Mac and `~/Documents/Startup Finder` on Linux (change it in **Settings > Files**) as `Startup Finder.xlsx`. The next run never overwrites it: it saves `Startup Finder (1).xlsx`, then `(2)`, the way Windows names copies. The sheet has one row per verified email:

| Startup | Domain | Name | Role | Email |
|---|---|---|---|---|

### 4. Write to them

Open **Emails**. Fill in **Your profile** once: your name, the job you want, one or two lines about you, and a link to your work. Then on any row:

1. **Write email** drafts a short email to that person, signed with your profile.
2. Read it and change anything you like. **Write again** gives a new draft; **Copy** copies it.
3. **Open in Gmail** opens Gmail's new-email window with To, Subject and Message filled in. Press **Send** there.

### 5. Follow up

1. After you press Send in Gmail, click the tick (**Mark as sent**) on that row. The app saves the date, the startup and the email.
2. After 5 days with no answer, the startup shows under **Follow-up due** at the top of **Emails**. **Write follow-up** has a short reminder ready, and **Open in Gmail** opens it filled in. You press Send.
3. Click **Follow-up sent** when it is done. Each startup gets one follow-up.
4. Set the status to **Replied**, **Interview** or **Rejected** when you hear back; it then leaves the list. **Not sent** undoes a mistake.

The app cannot see your Gmail, so it only knows what you mark here.

### Other screens

- **Startups:** every startup found, where it came from (Wellfound or Y Combinator), its website check and email status. **Export all** writes them to Excel.
- **Runs:** every run with what it found and spent. Click one for its details, Excel file and activity log.
- **Use my own list instead** (bottom of Home): upload an `.xlsx`, `.csv` or `.json` with company names and websites, and only the email step runs. Startups you already have are skipped.

---

## Apollo credits

Startup Finder is careful with your credits:

- **A run never spends more credits than the emails you asked for.** Ask for 10, spend at most 10.
- **1 credit only when Apollo gives a work email.** Startups where Apollo has nobody cost nothing.
- **Work email only.** It never asks for phone numbers or personal emails, which cost extra.
- **No company is charged twice.** Every lookup is written to a ledger on your laptop before it is paid for.
- **No duplicates.** A startup already looked up or already emailed is skipped before Apollo is called, across all runs and both sources. `acme.com`, `www.acme.com` and `app.acme.com` count as one startup. A startup where Apollo had nobody cost nothing, so it is checked again after 7 days.
- **No founder twice.** If Apollo's free search shows a founder you already have from another startup, no credit is spent. Apollo shows the email only after the paid lookup, so if it lists one founder under two ids, that credit is spent, but the email is not listed again.
- **The key test is free.** It is a one-person search that spends no credit.

<details>
<summary>Exactly what is sent to Apollo</summary>

The app calls `https://api.apollo.io/api/v1`:

1. `POST /mixed_people/api_search` (free) to list people at the startup's domain.
2. `POST /people/match` for one chosen person, with `reveal_personal_emails`, `reveal_phone_number` and the waterfall options all set to `false`.

Before `/people/match` the ledger (`apollo.db`) marks the company `attempting` with one credit reserved. If Apollo returns no verified email the company is marked `unknown`; that credit still counts toward the run's limit, and the company is not tried again on its own. You can allow one more try under **Settings > Advanced: let Apollo check a company again**.

</details>

---

## Screenshots

<!-- media:screenshots:start -->
![Home screenshot: a run at work: four steps and live numbers](docs/media/screenshots/home.png)

*Home: a run at work: four steps and live numbers*

![Startups screenshot: every startup found, where it came from and its website check](docs/media/screenshots/startups.png)

*Startups: every startup found, where it came from and its website check*

![Emails screenshot: every email found, ready to write to](docs/media/screenshots/emails.png)

*Emails: every email found, ready to write to*

![Write email screenshot: a drafted email you check, then open in Gmail](docs/media/screenshots/email-draft.png)

*Write email: a drafted email you check, then open in Gmail*

![Run details screenshot: what one run found and what it spent](docs/media/screenshots/run-details.png)

*Run details: what one run found and what it spent*

![Settings screenshot: search, email, browser and notification options](docs/media/screenshots/settings.png)

*Settings: search, email, browser and notification options*

*The screenshots in this repository use the app's built-in demo data; the company names and domains are made up.*
<!-- media:screenshots:end -->

---

## Settings

Open **Settings**, change what you need, and click **Save settings**. A bar with **Unsaved changes** stays at the bottom until you do. Keys and tokens are stored encrypted on your laptop (Windows DPAPI, the Mac Keychain or the Linux keyring) and are never shown again in clear text.

| Setting | Default | What it does |
|---|---|---|
| Team size | 1 to 10 | Only Wellfound startups with this many people |
| Number per run | 25 | The number Home starts with (1 to 200) |
| Pause between pages | 2 s | Longer is gentler on Wellfound (0.5 to 60) |
| Retries per page | 2 | How often to retry a page that fails (0 to 5) |
| First retry startups whose website was missing | On | Gives those another chance before new ones |
| Also take hiring startups from Y Combinator | On | Active, hiring, 1 to 50 people, batches of the last two years |
| Find emails after finding startups | On | The Apollo step |
| People pages per company | 2 | More pages find more people but take longer (1 to 5) |
| Apollo API key | | Needed for emails; **Test key** checks it for free |
| Browser to use | Firefox (Linux, bundled with the app), Edge (Windows), Chrome (Mac) | Firefox, Edge or Chrome, for Wellfound |
| Telegram bot token and chat id | | Optional run messages; **Find my chat** fills in the id |
| Excel folder | `Documents\Startup Finder` | Where each run's file goes |

---

## Troubleshooting

| Problem | What to do |
|---|---|
| SmartScreen blocks the app | Click **More info**, then **Run anyway**. See [Download](#windows). |
| Mac says it cannot verify the app | **System Settings > Privacy & Security > Open Anyway**. See [Mac](#mac). |
| AppImage will not run | Make it executable first: `chmod +x StartupFinder-x86_64.AppImage`, then run it again. See [Linux](#linux). |
| "No keyring is available" | Install the desktop keyring: `sudo apt install gnome-keyring libsecret-1-0`, then log out and back in. See [Linux](#linux). |
| Firefox says it is not downloaded | The bundled Firefox is missing from this copy of the app — download the app again, or choose Chrome or Edge in Settings. See [Linux](#linux). |
| App does not open | Only one copy can run at a time; check the taskbar. For the portable ZIP, keep `_internal` next to the exe. Make sure the Microsoft Edge WebView2 Runtime is installed. |
| Apollo says `401` | The key is wrong. Copy it again with no spaces and press **Test key**. |
| Apollo says `403` | The key is not a master key, or the free account was made with Gmail. See [Get your Apollo API key](#get-your-apollo-api-key). |
| Apollo says `429` | Apollo's rate limit. Wait a few minutes and run again. |
| "Apollo credits ran out" | Your plan's credits for this month are used up. Wait for the reset or upgrade in Apollo. |
| "No new startups left" | Neither source has a startup the app has not seen. Widen **Team size** in Settings, or try again in a few days. |
| Fewer emails than asked | Many tiny startups have nobody in Apollo. The run stops after 12 rounds or when the sources run out; widen **Team size** and run again. |
| "Y Combinator is unavailable" | The free yc-oss list could not be read. The run goes on with Wellfound; the next run tries again. |
| Wellfound asks to verify | Click **Show the Wellfound window**, finish the check, then **Continue**. |
| Browser does not open | Firefox comes with the app; Chrome and Edge must be installed by you. Switch **Browser to use** in Settings to try another browser. |
| Drafted email is plain | Add a free Groq key in **Emails > Your profile** to mention what each startup does. |
| No Telegram message | The app must be open. Use **Test** in Settings and check **Message me when a run finishes or needs me** is on. |

Logs are in `%LOCALAPPDATA%\Startup Finder\logs\app.log` on Windows, `~/Library/Application Support/Startup Finder/logs/app.log` on a Mac and `~/.local/share/Startup Finder/logs/app.log` on Linux. Keys are removed from them, but check for company names before you share one.

---

## FAQ

**Is it free?** Yes, the app is free and open source (MIT). Apollo, Wellfound and Groq have free plans; Apollo credits are yours to spend.

**Does it send emails for me?** No. It drafts each email and opens it in Gmail. You read it and press Send.

**Where is my data?** Only on your laptop: `%LOCALAPPDATA%\Startup Finder` on Windows, `~/Library/Application Support/Startup Finder` on a Mac, `~/.local/share/Startup Finder` on Linux. Uninstalling keeps it; delete that folder to remove everything.

**Will it get my Wellfound account blocked?** It reads pages slowly in your own signed-in browser and stops for every security check. Still, automation is at your own risk under each site's terms.

**Do I need to clone the code or install Python?** No. Download the installer (Windows), the `.dmg` (Mac) or the AppImage or `.deb` (Linux) and open it. The code is only for developers.

**Does it work on Mac?** Yes, on macOS 12 or later. See [Mac](#mac).

**Does it work on Linux?** Yes, as an AppImage or `.deb` on 64-bit Ubuntu 24.04 and similar. See [Linux](#linux).

---

<details>
<summary><b>For developers</b>: run from source, build, tests, architecture</summary>

### Run from source

Needs Git and Python 3.14 (`winget install Python.Python.3.14 Git.Git`).

```powershell
git clone https://github.com/AtulSharmx/Internship-Automation.git; Set-Location Internship-Automation; py -3.14 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-lock.txt; .\.venv\Scripts\python.exe -m app
```

On Linux the window needs the GTK libraries first: `sudo apt install gir1.2-gtk-3.0 gir1.2-webkit2-4.1 libgirepository-2.0-dev libgirepository1.0-dev libcairo2-dev pkg-config`, then:

```bash
git clone https://github.com/AtulSharmx/Internship-Automation.git && cd Internship-Automation
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -c requirements-lock.txt
.venv/bin/python -m app
```

From source on Linux, run `.venv/bin/python -m playwright install firefox` once to make the Firefox choice work — it installs Playwright's own Firefox (about 327 MB on disk, unrelated to any Firefox installed on the system). `packaging/build_linux.sh` runs this itself, so the packaged app always carries its Firefox.

### Build the exe and installer

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt -c requirements-lock.txt; powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

This runs the tests, builds `dist\StartupFinder\StartupFinder.exe` with PyInstaller and, when [Inno Setup 6](https://jrsoftware.org/isdl.php) is installed, `dist\StartupFinder-Setup.exe` (per-user install to `%LOCALAPPDATA%\Programs\Startup Finder`). Close the app before building.

On a Mac, `bash packaging/build_mac.sh` makes `dist/Startup Finder.app` and a `.dmg`. On Linux, `bash packaging/build_linux.sh` makes `dist/StartupFinder-x86_64.AppImage` and `dist/startup-finder_<version>_amd64.deb` (it needs `appimagetool` on PATH and `sudo gem install fpm`, plus the apt packages listed at the top of the script). GitHub builds the Mac versions on every pull request ([`.github/workflows/mac.yml`](.github/workflows/mac.yml)) with screenshots of every screen in Safari's engine, and the Linux app the same way ([`.github/workflows/linux.yml`](.github/workflows/linux.yml)).

### Checks and demo mode

```powershell
# lint, format, pyright and all three test suites
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1

# the full UI with made-up data, no Wellfound or Apollo, in a scratch folder
$env:STARTUP_FINDER_HOME = "$env:TEMP\startup-finder-dev"; $env:STARTUP_FINDER_FAKE_ENGINES = "1"; .\.venv\Scripts\python.exe -m app

# refresh the screenshot block in this README
py -3.14 scripts\update_readme_media.py
```

`python -m app --no-window --port 8765` serves the UI without a window. `STARTUP_FINDER_FAKE_TROUBLE` (`resume`, `errors`, `badkey`, `ycdown`) adds test problems to demo mode.

### Architecture

- **Shell:** `pywebview` (Edge WebView2) showing a local FastAPI server on `127.0.0.1`, guarded by a per-launch token and a strict content security policy.
- **UI:** plain HTML, CSS and JavaScript in [`app/ui/`](app/ui/), no build step.
- **Pipeline:** [`app/pipeline.py`](app/pipeline.py) runs rounds of Y Combinator + Wellfound discovery, duplicate and website checks and Apollo lookups until the email target is met.
- **Sources:** [`wellfound/startup_agent/`](wellfound/startup_agent/) (Playwright, checkpointed scans, SQLite store) and [`app/yc_hiring.py`](app/yc_hiring.py) (the yc-oss `companies/hiring.json` file).
- **Emails:** [`Apollo/apollo_tool/`](Apollo/apollo_tool/) (Apollo API over `httpx`, SQLite credit ledger, `openpyxl` writer).
- **Follow-ups:** [`app/tracker.py`](app/tracker.py) (SQLite: who was emailed, when, and the status).
- **Local data:** `settings.json` (secrets DPAPI-encrypted on Windows, in the Keychain on a Mac and in the Linux keyring), `data\startups.db`, `data\apollo.db`, `data\tracker.db`, `data\runs.jsonl`, `profiles\wellfound`, `logs\app.log`.

</details>

---

## Privacy and legal

- **Local only.** Keys and tokens are encrypted with Windows DPAPI or kept in the Mac Keychain or Linux keyring. People and company data never leave your laptop except in the calls to Apollo, Groq (when you add a key) and Telegram (when you set it up).
- **Not affiliated** with Wellfound, Y Combinator, Apollo.io or Groq. Using automation on your accounts is at your own risk and subject to each site's terms. Follow privacy and anti-spam laws when you email anyone.
- **Security issues:** report them privately, see [`SECURITY.md`](SECURITY.md). Contributions: [`CONTRIBUTING.md`](CONTRIBUTING.md). Changes: [`CHANGELOG.md`](CHANGELOG.md).

## Credits

Y Combinator startups come from [yc-oss/api](https://github.com/yc-oss/api), a free, unofficial API for Y Combinator companies that is updated every day. Startup Finder reads its public `companies/hiring.json` file and never opens the Y Combinator website. Thank you to its maintainers.

## License

[MIT](LICENSE), copyright (c) 2026 Atul Sharma. The bundled [Inter](https://rsms.me/inter/) font is under the [SIL Open Font License](app/ui/fonts/Inter-OFL.txt).
