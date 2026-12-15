# Startup Finder

A Windows desktop app I built for my own internship search. Press Start and it finds new
1 to 10 person startups on Wellfound, checks each one's real website, finds one contact
email per company through your own Apollo login, works out the rest of the team's emails
from the pattern, and hands back one Excel file.

It runs only while its window is open. Nothing starts with Windows, there is no terminal,
and there is no API key to paste: it uses your own signed-in Wellfound and Apollo accounts
in a normal Edge or Chrome window, on your own laptop.

## What it does

1. **Find startups.** Walks Wellfound with your team-size filter (1 to 10 by default) and
   picks up only startups it has not seen before. A startup found once is never processed
   again.
2. **Check websites.** Opens each company profile and verifies the company's actual site.
3. **Find emails.** Looks each company up in Apollo, at most one credit per company, ever.
   A ledger remembers every company already looked up, so a re-run never pays twice, and
   each run has a hard credit cap. Team emails are guessed from the found pattern and
   MX-checked.
4. **Excel file.** People first (name, company, members, website, title, email), plus the
   full data, the team emails and a run summary. Saved in `Documents\Startup Finder`.

Already have a list? **Use my own list** on the Home screen takes an .xlsx, .csv or .json
and runs only the email step.

## What it will not do

This matters more than the feature list, so it is not buried in it.

It bypasses nothing. No stealth mode, no CAPTCHA solving, no working around rate limits.
It reads only pages that are visible to you when signed in, and it waits between pages on
purpose (Settings, "Pause between pages").

If a site shows a security check or asks you to sign in again, the run pauses and the app
tells you which site and what to do. You clear it yourself in that browser window, then
press Continue.

It is your account and your browser doing the browsing, so it is your risk and your
responsibility under each site's terms. I built it to save hours of manual copying, not to
pull data at a scale a person could not.

## Install

1. Download `StartupFinder-Setup.exe` and run it. It installs for your user only (no admin
   prompt) into `%LOCALAPPDATA%\Programs\Startup Finder`.
2. Microsoft Edge or Google Chrome must be installed. Windows 10 and 11 ship Edge.

## First run

The app opens a short checklist:

- **Sign in to Wellfound** and **Sign in to Apollo.** Each opens a browser window; sign in
  there, then press "I have signed in". The sign-ins are kept for later runs.
- **Telegram (optional).** Get a message when a run finishes or needs you, plus `/status`,
  `/run` and `/stop` from your phone. In Settings: create a bot with @BotFather, paste its
  token, press **Find my chat**, send `/start` to your bot, then **Save settings**.

## Settings

Everything that used to be hard-coded can be changed in Settings:

- **Search:** team size range, new startups per run, pause between pages, retries, retry
  startups whose website was missing last time.
- **Emails:** find emails on or off, credits per run, people pages read per company.
- **Browser:** Edge or Chrome, show the Apollo window during a run.
- **Telegram:** bot token (stored encrypted with Windows DPAPI), chat id, notifications.
- **Files:** where the Excel files go.

Settings apply to the next run. To let Apollo look a company up again (for example after
you checked it yourself), use "Let Apollo check a company again" at the bottom of Settings.

## Your data

Everything lives in `%LOCALAPPDATA%\Startup Finder`: the startups database, the credit
ledger, browser sign-ins, settings and logs. Excel files go to `Documents\Startup Finder`.
Uninstalling leaves both, so delete them yourself if you want them gone.

## Known limitations

- Windows only (it uses DPAPI, a Windows mutex and the WebView2 window).
- Wellfound and Apollo change their pages; when they do, a step can fail until the app is
  updated. The run stops with the reason and keeps what it found.
- Team sizes other than 1 to 10 depend on Wellfound's filter names; check the first run.

## Building from source

Needs Python 3.14 (the version in `.python-version`; `requirements-lock.txt` pins what the app is built with).

```powershell
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-build.txt -c requirements-lock.txt
.venv\Scripts\python -m app
```

`python -m app` opens the app window. `--no-window` prints a local address to open in a
browser instead.
Set `STARTUP_FINDER_FAKE_ENGINES=1` to try the whole flow with fake data and no real sites.

To build the installer, install [Inno Setup 6](https://jrsoftware.org/isdl.php), then:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

It runs the tests, builds `dist\StartupFinder\` with PyInstaller and, if Inno Setup is
found, `dist\StartupFinder-Setup.exe`.

## Tests

```powershell
.venv\Scripts\python -m pytest app/tests
.venv\Scripts\python -m pytest Apollo/tests
.venv\Scripts\python -m pytest "WellFound Automation Setup/tests"
```

## Layout

- `app/` is the desktop app: window, local API, run pipeline, settings, Telegram, UI.
- `WellFound Automation Setup/startup_agent/` is the discovery engine (scan jobs, website
  checks, SQLite store, exports). `ARCHITECTURE.md` there has the detail.
- `Apollo/apollo_tool/` is the email engine (Apollo browser, credit ledger, patterns, MX
  checks, Excel writer).
- `packaging/` builds the exe and the installer.

## License

MIT.
