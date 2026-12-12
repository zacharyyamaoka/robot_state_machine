# Scope

What this package does, and what it leaves to others. Moved here from the README (Zach, 2026-12-11: "really slim it
down... most of the stuff should be in the documentation"); the docs home includes the marked section.

<!-- --8<-- [start:scope] -->
**In scope:**

- Load an SCXML file, refuse what is not a pure machine (executable content, parallel regions, history), step it as
  `step(state, inputs, event) -> state` on the stock [python-statemachine](https://github.com/fgmacedo/python-statemachine)
  engine (memoized: ~1 us a repeat step), explain a step (which row), read its boxes (`box_of`), check it (unreachable
  states, undeclared inputs) and draw it three ways (Graphviz `rules`, `moves`, `boxes`) or as Mermaid.

**Out of scope, and where to look instead:**

- The machines themselves: each lives with the component it describes (robot_components' `machines/`), as robot_bt
  holds no trees.
- Doing anything on a transition (actions, side effects): the component reads the new state and acts; a machine only
  chooses a state.
- Sequencing a task over time (try A, fall back to B): that is a behaviour tree, [robot_bt](https://github.com/zacharyyamaoka/robot_bt).
<!-- --8<-- [end:scope] -->
