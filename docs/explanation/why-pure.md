# Why `step` is pure

```python
machine.step(state, inputs, event="tick") -> state
```

The state string you pass in is the machine's **whole memory**. Nothing is stored in the `Machine`; the same arguments
always give the same answer.

```mermaid
flowchart LR
  state[(sm_state, kept by the component)] --> step["machine.step(state, inputs, event)"]
  inputs([inputs: the facts this tick]) --> step
  step --> next([next state])
  next --> state
```

## What that buys a component

- **The state is yours to keep, show and save.** A component holds `sm_state` as one string in its state. Restarting
  from a saved string resumes where it was; handing the string to a viewer shows exactly where the machine is.
- **A tick is a function call, testable alone.** A test passes a state and some inputs and checks the answer. No
  clock, no thread, no object to set up.
- **The inputs are the datamodel.** There is no hidden variable that an earlier step wrote and a later one reads. If
  the machine needs a fact, the component passes it in every tick, as it passes context to a behaviour tree.
- **The step cannot do anything but choose.** There are no actions to run (the loader refuses them), so stepping from
  a viewer or from a test can never move an arm.
- **Two machines can't disagree on shared memory**, because there is none.

## The cost of "no memory", and the answer

Some facts are history ("we were offline a moment ago"). They are not stored in the machine; they are the *state*.
`In('offline')` in a row is how a machine reads its own previous state: it says "if the last answer was inside
`offline`". That is how a part spends one clean step in `restarting` before it is operational again.

A fact that is history of *inputs* (the longest outage, a count of errors) has to live in the component, and arrive as
an input.

## The memo

Because the answer depends only on `(state, event, inputs)`, it is cached:

```text
key = (state, event, the inputs in declared order)
```

The first step with a given key runs the engine (~300 us); every repeat is one dict lookup (~1 us). A component
ticks with the same few inputs for hours (`driver_status="operational"`, `error=False`), so almost every tick is a hit.

Two limits to know:

- **An input that holds a number which keeps changing** (a raw voltage, a timestamp) makes every key new: nothing is
  reused and the memo grows with it. Pass the *decision*, not the measurement: `voltage_low` as a bool, a level
  as a word. The machines in robot_components take bools, words and small integers for this reason.
- **An unhashable input** (a list) still steps correctly; it just skips the memo.

`step` raises `KeyError` for an input the file does not declare and `ValueError` for a state it does not have, so a
misspelling is loud.
