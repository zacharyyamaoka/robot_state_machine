# Use a machine inside a component

**Goal:** a robot component keeps a state machine's state, gives it context every tick, and publishes `status`.

The component never decides the status itself. It holds one string, `sm_state`, and on every tick it hands the machine
the facts it has (the *context*: the inputs the file declares). The machine answers with the next state; the status is
the box that state sits in. This is the same split as a behaviour tree: the component's job is to provide context.

```mermaid
flowchart LR
  driver[driver reply] --> ctx
  err[core error] --> ctx
  dx[diagnostics level] --> ctx
  ctl[control input] --> ctx
  ctx([context: the machine's inputs]) --> m[machine.step]
  sm[(sm_state)] --> m
  m --> sm
  m --> box[box_of]
  box --> status([status])
```

## 1. The component's shell

Plain Python; nothing here imports a framework. `driver` is whatever talks to the device; `publish(port, value)` is
whatever sends on an output port.

```python
from robot_state_machine import load_machine

MACHINE = load_machine("servo.scxml")      # loaded once; it is immutable and shared by every servo


class Servo:
    def __init__(self, driver, publish):
        self.driver = driver
        self.publish = publish
        self.sm_state = None               # the machine's whole memory. None = not started yet
        self.status = None                 # the box sm_state sits in: what everyone else is told
        self.diagnostics_level = "unknown" # the newest diagnostics record's level

    def context(self, error):
        """Every fact the machine may read this tick: exactly the inputs its file declares."""
        reply = self.driver.status()       # "operational", "offline", ... or None if the driver raised
        return {"driver_answered": reply is not None, "driver_status": reply or "offline",
                "error": error, "diagnostics_level": self.diagnostics_level,
                "fault_code": self.driver.fault_code}

    def advance(self, error):
        """Step the machine. Do this on EVERY tick, whichever pattern below decides to publish."""
        self.sm_state = MACHINE.step(self.sm_state, self.context(error))
        status = MACHINE.box_of(self.sm_state)
        changed = status != self.status
        self.status = status
        return changed                     # did the status (the box) change this tick?
```

Stepping every tick is the same in all three patterns. It costs about a microsecond when the answer was seen before
([memoized](../explanation/why-pure.md#the-memo)), and some rows depend on the previous tick (`In('offline')` makes the
step after an outage a *restart*), so skipping ticks would change what the machine says. The three patterns differ
only in **when `status` is published**.

## 2. When to publish: three patterns

=== "On demand"

    Publish only when somebody asks (`get_status`).

    ```python
    def tick(self, error, asked=False):
        self.advance(error)
        if asked:
            self.publish("status", self.status)
    ```

=== "On a set tick"

    Publish every period (here the same 1 Hz as the diagnostics), changed or not.

    ```python
    def tick(self, error, now, asked=False):
        self.advance(error)
        if now - self.last_sent >= 1.0 or asked:
            self.last_sent = now
            self.publish("status", self.status)
    ```

=== "Lazy, on change (recommended)"

    Publish when the status changed, and when asked.

    ```python
    def tick(self, error, asked=False):
        changed = self.advance(error)
        if changed or asked:
            self.publish("status", self.status)
    ```

    And the ~1 Hz diagnostics record carries the same mode (`record.mode = self.status`), so it doubles as a heartbeat.

![Three publishing patterns over 6 seconds: on demand, on a set tick, and lazy](../assets/drawings/publishing-patterns.png){ .pz-ignore }

*The picture is `plot_04_in_a_component` in the [gallery](../gallery/index.md): the same part run under the three
patterns. Dots are messages on `status`; hollow dots are the heartbeat; the red line is a consumer that joins late.*

## 3. The trade-offs

| | On demand | On a set tick | **Lazy** |
|---|---|---|---|
| **Latency** of a change | until the next ask (seconds, or never) | up to one period (1 s) | none: the tick it happens |
| **Traffic** | none until asked | one message a period, forever | one per change; silent when nothing happens |
| **A consumer that joins late** | knows nothing until it asks | knows within one period | knows once it asks, or at the next heartbeat (see below) |
| **A consumer that must react** (stop the arm when a part drops out) | has to poll | reacts up to a period late | reacts at once |
| **Cost** | consumers poll | redundant when it rarely changes | the tick must compare the box with the last one (one string compare) |

On demand is for status nobody acts on. On a set tick is simple and robust, but pays a message a second per part to say
"still operational" and is still late. Lazy is immediate and silent, and has exactly one weakness.

## 4. Why lazy plus the heartbeat covers late joiners

A pure lazy publisher says a thing once. A consumer that starts listening afterward, a viewer opened mid-run or a node
that restarted, saw nothing, and a stable part may not change status for hours. It is closed two ways:

- **The diagnostics record is the heartbeat.** The component already publishes it about once a second, and it carries
  the same mode, so a late joiner learns the status within a second without any extra message.
- **`get_status` answers at once.** A consumer that cannot wait asks, and the lazy rule publishes on every ask.

So the worst case for a late joiner is the same one second as on a set tick, but the steady-state cost is a message per
*change* instead of a message per second. The heartbeat also tells a consumer the component is alive: a mode that has
stopped arriving means the component is gone, whatever the last `status` said.

## 5. The real wiring

[robot_components](https://github.com/zacharyyamaoka/robot_components) does exactly this, with like_keras ports.
(This package does not depend on like_keras, so the snippets above are plain Python.) Read them in this order:

- [`status.py`](https://github.com/zacharyyamaoka/robot_components/blob/main/src/robot_components/status.py): `machine(name)`
  loads a file from `machines/` once and checks its boxes are exactly the std.MODES; `part_inputs(...)` builds the
  context; `step(machine, sm_state, inputs)` returns `(sm_state, status)`.
- `RobotComponent._status` in [`robot.py`](https://github.com/zacharyyamaoka/robot_components/blob/main/src/robot_components/robot.py):
  the shell above. It keeps `state.sm_state` and `state.status`, steps every tick, and publishes a robot_msgs
  `ComponentStatus` (lifecycle / mode.leaf / activity, robot_components PEP 0009) **only when it changed or
  `get_status` asked**; a new status also forces a diagnostics record so the two agree. While like_keras A88 holds the
  component out of `active`, `runtime_report` steps the machine on its `lifecycle` input instead.
- `machine_inputs()` on a component type: its own context for its own states, beyond the part inputs. See
  [add a type's own states](add-a-types-own-states.md).
- The decision and its alternatives: robot_components `docs/peps/0007-a-state-machine-per-component-type.md`.
