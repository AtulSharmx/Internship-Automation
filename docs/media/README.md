# Media

This folder holds the demo GIF, the screenshots and the video guide thumbnail shown in the repository
[README](../../README.md). The README media sections are generated from these
files; edit the files here, not the marker blocks in `README.md`.

## Folders and formats

| Folder | Used for | Formats |
|---|---|---|
| `screenshots/` | Screenshots in the README gallery | `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` |

Files are listed alphabetically (case-insensitive) by file name. Keep names
lower-case and web-friendly, using hyphens instead of spaces (for example
`run-details.png` and `startup-finder-demo.mp4`).

Current media:

- `screenshots/home.png`, `startups.png`, `emails.png`, `email-draft.png`,
  `run-details.png`, `settings.png`: 1280×800 screenshots of the app using its built-in demo data
  (`STARTUP_FINDER_FAKE_ENGINES=1`), with made-up people and
  companies on `*.example` domains.
- `demo.gif`: the short demo at the top of the README, recorded from the same demo data.
- `video-thumbnail.png`: the README picture that links to the video guide on YouTube (https://youtu.be/CzZgp8IPOKw).
- `video-guide.png`: a spare 1280×720 thumbnail made from the Home screenshot; the README does not use it.
- `social-preview.png`: 1280×640, uploaded by hand under **Settings > General > Social preview** on GitHub.

## Update the README

From the repository root, with Python 3.14 available:

```powershell
py -3.14 scripts\update_readme_media.py
```

The script uses only the Python standard library and finds the repository root
from its own location, so it can also be run from another working directory.

It rewrites only the content between these marker pairs in `README.md`:

```html
<!-- media:screenshots:start -->
...
<!-- media:screenshots:end -->
```

Do not edit between the markers by hand: the next run overwrites it. Keep each
marker exactly once, start before end; missing, duplicated or
misordered markers make the script exit with an error. The output is
deterministic and idempotent: running the script again reports that the README
is already up to date and rewrites nothing.

The generated sections contain plain Markdown images and links using relative
POSIX paths; no HTML is emitted.

If a folder is missing or empty, the script still succeeds and writes a short
placeholder in that README section.

## Before adding media

- Screenshots should use the app's demo data
  (`STARTUP_FINDER_FAKE_ENGINES=1`) or contain no real names, email addresses,
  tokens, API keys, file paths or anything else personal. The current
  screenshots show made-up companies and `*.example` domains.
- Check that the new media has no secrets or real contact data; the repository
  history keeps old versions of committed files.
- Add files to the folders above and run the sync command. No other README edit
  is needed.
