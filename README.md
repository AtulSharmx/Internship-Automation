# Startup Finder

A Windows desktop app that finds new 1 to 10 person startups on Wellfound, checks their
websites, finds a contact email for each through your own Apollo account, and gives you
one Excel file.

![The setup screen of Startup Finder](docs/screenshot.png)

## What it does

- **Finds startups.** It walks Wellfound with your team-size filter and keeps only startups
  it has not seen before. A startup found once is never processed again.
- **Checks websites.** It opens each company profile and confirms the company's real site
  responds.
- **Finds emails.** It looks each company up in Apollo and spends at most one credit per
  company, ever. A ledger remembers every company already looked up. A run spends at most
  as many credits as the new startups you ask for, and only when an email is found;
  companies Apollo knows nobody at cost nothing and do not count.
- **Guesses the team's emails.** It works out the address pattern from the email it found,
  applies it to the rest of the team, and checks the domain accepts mail.
- **Writes one Excel file.** People first (name, company, members, website, title, email),
  then the full data, the team emails and a run summary.
- **Takes your own list.** "Use my own list" on the Home screen reads an .xlsx, .csv or
  .json and runs only the email step.

## How it works

The window is a small Edge (WebView2) window showing a local page, which talks to a FastAPI
server on 127.0.0.1 that needs a per-launch token. Pressing Start runs a pipeline: the
Wellfound engine drives your signed-in browser with Playwright and stores startups in
SQLite, then the Apollo engine reveals one email per new company and records it in a
second SQLite ledger before every paid click. If a site shows a security check or a sign-in
page, the run pauses and waits for you; it never tries to get past it.

## Stack

- Python 3.14
- pywebview (WebView2) for the window
- FastAPI and Uvicorn for the local API
- Playwright driving Microsoft Edge or Google Chrome
- SQLite for the startup store and the Apollo credit ledger
- openpyxl for the Excel files
- Plain HTML, CSS and JavaScript for the interface
- PyInstaller and Inno Setup for the exe and the installer
- pytest, ruff and pyright for checks

## Local setup

Needs Windows 10 or 11, Python 3.14 (see `.python-version`) and Edge or Chrome.

```powershell
py -3.14 -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-build.txt -r requirements-dev.txt -c requirements-lock.txt
.venv\Scripts\python -m app
```

`python -m app` opens the app window. `--no-window` prints a local address to open in a
browser instead. To try the whole flow with fake data and no real sites:

```powershell
$env:STARTUP_FINDER_FAKE_ENGINES = "1"
.venv\Scripts\python -m app
```

Lint, format check, type check and all three test suites in one go (pyright comes from
npm: `npm install -g pyright`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
```

`scripts\dev.ps1 lint`, `format`, `typecheck` and `test` run one step each.

## Settings and environment variables

There are no API keys or `.env` files. Normal use needs only the in-app Settings, saved to
`%LOCALAPPDATA%\Startup Finder\settings.json`.

| Setting | Default | Allowed | What it does |
|---|---|---|---|
| Team size | 1 to 10 | Wellfound's size options | Which startups the search looks for |
| New startups per run | 25 | 1 to 200 | How many new profiles one run opens |
| Pause between pages | 2 s | 0.5 to 60 s | Wait between page loads |
| Retries per page | 2 | 0 to 5 | Retries when a page fails to load |
| Retry startups with no website | on | on/off | Try last run's incomplete startups again |
| Find emails | on | on/off | Run the Apollo step |
| People pages per company | 2 | 1 to 5 | Apollo people pages read per company |
| Browser | Edge | Edge, Chrome | Which browser the engines drive |
| Show Apollo window | off | on/off | Keep the Apollo window visible during a run |
| Telegram bot token | empty | text | Stored encrypted with Windows DPAPI |
| Telegram chat id | empty | text | The only chat the bot answers |
| Excel folder | `Documents\Startup Finder` | any folder | Where the Excel files go |

| Environment variable | Used for |
|---|---|
| `STARTUP_FINDER_FAKE_ENGINES=1` | Development: fake engines, no real sites, no credits |
| `STARTUP_FINDER_FAKE_TROUBLE` | Development, with fake engines: `challenge`, `closed`, `errors` or `resume` makes a run hit that problem once |
| `STARTUP_FINDER_HOME` | Development and tests: keep all app data in another folder |
| `APOLLO_CHROME_PATH` | Use this browser executable instead of searching for Edge or Chrome |

The app sets `APOLLO_BROWSER`, `APOLLO_PEOPLE_PAGES` and `APOLLO_HEADLESS` itself from
Settings; do not set them by hand.

## Deployment notes

This is a desktop app, so there is no server to deploy. To build it:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

The build runs the app tests, builds `dist\StartupFinder\StartupFinder.exe` with
PyInstaller and, if [Inno Setup 6](https://jrsoftware.org/isdl.php) is installed, also
`dist\StartupFinder-Setup.exe`. Close the app before building.

The installer is per user (no admin prompt) and installs into
`%LOCALAPPDATA%\Programs\Startup Finder`. On first run the app asks you to sign in to
Wellfound and to Apollo in their own browser windows; it keeps those sign-ins for later
runs. Telegram is optional: create a bot with @BotFather, paste its token in Settings,
press **Find my chat**, send `/start` to the bot, then save.

## Known limitations

- Windows only: it uses DPAPI, a Windows mutex and the WebView2 window.
- Wellfound and Apollo change their pages. When they do, a step can fail until the app is
  updated; the run stops with the reason and keeps what it found.
- Team sizes other than 1 to 10 depend on Wellfound's filter names; check the first run.
- It is built for one person on one laptop: one browser at a time, with deliberate pauses.
- The code signing step is not set up, so Windows SmartScreen warns on first launch.
- Apollo's security check can fail inside the app's browser ("Security challenge did not
  complete: widget error") with no box to tick. The email step then stops and says so; the
  app does not try to get around it. Saving an Apollo API key in Settings avoids the browser.

### Privacy

Everything stays on your laptop unless you turn on Telegram. Nothing is sent to me or to
any server of this project; there is none.

- `%LOCALAPPDATA%\Startup Finder\data`: `startups.db` (company names, websites, Wellfound
  links), `apollo.db` (people's names, titles and emails, and the credit ledger) and
  `runs.jsonl` (run history).
- `%LOCALAPPDATA%\Startup Finder\profiles`: the browser profiles holding your Wellfound and
  Apollo sign-ins.
- `%LOCALAPPDATA%\Startup Finder\logs`: the app log, plus screenshots and saved pages from
  Apollo, which show names and emails. These are deleted after 30 days.
- `%LOCALAPPDATA%\Startup Finder\settings.json`: your settings. The Telegram token is
  encrypted with Windows DPAPI, so only your Windows account can read it.
- The Excel files, in your Excel folder (`Documents\Startup Finder` by default).
- With Telegram on, run summaries and the finished Excel file (names and emails included)
  are sent to your own Telegram chat through Telegram's servers.

Uninstalling leaves the data folder and the Excel files; delete them yourself if you want
them gone. The emails are personal data about real people: keep them private and handle
them under the data-protection law that applies to you.

### Disclaimer

Startup Finder automates your own Wellfound and Apollo accounts in your own browser. It
does not get past security checks, CAPTCHAs or rate limits; when a site asks you to verify,
the run waits for you. Both sites' terms limit automated access: Apollo's Terms of Service
(section 3(f)) bar bots, crawlers and scraping except for features Apollo provides or
approves in writing, and Wellfound's General Terms (section III) bar automated systems and
"scraping" of its content. Using this app may break those terms and could get your
accounts limited or closed. You are responsible for following each site's terms. This
project is not affiliated with Wellfound or Apollo, and it comes with no warranty (see
`LICENSE`).

## License

MIT. See `LICENSE`.
