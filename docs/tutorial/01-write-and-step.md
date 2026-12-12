# 1. Write and step a machine

A state machine is a table: *in this state, when this happens and this is true, go to that state*. Here it is a plain
text file in the W3C standard format for state machines, SCXML. You write the table; the package runs it.

```mermaid
flowchart LR
  closed -- "push, not locked" --> open
  open -- close --> closed
```

## Write it

A door. `push` opens it unless it is locked; `close` shuts it.

```xml
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Door" initial="closed">
  <datamodel><data id="locked" expr="False"/></datamodel>
  <state id="closed"><transition event="push" cond="not locked" target="open"/></state>
  <state id="open"><transition event="close" target="closed"/></state>
</scxml>
```

Three things to read off it:

- **`<state>`** is a state; `initial` on the top says where it starts.
- **`<transition>`** is one row: `event` is what happened, `cond` is what must hold, `target` is where it goes.
- **`<data>`** declares an *input*: a named value the `cond`s may read, with its default. The caller supplies inputs
  fresh on every step; the machine never stores them.

## Step it

```python
from robot_state_machine import load_machine

door = load_machine("door.scxml")          # a path, or the text itself (anything that starts with "<")

door.step("closed", {"locked": False}, event="push")   # -> "open"
door.step("closed", {"locked": True},  event="push")   # -> "closed": the cond said no
door.step("open", event="close")                       # -> "closed"
door.step(None, event="push")                          # -> "open": None means "the initial state"
door.step("open", event="kick")                        # -> "open": no row for `kick`, so nothing changes
```

`step(state, inputs, event)` returns the next state and nothing else. It does not remember anything between calls: the
state string you pass in is the machine's whole memory, so *you* keep it:

```python
state = None
for event, inputs in [("push", {"locked": True}), ("push", {}), ("close", {})]:
    state = door.step(state, inputs, event=event)
    print(event, "->", state)       # push -> closed, push -> open, close -> closed
```

An input you leave out takes its default from `<data>`. A name the file does not declare is an error, so a typo
cannot silently do nothing:

```python
door.step("closed", {"lokced": True}, event="push")
# KeyError: Door: no input named ['lokced']; it declares ['locked']
```

## Look at what you wrote

```python
door.states            # ('closed', 'open')
door.initial           # 'closed'
dict(door.inputs)      # {'locked': False}
door.transitions       # the rows, in file order: Transition(source='closed', target='open', event='push', cond='not locked', order=1), ...
door.check()           # [] : no unreachable state, no cond reading an undeclared input
```

`check()` is a lint: it names a state nothing leads to and a `cond` that reads a name `<data>` never declared.

!!! note "What a machine may not do"
    A file with `<assign>`, `<script>`, `<send>`, `<raise>`, `<log>`, `<invoke>`, `<onentry>` or `<onexit>` is refused
    at load, and so are `<parallel>` and `<history>`. A machine only *chooses a state*; whatever should happen on
    entering it is for the code that reads the state. [Why](../explanation/why-pure.md).

**Run it:** [`plot_01_basics`](../gallery/index.md) steps this door through four events and draws the table.

Next: [nest states in boxes](02-nest-states-in-boxes.md).
