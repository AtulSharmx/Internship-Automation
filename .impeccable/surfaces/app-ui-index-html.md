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
Owner preference: no option menus; Claude picked the direction (decision page skipped at the owner's instruction).

## Direction contract

THESIS: The run is outgoing post. Startups are addressed, checked and franked once, never twice; the app is a calm sorting office, not a dashboard of tiles and metrics.

OWN-WORLD: Cool envelope-white paper ground (dark: night sorting-room slate), steel-grey sorting-rack sidebar, franking-meter fluorescent red-pink as the only accent (primary action, the meter impression, credits), airmail blue for information and links. Segoe UI Variable for all UI; Bahnschrift (meter-register digits) only for counts and the credit register. Hairline rules, 6-10px radii, perforation edge on the meter strip.

STORY: Press Start; watch four plain stages progress; if a site needs you, one sentence says where and what; the finished run shows its Excel with one click. The credit register makes "never paid twice" visible.

FIRST VIEWPORT: Left rail with app name and four views. Main column: one sentence heading, two inputs (new startups, credits) and the red Start button on one line; below, a wide meter strip: postmark ring with today's date and run state at left, four stage slots across, credit register at right. Live log below in a quiet list.

FORM: candidate 3 of 7 (post office mail room and franking meter); seed key 967a52b4.
Raise (from split-flap board): stage slots are fixed cells whose text updates in place; nothing reflows during a run.
Raise (from gate board): an attention state holds its colour until the user acts.
Raise (from terminal wayfinding): when the app needs the person, the single next action is the largest thing on screen.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
