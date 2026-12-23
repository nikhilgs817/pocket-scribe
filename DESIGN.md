# Design

How Pocket Scribe looks and behaves. The app follows the shared **Glass over soft** look; this page holds what is particular to it.

## Idea

A recording is a sound wave. The wave is the timeline, the progress bar and the picture of a recording in the sidebar, so one shape explains the whole app.

## Colour: 60, 30, 10

| Share | What | Where |
|---|---|---|
| 60 | Grey surfaces, soft raised panels | `--ground`, `--pane`, `--well`, `--key` in `static/base.css` |
| 30 | Text and slate waves | `--strong`, `--text`, `--muted`, `--c1` |
| 10 | Coral | The one main button of a group, the open item, the playhead |

Orange is only for a switch that is on. Amber is only for work in progress. Green is only for "AI ready" and success. There are no other colours, and no blue or yellow tint in the greys. Text has a contrast of at least 4.5 to 1 in both themes.

## Type

Red Hat Display for titles, Red Hat Text for everything else, both shipped with the app. Code and commands use the system's monospace font.

## Layout

- The sidebar lists recordings by what they need: Needs you, Working, Ready. It folds to a column of waves.
- The window is always full: panels grow with it. Checked at 375, 768, 1440 and 2560 pixels.
- Progress steps show only while a recording is being worked on. Options come after a recording is picked.
- Ask sits beside the document when there is room (from about 1750 pixels), otherwise it slides over it.

## Motion

Motion shows a change of state and never delays anything. The wave rises when a recording opens and moves with the real sound while recording. Switches squash, the tab pill glides, menus grow from their button, and a long job fills its own button. Deleting for good is always **hold to confirm**. With "reduce motion" on the PC, or Animations off in Settings, everything appears at once.

## Words

Plain and short. A button says what happens ("Process it", "Carry on"). An error says what is safe and what to do next.

## Files

`static/base.css` is the shared look, kept the same as in the other apps. `static/app.css` is this app's own. `static/app.js` draws the screens, `static/record.js` records.
