# Write a robot-level machine from part statuses

**Goal:** the robot's own `status`, composed from its parts' `status` outputs, plus what only the robot knows.

A robot does not read a driver. It listens to its parts' statuses and counts them. The robot's machine reads those
counts, so it is the same kind of file as a part's: five boxes, states inside, first enabled row wins.

```mermaid
flowchart LR
  parts([each part's status]) --> counts["robot_inputs: count parts per status"]
  facts([control_enabled, homed, homing, busy]) --> counts
  counts --> step["robot machine.step: worst part wins"]
  step --> state[robot sm_state]
  state --> status([robot status = its box])
```

## 1. Turn part statuses into counts

A part's `status` is one of five words. Count how many parts are in each, treating a part that has not published yet
as offline:

```python
MODES = ("initialization", "operational", "maintenance", "software_update", "offline")


def robot_inputs(part_statuses, *, control_enabled=True, homed=False, homing=False, busy=False):
    counts = dict.fromkeys(MODES, 0)
    for status in part_statuses.values():
        counts[status if status in MODES else "offline"] += 1       # no status yet = not reachable yet
    return {"parts_offline": counts["offline"], "parts_updating": counts["software_update"],
            "parts_starting": counts["initialization"], "parts_maintenance": counts["maintenance"],
            "control_enabled": control_enabled, "homed": homed, "homing": homing, "busy": busy}
```

Counts, not names, so one file serves a robot of any size. The last four inputs are what only the robot knows: its
own control input, whether a homing map exists for this power-up, whether homing is running, whether a task is.

## 2. Write the rows: worst part wins

```xml
<state id="robot" initial="initialization">
  <transition event="tick" cond="parts_offline > 0"     target="part_offline"/>
  <transition event="tick" cond="parts_updating > 0"    target="part_updating"/>
  <transition event="tick" cond="parts_starting > 0"    target="parts_starting"/>
  <transition event="tick" cond="not control_enabled"   target="disabled"/>
  <transition event="tick" cond="parts_maintenance > 0" target="part_in_maintenance"/>
  <transition event="tick" cond="homing"                target="homing"/>
  <transition event="tick" cond="not homed"             target="needs_homing"/>
  <transition event="tick" cond="busy"                  target="busy"/>
  <transition event="tick"                              target="idle"/>
  <!-- the five boxes, each holding its states: see the full file -->
</state>
```

The order is the rule: a robot is only as ready as its least ready part, so an unreachable part outranks a part
that is updating, which outranks one that is starting, and so on down to `idle`. Homing is a robot fact, not a
servo's (a joint is homed *relative to* the others), so it lives here.

![The robot machine](../assets/drawings/robot-rules.svg)

## 3. Step it like any other

```python
robot = load_machine("robot.scxml")

parts = {"arm/j1": "operational", "arm/j2": "operational", "belt": "operational"}
state = robot.step(None, robot_inputs(parts, homed=True))                      # 'idle'
state = robot.step(state, robot_inputs({**parts, "arm/j2": "offline"}, homed=True))   # 'part_offline'
robot.box_of(state)                                                            # 'offline'
robot.explain(state, robot_inputs({**parts, "arm/j2": "offline"}, homed=True)).order   # 1
```

Run the robot machine on the same tick as its parts' statuses arrive (or when one changes: it is a pure function of
the latest statuses, so stepping it per change is fine). Publish its status with the same
[lazy pattern](use-a-machine-in-a-component.md#4-why-lazy-plus-the-heartbeat-covers-late-joiners).

The real file is robot_components' `machines/robot.scxml`; `robot_inputs` in its `status.py` is the function above.
