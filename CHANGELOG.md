# Changelog

All notable changes to Startup Finder. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.0] - 2026-12-21

### Changed

- Apollo works through your API key only. The Apollo browser window, its sign-in step and the "Verify you are human" wait are gone.
- With emails on, the Home number means emails to find. The run keeps finding new startups until it has that many emails, Wellfound has nothing new, or 5 rounds have run. It never spends more credits than the number asked for.
- The Excel file is one sheet, `Emails`, with Startup, Domain, Name, Role and Email, listing only emails Apollo verified in that run.
- README leads with the download; the Apollo key steps (master key, work-email account) are spelled out.
- Refreshed `README.md` with a prominent demo walkthrough link, verified screenshots, A-to-Z PowerShell installation and build instructions, complete user and developer guides, troubleshooting, and accurate Apollo credit reservation documentation.
- Updated `scripts/update_readme_media.py` so synced video blocks render a clickable poster thumbnail and a clear "Watch product walkthrough" link.

### Added

- **Test key** in Settings and **Test and save** in setup: a free one-person search that says at once whether Apollo accepts the key, with Apollo's own error text.
- A run with emails on and no Apollo key is refused before anything starts.

### Removed

- The "Show the Apollo window while a run works" setting and the Apollo sign-in button.
- Guessed teammate emails from the Excel file.

## [1.0.0] - 2026-12-16

The first release: one Windows desktop app in place of the separate Wellfound and Apollo
tools.

### Added

- Desktop window (pywebview) with Home, Startups, Runs and Settings screens.
- Wellfound discovery of new 1 to 10 person startups; a startup found once is never processed again.
- Website check before anything is spent on a company.
- Apollo email step through your own browser, or through Apollo's official API when an API key is saved.
- Credit ledger written before every paid lookup, so no company is charged twice automatically.
- Team email guessing from the verified address's pattern, marked as guesses.
- One Excel file per run, plus "Use my own list" for an uploaded spreadsheet.
- Optional Telegram messages with the finished Excel file.
- Apollo API key and Telegram token stored encrypted with Windows DPAPI.
- A run caps Apollo credit attempts at the number of new startups asked for, skipping
  companies with no revealable candidate at 0 credits and continuing until the cap is reached.
- Clear stops: closing the Wellfound window ends the scan and keeps what it found, and a
  failed Apollo security check stops the run with a message instead of retrying.

[Unreleased]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/AtulSharmx/Internship-Automation/releases/tag/v1.0.0
