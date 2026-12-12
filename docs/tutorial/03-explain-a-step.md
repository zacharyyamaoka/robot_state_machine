# 3. Explain a step

When a part says `maintenance`, the first question is *which row put it there*. `explain` answers with the row.

```python
motor.explain("ready", {"answers": True, "fault": 3})
# Transition(source='motor', target='faulted', event='tick', cond='fault != 0', order=2)

motor.explain("ready", {"answers": True})
# Transition(source='motor', target='ready', event='tick', cond=None, order=3)   <- the "otherwise" row

motor.explain("ready", {"answers": True}, event="kick")
# None: no row for this event, so the state stays
```

`order` is the row's position in the file, counting every `<transition>` from the top. `explain` takes the same
arguments as `step` and agrees with it: the row it names is the row `step` took.

```mermaid
flowchart LR
  args(["state, inputs, event"]) --> step[machine.step]
  args --> explain[machine.explain]
  step --> next([next state])
  explain --> row([the row step took, or None])
```

## How a row is picked

SCXML's rule, for a machine that is in one leaf:

1. Look at the leaf's **own** rows, then its box's rows, then the next box out.
2. Within one state, go in **document order**.
3. The **first row whose event matches and whose `cond` holds** is taken. The rest are ignored.

So row order is priority. Put the most urgent row first, and the catch-all (no `cond`) last. In the motor, `not answers`
is first because a motor that does not answer cannot be faulted or ready.

A `cond` can ask where the machine is with `In('state')`. It is true while the machine is inside that state or box:

```xml
<transition event="tick" cond="In('offline')" target="restarting"/>
```

reads "if we were offline last tick and nothing above fired, go to `restarting`". That is how a part that was gone
spends one clean step restarting before it is `operational` again (the DroneCAN node-restart habit).

## Read a whole run

```python
state = None
for inputs in [{}, {"answers": True}, {"answers": True, "fault": 3}]:
    row = motor.explain(state, inputs)
    state = motor.step(state, inputs)
    print(f"#{row.order} {row.cond or 'otherwise':14} -> {state}")
# #1 not answers     -> unreachable
# #3 otherwise       -> ready
# #2 fault != 0      -> faulted
```

`explain` is read with a small safe evaluator (names, constants, `not`/`and`/`or`, comparisons, `In`). `edges()`, in the
next step, checks it against the real engine on every input combination, so the two cannot drift.

**Run it:** `plot_02_nested_boxes` prints the row for every step of a part's run and puts them in a table.

Next: [draw it](04-draw-it.md).
