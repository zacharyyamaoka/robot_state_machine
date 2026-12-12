# robot-state-machine

<!-- WHY a card (Zach, 2026-12-11: "really slim it down... most of the stuff should be in the documentation"; picked
proposal "A · Card"): the README is the cover page — hero, what it is, quick start, built on, used by. Everything else
(scope, docs map, decisions) lives in docs/. The hero is the first gallery example's first figure, copied to
docs/assets/hero.png on every docs build (tools/mkdocs_hooks/hero.py). The docs home includes the marked sections
verbatim (pymdownx.snippets), so they are written once. Headings are the package standard: keep them.
tests/test_readme.py runs the quick start. -->

![robot-state-machine: the first gallery example's result](docs/assets/hero.png)

<!-- --8<-- [start:overview] -->
**A state machine as an SCXML file + inputs in -> the next state out, on a stock statechart engine**

📖 **[Docs](https://zacharyyamaoka.github.io/robot_state_machine/)** · [Gallery](https://zacharyyamaoka.github.io/robot_state_machine/gallery/) · [API](https://zacharyyamaoka.github.io/robot_state_machine/reference/) · [Decisions](https://zacharyyamaoka.github.io/robot_state_machine/peps/)
<!-- --8<-- [end:overview] -->

## Quick start

<!-- --8<-- [start:quickstart] -->
```bash
pip install "robot-state-machine @ git+https://github.com/zacharyyamaoka/robot-state-machine"
```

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
<!-- --8<-- [end:quickstart] -->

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
<!-- package-graph:used-by — generated from the other packages' built_on and pyproject dependencies by tools/package_graph.py; never hand-edit -->
| Part | Kind | Used for |
|---|---|---|
| [robot-components](https://zacharyyamaoka.github.io/robot_components/) | ours | stepping the cell's status machine (machines/part_status.scxml) |
<!-- /package-graph:used-by -->
<!-- --8<-- [end:used-by] -->

MIT
