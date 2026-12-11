# robot-state-machine

<!-- WHY this README is light (Zach, 2026-12-10): it is the repo's map of content — what it is, how to start, where
everything else lives. Its links go to the published docs pages, so they work on GitHub and on the docs home
alike. The depth lives in docs/ (single source of truth); the docs home includes the marked sections
below verbatim (pymdownx.snippets), so they are written once. Headings are the package standard: keep them. -->

<!-- --8<-- [start:overview] -->
**A state machine as an SCXML file + inputs in -> the next state out, on a stock statechart engine**

The state-machine tool, the sibling of robot_bt: it loads, steps, checks and draws W3C SCXML state machines on the stock python-statemachine engine. It holds no robot's machines; each component ships its own (robot_components' part status is the first).

📖 **[Docs](https://zacharyyamaoka.github.io/robot_state_machine/)** · [Gallery](https://zacharyyamaoka.github.io/robot_state_machine/gallery/) · [Contract](https://zacharyyamaoka.github.io/robot_state_machine/explanation/contract/) · [Decisions](https://zacharyyamaoka.github.io/robot_state_machine/peps/)
<!-- --8<-- [end:overview] -->

## Install

<!-- --8<-- [start:install] -->
```bash
pip install "robot-state-machine @ git+https://github.com/zacharyyamaoka/robot-state-machine"
```
<!-- --8<-- [end:install] -->

## Quick start

<!-- --8<-- [start:quickstart] -->
A machine is a W3C SCXML document: its `<data>` are the inputs, its `<transition>` rows (first enabled one wins) choose
the next state. `step` is a pure function: the state string is the machine's whole memory, so the caller keeps it.

```python
from robot_state_machine import load_machine

door = load_machine("""
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Door" initial="closed">
  <datamodel><data id="locked" expr="False"/></datamodel>
  <state id="closed"><transition event="push" cond="not locked" target="open"/></state>
  <state id="open"><transition event="close" target="closed"/></state>
</scxml>""")

state = door.step(None, {"locked": True}, event="push")    # None = the initial state
print(state)                                               # closed
state = door.step(state, {"locked": False}, event="push")
print(state)                                               # open
print(door.check())                                        # [] (every state reachable, every input declared)
print(door.to_mermaid())                                   # a stateDiagram-v2 you can paste into any Mermaid view
```

A component drops its machine into its cell the same way: robot_components' part status is
[`machines/part_status.scxml`](https://github.com/zacharyyamaoka/robot_components/blob/main/src/robot_components/machines/part_status.scxml),
stepped on `tick` once per component step.
<!-- --8<-- [end:quickstart] -->

## Scope

<!-- --8<-- [start:scope] -->
**In scope:**

- Load an SCXML file, refuse what is not a pure machine (executable content, parallel regions, history), step it as
  `step(state, inputs, event) -> state` on the stock [python-statemachine](https://github.com/fgmacedo/python-statemachine)
  engine (memoized: ~1 us a repeat step), check it (unreachable states, undeclared inputs) and draw it (Mermaid).

**Out of scope, and where to look instead:**

- The machines themselves: each lives with the component it describes (robot_components' `machines/`), as robot_bt
  holds no trees.
- Doing anything on a transition (actions, side effects): the component reads the new state and acts; a machine only
  chooses a state.
- Sequencing a task over time (try A, fall back to B): that is a behaviour tree, [robot_bt](https://github.com/zacharyyamaoka/robot_bt).
<!-- --8<-- [end:scope] -->

## Docs

<!-- --8<-- [start:docs-map] -->
| | |
|---|---|
| [Tutorial](https://zacharyyamaoka.github.io/robot_state_machine/tutorial/) | learn it by doing, simple → complex (the gallery, in order) |
| [How-to](https://zacharyyamaoka.github.io/robot_state_machine/how-to/) | recipes for one goal each |
| [Reference](https://zacharyyamaoka.github.io/robot_state_machine/reference/) | the API, generated from the code |
| [Explanation](https://zacharyyamaoka.github.io/robot_state_machine/explanation/) | why: the [contract](https://zacharyyamaoka.github.io/robot_state_machine/explanation/contract/), the [decisions](https://zacharyyamaoka.github.io/robot_state_machine/peps/) |
<!-- --8<-- [end:docs-map] -->

## Decisions

One record per real decision, in [`docs/peps/`](docs/peps/) (newest first; all of them on the
[docs site](https://zacharyyamaoka.github.io/robot_state_machine/peps/)).

<!-- package-graph:decisions — generated from docs/peps frontmatter by tools/package_graph.py -->
- [0002 · A state machine is a W3C SCXML file, run by the stock python-statemachine engine, stepped as a pure memoized function](docs/peps/0002-a-stock-scxml-engine-stepped-as-a-pure-function.md) — accepted, 2026-12-10
- [0001 · robot-state-machine follows the package standard (package_template)](docs/peps/0001-adopt-the-package-standard.md) — accepted, 2026-12-10
<!-- /package-graph:decisions -->

## Built on

<!-- --8<-- [start:built-on] -->
<!-- package-graph:built-on — generated from package.toml by tools/package_graph.py; edit package.toml -->
| Part | Kind | Used for |
|---|---|---|
| [python-statemachine](https://github.com/fgmacedo/python-statemachine) | stock | the SCXML statechart engine every step runs on |
<!-- /package-graph:built-on -->
<!-- --8<-- [end:built-on] -->

## Used by

<!-- --8<-- [start:used-by] -->
<!-- package-graph:used-by — generated from the other packages' built_on by tools/package_graph.py; never hand-edit -->
| Project | Uses it for |
|---|---|
| [robot-components](https://zacharyyamaoka.github.io/robot_components/) | stepping the cell's status machine (machines/part_status.scxml) |
<!-- /package-graph:used-by -->
<!-- --8<-- [end:used-by] -->

## License

MIT
