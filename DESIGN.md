# Design

How Pocket Scribe looks and behaves. The app follows the shared look of these apps; this page holds what is particular to it.

## Idea

A recording is a sound wave. The wave is the timeline, the progress bar and the picture of a recording in the sidebar, so one shape explains the whole app.

## Colour: 60, 30, 10

| Share | What | Light | Dark |
|---|---|---|---|
| 60 | The canvas: top bar, list, wave and picture lie straight on it | `#F5F7FA` | `#0D1117` |
| 30 | Cards, lines, text and the slate waves | `#FFFFFF`, `#E2E8F0`, `#0F172A`, `#64748B` | `#161B22`, `#30363D`, `#F0F6FC`, `#8B949E` |
| 10 | Red: where you are, the main button, a switch that is on, the playhead | `#D23F35` | `#D23F35` |

A card is for what you act on; what you only look at stays on the canvas. Depth comes from lines, not shadows. Amber is only for work in progress and green only for success, both as small marks. Quiet text on the light canvas is `#5F6F86`, so all text has a contrast of at least 4.5 to 1.

## Type

Red Hat Display for titles, Red Hat Text for everything else, both shipped with the app. Code and commands use the system's monospace font.

## Layout

- The sidebar lists recordings by what they need: Needs you, Working, Ready. It folds to a column of waves.
- The window is always full: panels grow with it. Checked at 375, 768, 1440 and 2560 pixels.
- Progress steps show only while a recording is being worked on. Options come after a recording is picked.
- Ask sits beside the document when there is room (from about 1750 pixels), otherwise it slides over it.

## Motion

Motion shows a change of state and never delays anything.

- **Success is felt**: the tick draws itself and one ring leaves it.
- **What you press grows**: a screenshot grows into the large view and back, Ask grows into its panel. A menu opens from its button.
- **Icons cross over** with scale and blur: play and pause, light and dark.
- **The end gives**: a page moves a little past its end and springs back.
- **Reveal once**: a page is unmasked the first time it is seen. After that the list, the tabs and the keyboard switch at once, because they are used all day.
- **One thing at a time**: while a clean-up asks for a yes, or Ask is open, everything else is dimmed.
- **Answer at once**: a button that needs longer than a blink says it is working, and a long job fills its own button.
- Switches squash, the red pill glides, cards lean with the speed of the scroll, the heart of a favourite fills up. The wave moves with the real sound while recording.
- Deleting for good is always **hold to confirm**.
- Targets are at least 44 pixels high, and a menu shows the few usual choices first.

With "reduce motion" on the PC, or Animations off in Settings, everything appears at once.

## Words

Plain and short. A button says what happens ("Process it", "Carry on"). An error says what is safe and what to do next.

## Files

`static/base.css` is the shared look, kept the same as in the other apps. `static/app.css` is this app's own. `static/app.js` draws the screens, `static/record.js` records.
