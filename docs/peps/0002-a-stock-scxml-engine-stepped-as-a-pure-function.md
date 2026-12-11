---
type: decision
id: "0002"
title: "A state machine is a W3C SCXML file, run by the stock python-statemachine engine, stepped as a pure memoized function"
package: robot_state_machine
status: accepted
date: 2026-12-10
decided_by: Claude (from Zach's ask, 2026-12-10)
supersedes:
superseded_by:
related: ["[[0003-the-cell-s-status-is-a-pure-state]]", "[[0004-the-cell-s-status-machine-is-an-scxml-file]]", "[[C - Finite State Machine (Mealy vs Moore)]]"]
tags: [decision]
---

# 0002 · A state machine is a W3C SCXML file, run by the stock python-statemachine engine, stepped as a pure memoized function

## Context

Zach, 2026-12-10: "we need each diagoinstics compnent to have like a state machine robot_sm or robot_state_machine. I
guess its like robot_behaviour_tree robot_sm is bt etc. generally I guess it can look at like the diaginstics and other
stuff and manage the state of each component type thing. its something e drop into each component as part of its cell.
Please make 5 prosaposl to build this out and then proceed wiht your favorite one."

What was there: robot_components' `status.transition`, a nine-row first-match table in Python (its PEP 0003), pure,
~1 us. robot_bt's standing rule (Zach, 2026-12-02) for the sibling problem: "100% I don't think we need to hand roll
this at all our selves" - a stock engine (BehaviorTree.CPP) and its standard file.

Criteria, weighted for a cell that runs at 50 Hz in every component:

1. **Stock, not hand-rolled** (high): engine and file format someone else maintains and conformance-tests.
2. **Pure and cheap** (high): `(state, inputs) -> state`, no side effects, ~us per tick, testable without a robot.
3. **Readable as data** (medium): a viewer or a person reads the rows and their WHY without reading code.
4. **Drop-in** (medium): a component carries its machine as one file; a part type swaps or extends it.
5. **Small** (low): few new dependencies on robot_components' runtime path.

## Options

1. **Lift the `if` table into its own package as Python.** A `first_match(rows)` helper over `(cond, target, why)`
   tuples. Pure and fast, but it is the hand-rolled engine robot_bt's rule forbids, and its rows are code, not data.
2. **Rules as our own dataclasses** (`When(field="error", is_=True) -> "offline"`), with our own interpreter and
   drawing. Pure data, but a new format and a new engine nobody else maintains: fails criterion 1 twice.
3. **ROS 2 managed-node lifecycle** (unconfigured / inactive / active / finalized) as the cell's machine. Stock
   semantics, but it is a different machine: it is driven by commands (configure, activate), not by diagnostics, and its
   states are not robot_msgs std.MODES. Useful later as a second machine for bring-up, not as the status.
4. **W3C SCXML files on the stock python-statemachine engine, stepped as a pure memoized function.** *(chosen)*
   SCXML is the W3C standard for statecharts (what BT.CPP's XML is to trees); python-statemachine 3.x (MIT, zero
   dependencies, W3C-suite tested) loads SCXML with a restricted safe evaluator. Our part is ~200 lines: refuse
   executable content so a step can only choose a state, step from the state string the caller keeps, memoize
   (pure -> the answer for (state, event, inputs) never changes), check and draw.
5. **Run the status as a behaviour tree in robot_bt.** One engine for everything, but a tree re-decides from the root
   each tick and has no notion of "the mode we are in"; the one-step `offline -> initialization` memory would become a
   blackboard flag. A tree sequences tasks; a machine holds a mode.

## Decision

Option 4. A machine is an SCXML document whose `<data>` are its inputs and whose `<transition>` rows choose the next
state. `load_machine` refuses `assign`, `script`, `send`, `raise`, `log`, `invoke`, `onentry`/`onexit` (a machine
only chooses a state; the component reads it and acts) and, for now, `parallel` and `history` (the state must stay one
leaf, the one status string a component publishes). `Machine.step(state, inputs, event="tick") -> state` builds the
engine at `start_value=state`, sets the inputs, sends the event, and caches the answer.

Like robot_bt, this package holds no robot's machines: robot_components' `machines/part_status.scxml` is the first.

## Consequences

- Engine cost ~300 us per new (state, inputs) combination; ~1 us per repeat. The cell's inputs are a few booleans and
  enums, so after warm-up every tick is a repeat.
- The safe evaluator has no `not in`: a cond that needs set membership takes a boolean input computed by the caller
  (robot_components' `driver_answered`).
- Mermaid drawing is built in; Groot-style live viewing is not built (robot_bt's studio is the place, when wanted).
- Evidence: `tests/test_machine.py`; robot_components `tests/test_status_machine.py` checks the SCXML status machine
  against the old code table on all 840 input combinations.
