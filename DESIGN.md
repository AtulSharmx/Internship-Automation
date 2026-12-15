# Design

Startup Finder looks like a surveyor's field book: a green cloth cover, pale ruled pages, one ink green and the book's red margin rule. A run is a survey; every startup is a station recorded once and never surveyed twice.

Source of truth: `app/ui/app.css` (tokens in `:root`, dark values in the `prefers-color-scheme: dark` block).

## Colour (restrained: neutrals, one green, one red for "act here")

| Token | Light | Dark | Use |
|---|---|---|---|
| `--paper` | #F2F4F1 | #0F1412 | Page ground, the active nav tab |
| `--sheet` | #FFFFFF | #161E1B | Run bar, run sheet, tables, inputs |
| `--cover` / `--cover-2` | #173A2F / #1F4A3C | #12291F / #1A3A2E | Left rail and its hover |
| `--cover-ink` / `--cover-ink-2` | #EAF1ED / #A3BBB0 | #E2EBE6 / #8FA69B | Rail text |
| `--rule` / `--rule-strong` | #DCE2DD / #B7C2BA | #25312C / #38463F | Hairlines, control borders, tape graduations |
| `--ink` / `--ink-2` | #17201C / #55625B | #E3EAE6 / #98A79F | Text, secondary text |
| `--accent` | #1D6B50 | #5DBE97 | Primary buttons, progress tape, done ticks, credit register, links, focus |
| `--accent-wash` | #E3EFE8 | #16302A | Credit register panel, resume banner |
| `--mark` / `--mark-wash` | #B23A28 / #F8E7E2 | #FF8B73 / #351914 | Errors, attention, and (at 55%) the red margin rule |

All text pairs pass WCAG AA; the lowest is `--mark` on `--paper` at about 5.3:1. Green is the only action colour; red never decorates, it means "you need to act" (plus the thin margin rule it comes from).

## Type

- Segoe UI Variable (Text for UI, Display for headings). No web fonts; the app runs offline.
- Bahnschrift for figures only: counts, dates, times, the credit register and number inputs, always tabular.
- Rem scale 0.8125 / 0.875 (body) / 1 / 1.25 / 1.625rem. Sentence case everywhere; no all-caps labels, no eyebrows.

## Shape and depth

- Radii 4px controls, 8px panels. No pills.
- Panels use a 1px hairline border on `--sheet`; only toasts and the dialog carry a shadow.
- Every rule is 1px. The tape fill is the only thick line (4px).

## Signature: the run sheet (Home)

A white ruled sheet: a header line (This run, date, state dot that pulses while working), four station rows and a credit register panel on the right. Each row holds the station number behind the red margin rule, the stage name, its figures and a graduated tape (ticks every tenth, longer mark at half) that fills in green. A finished station's number becomes a green tick. A row that needs the person turns red-washed. Rows never reflow during a run. Below 1100px the register moves under the rows; below 860px each row stacks name over figures.

## Shell

The rail is the book's cover in `--cover`; the open view is a page-coloured tab cut into the page (rounded only on its left). Brand mark: a survey station (triangle with a centre point), also the app icon (`app/ui/icon.svg`, `app/ui/icon.ico`, green tile with a white mark).

## States

- Attention: a red-wash banner with a 1px red border holds until the user acts; it says which site, what to do, and offers Show window + Continue.
- Every button disables while its request is in flight. Errors show the server's own message.
- First run: a ruled checklist with the same red margin; each site offers "I'm already signed in" and "Open <site>".
- Motion: 150-250ms state transitions, the tape fill (clip-path, 600ms) and the working dot. `prefers-reduced-motion` turns all of it off.

## Layout

Rail 220px (64px icon rail under 860px) and one main column, max 1100px, left-aligned. Settings use a label/control grid in fieldset groups separated by hairlines, with a sticky save bar.
