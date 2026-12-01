# common/lib/blocks — the SpiderPi block catalogue

Ported from `MataTurboPi/common/lib/blocks/` -- same files, same shape
(`manifest.json`, `blocks.json`, `toolbox.json`, `generators.js`,
`lesson_schema.json`), same `blocks_runtime.py` contract (`start()`,
`blk(id)`, `guard(robot)`), adapted to SpiderPi's own
`student_robot_v2` API (`myRobot.body`/`.lights`/`.sound`/`.speech`/
`.distance` instead of TurboPi's `myRobot.move`/`.eyes`/`.voice`/
`.sonar`).

Core block set only (move/turn/stop, wait, lights colour, say, beep,
distance, note) — arm, vision colour-tracking, and action-group
(dance/wave/kick/twist) blocks beyond the two included here are a
follow-up, not in this first catalogue. See
`docs/blockly_multi_robot_strategy.md` in MataTurboPi for the overall
plan this is part of.

## Files

- `manifest.json` — catalogue version, min library version, which files to read
- `blocks.json` — block definitions + their Python generator templates
- `toolbox.json` — default toolbox categories
- `generators.js` — generic template-substitution interpreter (robot-agnostic, unmodified from TurboPi)
- `lesson_schema.json` — what a `*.blocks.json` lesson template must contain

## Adding a block

Same process as TurboPi: add an entry to `blocks.json` with a `type`,
`category`, a declarative `python` template (placeholders like
`{SECONDS}` get substituted from the block's own field/input values),
and a Blockly JSON `json` definition. Add the type to a category in
`toolbox.json` to make it appear in the palette.
