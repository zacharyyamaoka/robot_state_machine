# System

The parts and how data flows through them. A component keeps one string and a context; the machine file and the engine
do the rest.

<!-- --8<-- [start:diagram] -->
```mermaid
flowchart LR
  file[/"machine.scxml<br/>(rows + inputs)"/] --> load[load_machine<br/>refuse impure files]
  load --> machine[(Machine)]
  ctx([context: the inputs]) --> step
  state([state string]) --> step
  machine --> step[step<br/>memo, else engine]
  step --> next([next state])
  next --> box[box_of] --> status([status])
  machine -.-> explain[explain / edges / check]
  machine -.-> draw[to_dot / to_mermaid]
  engine[(python-statemachine<br/>stock SCXML engine)] -.-> step
```
<!-- --8<-- [end:diagram] -->

Solid arrows are what a component does every tick; dotted ones are for people and tests (reading, checking, drawing).

## The parts

| Part | Job | Code |
|---|---|---|
| Loader | Read an SCXML file or text, refuse impure or multi-state documents, collect states, boxes, inputs and rows | `load_machine` in `src/robot_state_machine/machine.py` |
| `Machine.step` | The next state from (state, inputs, event): memo first, the engine on a miss | `Machine.step`, `_run` |
| Engine | The stock SCXML interpreter that decides which row is taken | python-statemachine (a dependency, not our code) |
| Reading | `explain` (which row), `ancestors` / `box_of` (the box), `check` (lint) | `Machine.explain`, `.ancestors`, `.box_of`, `.check` |
| Enumeration | Every move the engine can make over a small input domain, checked against `explain` | `Machine.domain`, `Machine.edges` |
| Drawing | The three Graphviz drawings and the Mermaid one | `Machine.to_dot`, `.to_mermaid` |

## Who uses it

[robot_components](https://github.com/zacharyyamaoka/robot_components) ships one machine per component type
(`machines/*.scxml`) and keeps each component's `sm_state`. This package knows nothing about robots, components or
like_keras; it holds no machines of its own beyond the doors and lamps in its tests.
