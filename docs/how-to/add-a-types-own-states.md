# Add a type's own states

**Goal:** a servo should say *why* it is not ready (a latched board fault), without inventing a new status word.

Every part machine nests its states inside the same five boxes, so the status stays one of five words. A type adds
**states inside a box** and the **row that leads there**; it never adds a box.

```mermaid
flowchart LR
  copy[1 copy the generic part machine] --> data[2 declare the input in data]
  data --> state[3 add the state inside a box]
  state --> row[4 add the row in priority order]
  row --> ctx[5 pass the context from the component]
  ctx --> check[6 run machine.check]
```

## 1. Start from the part machine

Copy the generic `part.scxml`. Its rows are the same in every part machine (robot_components tests that), so keep
them and their order; yours go in between.

## 2. Declare the input

The machine can only read what `<data>` declares. The fault code is a fact the component already holds:

```xml
<data id="fault_code" expr="0"/>      <!-- ServoState.fault: 0 = none, else the board's code -->
```

## 3. Add the state inside the right box

```xml
<state id="maintenance" initial="disabled">
  <state id="disabled"/>
  <state id="serviced"/>
  <state id="faulted"/>               <!-- new: not ready until the fault is cleared -->
</state>
```

`faulted` is a leaf inside `maintenance`, so `box_of("faulted")` is `maintenance`: the status is the existing word
for "not doing its job, on purpose or until cleared". Pick the box by what a consumer should *do*, not by what you
would call the problem.

## 4. Add the row, in priority order

Row order is priority (first enabled row wins), so decide what outranks a fault. A part that does not answer cannot
have a meaningful fault, but a fault should still show before "waiting for diagnostics". It goes after the
`control_enabled` and `maintenance` rows and before the diagnostics row:

```xml
<transition event="tick" cond="driver_status == 'maintenance'" target="serviced"/>
<!-- servo: a latched fault stops the board until something clears it -->
<transition event="tick" cond="fault_code != 0" target="faulted"/>
<transition event="tick" cond="diagnostics_level == 'unknown'" target="awaiting_diagnostics"/>
```

Put a `<!-- WHY: ... -->` comment on the row. The next person reordering the file needs the reason.

## 5. Give the component the context

```python
class Servo(Part):
    machine = "servo.scxml"

    def machine_inputs(self):
        fault = getattr(self.state.reading, "fault", None)      # ServoState.fault: a code per joint, or None
        codes = [abs(int(code)) for code in (fault if fault is not None else ())]
        return {"fault_code": max(codes, default=0)}            # the largest code; 0 = none
```

The part inputs (driver reply, error, diagnostics, control) are supplied the usual way; yours are added to them.

## 6. Check it

```python
from robot_state_machine import load_machine

servo = load_machine("servo.scxml")
assert servo.check() == []                      # no unreachable state, no undeclared input

healthy = {"driver_answered": True, "driver_status": "operational", "diagnostics_level": "ok"}
state = servo.step(None, {**healthy, "fault_code": 7})
assert state == "faulted" and servo.box_of(state) == "maintenance"
assert servo.explain(None, {**healthy, "fault_code": 7}).cond == "fault_code != 0"
assert servo.step("faulted", healthy) == "ready"          # cleared: back to ready
```

`edges()` runs every row against the engine on every input combination, so any `cond` the safe evaluator
cannot read, or a row that can never win, shows up when you draw it:
[draw the machine](draw-a-machine.md) with `style="moves", focus="faulted"`.

![The servo machine: the part rows plus the faulted row](../assets/drawings/servo-rules.svg)
