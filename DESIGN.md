# Design

Startup Finder looks like a calm sorting office: envelope paper, a steel sorting rack, and one franking-ink colour. A run is outgoing post that gets checked and franked once, never twice.

Source of truth: `app/ui/app.css` (tokens in `:root`, dark values in the `prefers-color-scheme: dark` block).

## Colour (restrained: neutrals plus one accent)

| Token | Light | Dark | Use |
|---|---|---|---|
| `--paper` | #F6F7F9 | #14171C | Page ground |
| `--sheet` | #FFFFFF | #1B1F26 | Inputs, tables, meter strip |
| `--rack` | #E9ECF0 | #101317 | Left rail, notices |
| `--rule` / `--rule-strong` | #D6DBE2 / #B9C0CA | #2B313B / #3B4350 | Hairlines, control borders |
| `--ink` / `--ink-2` | #1A1E25 / #566070 | #E6E9EE / #98A1AF | Text, secondary text |
| `--frank` | #C2185B | #FF5C8D | The only accent: primary buttons, credits register, done marks, attention |
| `--airmail` | #1D4CA3 | #86A8F2 | Links, focus, the active stage |
| `--ok` | #1F6B45 | #6FCB9C | Success text only |

All text pairs pass WCAG AA (checked: lowest is `--frank` on `--paper`, 5.48:1).

## Type

- Segoe UI Variable (Text for UI, Display for headings). One family; no web fonts, the app runs offline.
- Bahnschrift for numbers only: counts, the credit register, the postmark date, number inputs. It reads like a meter's digits.
- Fixed rem scale: 0.8125 / 0.875 (body) / 1 / 1.25 / 1.625rem. Sentence case everywhere, no all-caps labels except the postmark ring text, which is a stamp.

## Shape and depth

- Radii: 6px controls, 10px panels. No pills.
- One elevation: the selected rail item and toasts carry a soft shadow; panels use a hairline border instead. Never both.
- The meter strip has a perforated top edge (CSS mask), its one decorative device.

## Signature: the meter strip (Home)

Postmark ring (date + run state) on the left, four fixed stage cells (Find startups, Check websites, Find emails, Excel file), credit register on the right. Cells never reflow during a run; only their text and a 3px airmail progress line change. When the run finishes, wavy cancel lines wipe across the postmark in franking ink. Below 1100px the register drops under the strip and the stages go 2x2.

## States

- Attention: a franking-wash banner with a border holds until the user acts. It says which site, what to do there, and offers Show window + Continue.
- Every button disables while its request is in flight. Errors show the server's own message in plain text.
- Empty tables explain how to fill them. Motion is limited to 150-250ms state transitions and the running postmark ring; `prefers-reduced-motion` turns all of it off.

## Layout

Left rail (216px; 64px icon rail under 860px) and one main column, max 1080px, left-aligned. Settings use a two-column label/control grid in fieldset groups with a sticky save bar.
