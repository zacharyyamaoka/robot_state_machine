# 2. Nest states in boxes

A real part has many states that mean something to a maintainer (`faulted`, `read_failed`, `awaiting_diagnostics`),
but a consumer on the network wants one of a few readiness words. SCXML lets a state sit inside another state, a *box*.
The fine states stay inside; the boxes are the coarse words.

```mermaid
flowchart TD
  subgraph motor["motor: holds the rows"]
    subgraph offline
      unreachable
    end
    subgraph maintenance
      faulted
    end
    subgraph operational
      ready
    end
  end
```

## A motor with three boxes

```xml
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Motor" initial="motor">
  <datamodel><data id="answers" expr="False"/><data id="fault" expr="0"/></datamodel>
  <state id="motor" initial="unreachable">
    <transition event="tick" cond="not answers" target="unreachable"/>
    <transition event="tick" cond="fault != 0" target="faulted"/>
    <transition event="tick" target="ready"/>
    <state id="offline" initial="unreachable"><state id="unreachable"/></state>
    <state id="maintenance" initial="faulted"><state id="faulted"/></state>
    <state id="operational" initial="ready"><state id="ready"/></state>
  </state>
</scxml>
```

The one outer state, `motor`, holds the *rows*. The three states inside it are boxes, and each box holds the states
that belong to it. Note where the rows sit: on `motor`, the outer box, so they apply **from every state inside it**.
That is how one table covers every state without repeating itself.

`tick` is the event a component fires once per step (the default of `step`), so these rows are read top to bottom on
every tick and the first one that holds wins.

## Leaves, boxes and `box_of`

```python
motor = load_machine("motor.scxml")

motor.states       # ('unreachable', 'faulted', 'ready'): the leaves, the only values `step` returns
motor.compound     # ('offline', 'maintenance', 'operational', 'motor'): the boxes
motor.initial      # 'unreachable'  (the outer box starts in its own initial child)

motor.ancestors("faulted")   # ('motor', 'maintenance'): outermost first
motor.box_of("faulted")      # 'maintenance'
motor.box_of("ready")        # 'operational'
```

`box_of(state)` is the box *directly below the single outer state*. That is the line between the fine state and the
status: the component keeps `faulted`, and publishes `maintenance`.

```python
state = None
for inputs in [{}, {"answers": True}, {"answers": True, "fault": 3}, {"answers": True}]:
    state = motor.step(state, inputs)
    print(f"{state:12} status = {motor.box_of(state)}")
# unreachable  status = offline
# ready        status = operational
# faulted      status = maintenance
# ready        status = operational
```

Two rules to keep in mind:

- `step` only ever returns a **leaf**. A box is never the answer; asking `step` to start *from* a box name raises.
- `box_of` expects one outer state, as above. With several top-level states each one is a box itself, and a state that sits in no box is its own box.

## Why boxes and not more states

The boxes can be fixed by someone else (robot_msgs fixes five readiness words for every part) while each type adds its
own inside states freely. A consumer learns five words once; a maintainer reads the exact reason. See
[add a type's own states](../how-to/add-a-types-own-states.md).

**Run it:** `plot_02_nested_boxes` does this with the five-box part machine and draws the states in their boxes.

Next: [explain a step](03-explain-a-step.md).
