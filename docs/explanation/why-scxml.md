# Why SCXML and a stock engine

A machine here is a **file** in a W3C standard, run by an **existing engine**. Neither the format nor the engine is
ours. This is the same call as [robot_behaviour_tree](https://github.com/zacharyyamaoka/robot_behaviour_tree) made
for trees.

| | Behaviour trees | State machines |
|---|---|---|
| The file | BehaviorTree.CPP's XML | W3C SCXML |
| The engine | BehaviorTree.CPP (stock) | [python-statemachine](https://github.com/fgmacedo/python-statemachine) 3.x (stock, MIT, no dependencies of its own, conformance-tested against the W3C suite) |
| The tools around it | Groot2 draws and edits it | Any SCXML viewer; plus this package's three drawings |
| What our package adds | a thin loader and the cell's leaves | `step` as a pure function, `explain`, `check`, `edges`, the drawings |
| Who gives it context | the component, through the blackboard | the component, through the inputs |

```mermaid
flowchart LR
  file[(W3C SCXML file)] --> engine["python-statemachine, the stock engine"]
  engine --> ours["robot_state_machine: step, explain, check, edges, drawings"]
  ours --> component([a component's sm_state and status])
  file -. refused at load .-> refuse{{executable content, parallel, history}}
```

## What we get for not writing our own

- **Semantics somebody else got right.** First enabled row wins, a state's own rows before its box's, `In('x')`: that
  is the standard, with a test suite. A hand-rolled table runner re-decides each of these, usually by accident.
- **The file is data.** A maintainer reads and edits the SCXML; a viewer reads the same file; a test reads it. The
  machine is not buried in `if` chains in a component.
- **A path out.** Anything that speaks SCXML can open our files, and our drawings are one more reader.

## What we refuse, on purpose

SCXML can do more than choose a state: `<onentry>`, `<assign>`, `<send>`, `<script>` run code on a transition. This
package refuses all of it (and `<parallel>` and `<history>`) at load, and names the tag:

```text
ValueError: part.scxml: <onentry> is executable content; a robot_state_machine machine only chooses a state
(put the action in the component that reads the state)
```

A machine that can only choose a state is a pure function (see [why pure](why-pure.md)), and the action belongs where
the robot's other actions live. `<parallel>` and `<history>` are refused for a narrower reason: with either, the
machine is in *several* states at once, and it would no longer fit in the one status string a component publishes.
Lift that when a machine needs regions; the state would then be a tuple.

## What it costs

The engine is a general statechart engine: about 300 microseconds per step, cold. The [memo](why-pure.md#the-memo)
brings repeats to about a microsecond, which is what a 50 Hz component tick needs.

The conditions are a small expression language (names, constants, `not`/`and`/`or`, comparisons, `In('state')`), not
Python: no `not in`, no function calls. Anything harder is computed by the component and passed in as an input
(robot_components' `driver_answered` is the example).
