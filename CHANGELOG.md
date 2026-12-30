# Changelog

All notable changes to Startup Finder. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- A Linux app for 64-bit desktops, as an `.AppImage` and a `.deb`. It drives Firefox for Wellfound, keeps API keys in the desktop keyring (GNOME Keyring or KWallet) and its data in `~/.local/share/Startup Finder`.
- GitHub builds and checks the Linux app on every pull request, with screenshots of every screen in WebKit, the engine of the Linux window, and attaches the AppImage and the `.deb` to each release.
- Firefox is the default browser on Linux, and it **ships inside the AppImage and the `.deb`**: Playwright's own Firefox, not the Firefox installed on the system — installing or removing the system Firefox changes nothing. It grew the Linux download from about 154 MB to about 263 MB. **Settings > Browser to use** can still switch to Chrome or Edge.

### Changed

- On Linux the app now uses **Firefox** as its browser instead of Chrome, and bundles that Firefox inside the download.

## [1.4.0] - 2026-12-29

### Added

- **Y Combinator startups.** Runs also take active, hiring Y Combinator startups with 1 to 50 people from batches of the last two years, read from the free [yc-oss](https://github.com/yc-oss/api) list. If the list is down, the app says so and goes on with Wellfound. Turn it off under **Settings > Also take hiring startups from Y Combinator**.
- **Follow-ups.** **Mark as sent** on the Emails screen saves the date, startup and email. After 5 days with no answer the startup shows under **Follow-up due**, with a ready follow-up that opens in Gmail. Each email has a status: Sent, Replied, Interview or Rejected. Nothing is sent for you.
- **No duplicates.** A startup already looked up or already emailed is skipped before Apollo is called, across runs, sources and your own lists. A founder already found at another startup is not paid for again when Apollo's free search shows it, and an email is never listed twice. A startup where Apollo had nobody cost nothing, so it is checked again after 7 days.

### Changed

- The whole app has a new look, designed separately for the light and the dark theme and following the system setting.
  Pages are shorter: lines that only repeated the obvious are gone.
- The **Startups**, **Emails** and **Runs** tables fit the window; nothing scrolls sideways. A name that is too long ends
  in "…" and shows in full under the mouse.
- Starting a run opens a short summary of its four steps, which closes by itself.
- In a small window the sidebar shows icons only.
- **Settings** shows Save only after something changed, and the version of the app.
- The startups Excel file lists both sources.
- An email draft without a job in **Your profile** asks if the startup is hiring, instead of "looking for a a role".
- The buttons on the Emails screen fit in the window size the app opens with.
- The README has a new demo GIF and links to the 12-minute video guide on YouTube (https://youtu.be/CzZgp8IPOKw), from download to the first email. The old version 1.0 video is gone. All demo pictures use made-up people and companies.

### Removed

- The Hacker News "Who is hiring?" source.

### Fixed

- The website check no longer follows a redirect to a private address, such as your router. Before, a startup's website could make the app send a request inside your own network.
- Closing an email draft while it is still being written no longer lets it replace the next draft you open.
- Saving on the Emails screen no longer clears text in **Your profile** that is not saved yet.
- A startup that was reset and looked up again gets its founder back, even if another startup lists the same founder.
- When an older database has two founders for one startup, the Emails screen shows the one you already wrote to.

## [1.3.0] - 2026-12-21

### Added

- A Mac app for Apple chip and Intel Macs (macOS 12 or later), as a `.dmg`. It drives Chrome or Edge for Wellfound, keeps API keys in the Mac Keychain and its data in `~/Library/Application Support/Startup Finder`.
- GitHub builds and checks both Mac versions on every pull request, with screenshots of every screen in WebKit, the engine of the Mac window.

### Changed

- The copy hint in the email window says Command+C on a Mac.
- The app icon is indigo, the same as the sidebar, in the window, the taskbar, the installer and the README.

## [1.2.0] - 2026-12-21

### Added

- **Emails** screen: every email found, across all runs. **Write email** fills in a short email to that founder, signed with **Your profile**. **Copy** puts it on the clipboard and **Open in Gmail** opens Gmail's new-email window with To, Subject and Message filled in, so you only press Send. The app never sends mail itself.
- With a free Groq key, each email mentions what that startup does (model `openai/gpt-oss-120b`). Without one, or when Groq fails, a plain email is used and the reason is shown.
- **Whose email** on Home: Founder or CEO, Tech lead or CTO, or Hiring or HR. A startup with no one in that role gives its founder instead.
- A second source of startups: companies hiring in Hacker News' monthly "Who is hiring?" posts, read through the free public HN API (no key, no browser). They go through the same website check, and Wellfound only opens for what is still missing. Turn it off in Settings under Search.
- A new look: slate and indigo colours with a dark sidebar that shows whether a run is going, a run card with steps and live numbers, a Source column on Startups, a section list in Settings, and the Inter font (SIL Open Font License, bundled in `app/ui/fonts`).
- A short tour on first start that points out each part of the app, with Back, Next and a close button (Esc also closes it). **Take the tour** in Settings shows it again.
- A **No new startups left** message when Wellfound has no startup of your team size that the app has not checked, with a shortcut to Settings to widen it.

### Changed

- Excel files are named `Startup Finder.xlsx`, then `Startup Finder (1).xlsx`, `(2)` and so on, the way Windows names copies; a run never overwrites an earlier file. The startup list is `Startup Finder startups.xlsx`.

### Fixed

- A run could find nothing and spend no credit: startups rejected for their team size were opened again every run and used up its budget. Every startup the app has opened is now skipped, unless a wider team size makes it a match.
- A round of only wrong-size startups no longer ends the run; it goes on until Wellfound has nothing unseen (up to 12 rounds).
- No internet and no Apollo credits left now have their own plain messages.

## [1.1.0] - 2026-12-21

### Changed

- Apollo works through your API key only. The Apollo browser window, its sign-in step and the "Verify you are human" wait are gone.
- With emails on, the Home number means emails to find. The run keeps finding new startups until it has that many emails, Wellfound has nothing new, or the round limit is reached. It never spends more credits than the number asked for.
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

[Unreleased]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.4.0...HEAD
[1.4.0]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/AtulSharmx/Internship-Automation/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/AtulSharmx/Internship-Automation/releases/tag/v1.0.0
