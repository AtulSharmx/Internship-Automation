---
version: 1
slug: "app-ui-index-html"
primary_target: "app/ui/index.html"
related_targets: ["app/ui/app.css","app/ui/app.js"]
---

# Surface: Startup Finder desktop app (app/ui)

Mode: Operate. One window, four views (Home, Startups, Runs, Settings) plus a first-run checklist.
Audience/job: internship seekers who press Start, glance back during a long run, then open the Excel.
Constraints: plain HTML/CSS/JS, no build step, Edge WebView2, keyboard operable, light and dark from Windows.
Owner preference: no option menus; Claude picks the direction. Owner rejected the earlier pink "post office" look as unprofessional and AI-looking (2026-12-15) and asked for a professional theme colour.

## Direction contract

THESIS: A run is a survey: each startup is a station, recorded once in a field book and never surveyed twice. The app is a working field book, not a dashboard of tiles.

OWN-WORLD: Cloth-cover green rail (#173A2F; dark #12291F) with the open view cut as a page tab; pale field-page ground (#F2F4F1; dark #0F1412) and white ruled sheets; one ink green (#1D6B50; dark #5DBE97) for action, progress and credits; the field book's red rule (#B23A28) only for the station margin and "act here". Segoe UI Variable for UI, Bahnschrift for figures. Hairline rules, 4-8px radii.

STORY: Press Start; read four ruled stage rows whose graduated tapes fill; if a site needs you, the row and a banner turn red with one sentence; the finished run offers its Excel in one click while the credit register shows nothing was paid twice.

FIRST VIEWPORT: Green rail left with brand station mark and four views. Main: heading, a white run bar (two figures, emails checkbox, green Start right). Below, the run sheet: header line (This run, date, state dot), four station rows (number behind a red margin rule, name, detail, graduated tape), credit register panel right. Activity log under it.

FORM: candidate 4 of 7 (surveyor's field book); seed key b645264f. Decision page skipped at the owner's standing instruction.
Raise (from rw-centre-rail-reference-setting): every rule drawn at one device pixel; states are printed marks (tick, red wash), not glows.
Raise (from ikeda-datamatics): figures are always tabular, in one figure face.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
