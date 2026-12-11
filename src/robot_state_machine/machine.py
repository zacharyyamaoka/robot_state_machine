"""A state machine as an SCXML file, stepped as a pure function on the stock python-statemachine engine.

    from robot_state_machine import load_machine

    machine = load_machine("part_status.scxml")
    machine.step("offline", {"driver_answered": True, "driver_status": "operational"})   # -> "initialization"

WHY a stock engine and a standard file (Zach, 2026-12-02, about robot_bt: "100% I don't think we need to hand roll this
at all our selves"): the same holds one level down. W3C SCXML is to state machines what BehaviorTree.CPP's XML is to
trees, and python-statemachine (3.x, MIT, zero dependencies) runs SCXML documents, conformance-tested against the W3C
suite. What this module adds is only the shape the cell needs:

- **pure**: `step(state, inputs) -> state`. The machine's memory is the one state string the caller keeps (in a
  component, its State); the inputs are the datamodel. A document with executable content (assign, script, send,
  raise, log, invoke, onentry/onexit) is refused, so a step can never do anything but choose a state.
- **memoized**: because it is pure, the answer for (state, event, inputs) never changes, so it is computed by the
  engine once and then read from a dict. The engine costs ~300 us per step; a hit costs ~1 us, which is what a 50 Hz
  component tick wants.
- **readable**: `states`, `inputs` and `transitions` (in document order, with their conds) are plain data for a viewer,
  and `to_mermaid()` draws it.
"""

from __future__ import annotations

import ast
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

SCXML_NS = "{http://www.w3.org/2005/07/scxml}"

IMPURE_TAGS = ("assign", "script", "send", "raise", "log", "invoke", "onentry", "onexit", "cancel", "foreach",
               "if", "donedata")
"""Executable content. WHY refused: any of these makes a step do something besides choosing a state (write the
datamodel, emit an event, run code), and then neither the memo nor 'the state string is the whole memory' holds."""

UNSUPPORTED_TAGS = ("parallel", "history")
"""WHY refused for now: with either, the active configuration is no longer one leaf state, so it no longer fits in the
one status string a component publishes. Lift this when a machine needs regions, with a state that is a tuple."""


@dataclass(frozen=True)
class Transition:
    """One `<transition>` row, as written: from `source` (a state id; a compound state applies to all its children),
    on `event`, when `cond` holds, to `target`. `order` is its document position: SCXML takes the first enabled one."""

    source: str
    target: str | None
    event: str | None
    cond: str | None
    order: int


@dataclass(frozen=True)
class Machine:
    """A loaded, checked SCXML machine. Build it with `load_machine`; step it with `step`."""

    name: str
    path: Path | None
    initial: str
    states: tuple[str, ...]
    """Leaf (atomic and final) states in document order: the values `step` returns."""
    compound: tuple[str, ...]
    """Compound (parent) states: never a step's answer; their transitions apply to every state inside them."""
    inputs: Mapping[str, Any]
    """The datamodel: every input a cond may read, with its default (used when the caller leaves it out)."""
    transitions: tuple[Transition, ...]
    groups: Mapping[str, tuple[str, ...]]
    """Each compound state -> the leaf states inside it (a transition written on it is taken from any of them)."""
    _chart: Any = field(repr=False, compare=False)
    _memo: dict = field(default_factory=dict, repr=False, compare=False)

    def step(self, state: str | None, inputs: Mapping[str, Any] | None = None, *, event: str = "tick") -> str:
        """The state after `event` arrives in `state` with these `inputs` (None/"" = the machine's initial state).

        Inputs left out take their datamodel default; a name the machine does not declare raises (a typo would
        otherwise silently read the default forever)."""
        values = dict(self.inputs)
        if inputs:
            unknown = set(inputs) - set(self.inputs)
            if unknown:
                raise KeyError(f"{self.name}: no input named {sorted(unknown)}; it declares {sorted(self.inputs)}")
            values.update(inputs)
        start = state or self.initial
        if start not in self.states:
            raise ValueError(f"{self.name}: {start!r} is not one of its states {list(self.states)}")
        try:
            key = (start, event, tuple(values[name] for name in self.inputs))
            hash(key)
        except TypeError:
            key = None  # an unhashable input: correct, just not memoized
        if key is not None and key in self._memo:
            return self._memo[key]
        answer = self._run(start, values, event)
        if key is not None:
            self._memo[key] = answer
        return answer

    def _run(self, start: str, values: Mapping[str, Any], event: str) -> str:
        if event not in self._events():
            return start  # WHY not an error: an event the machine has no row for changes nothing (SCXML discards it)
        chart = self._chart(start_value=start)
        for name, value in values.items():
            setattr(chart.model, name, value)
        chart.send(event)
        leaves = [s for s in chart.configuration_values if s in self.states]
        if len(leaves) != 1:
            raise RuntimeError(f"{self.name}: expected one active leaf state, got {list(chart.configuration_values)}")
        return leaves[0]

    def _events(self) -> set[str]:
        return {t.event for t in self.transitions if t.event}

    def check(self) -> list[str]:
        """What is wrong with the machine as written, one line each (empty = fine): states no transition reaches,
        conds that read a name the datamodel does not declare."""
        problems = []
        reached = {self.initial} | {t.target for t in self.transitions if t.target}
        for leaf in self.states:
            if leaf not in reached and not any(leaf in self.groups.get(target, ()) for target in reached):
                problems.append(f"state {leaf!r} is never a transition's target or the initial state")
        names = set(self.inputs) | {"In", "True", "False", "None"}
        for t in self.transitions:
            for used in _names(t.cond):
                if used not in names:
                    problems.append(f"transition #{t.order} ({t.source} -> {t.target}) reads {used!r}, "
                                    f"which the datamodel does not declare")
        return problems

    def to_mermaid(self) -> str:
        """A Mermaid `stateDiagram-v2` of the machine. A transition written on a compound state is drawn once, from
        that state's box (it applies to every state inside it); each arrow is labelled `#order cond` so the
        first-match priority stays readable. Rows that stay put (a target equal to the only leaf) are still drawn."""
        lines = ["stateDiagram-v2"]
        for group, inside in self.groups.items():
            lines.append(f"    state {group} {{")
            lines.append(f"        [*] --> {self.initial if self.initial in inside else inside[0]}")
            lines.extend(f"        {leaf}" for leaf in inside)
            lines.append("    }")
        if not self.groups:
            lines.append(f"    [*] --> {self.initial}")
        for t in self.transitions:
            if t.target is None:
                continue
            label = f"#{t.order} " + (t.cond or "otherwise")
            lines.append(f"    {t.source} --> {t.target}: {label.replace(':', ' ')}")
        return "\n".join(lines)

def _names(cond: str | None) -> set[str]:
    if not cond:
        return set()
    try:
        tree = ast.parse(cond, mode="eval")
    except SyntaxError:
        return set()
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def load_machine(source: str | Path) -> Machine:
    """Load an SCXML machine (a file path, or the document itself as a string starting with `<`) and check that it
    is a pure machine this package can step.

    Raises ValueError naming the first construct it refuses (executable content, parallel regions, history)."""
    from statemachine.io import load  # WHY here: importing the engine costs ~100 ms; a viewer that only reads the
    #                                   rows (states, transitions) could avoid it, but every caller today steps.

    inline = isinstance(source, str) and source.lstrip().startswith("<")
    path = None if inline else Path(source)
    root = ET.fromstring(source) if inline else ET.parse(path).getroot()
    where = path or "<inline SCXML>"
    if root.tag != f"{SCXML_NS}scxml":
        raise ValueError(f"{where}: the root element is {root.tag!r}, not an SCXML <scxml>")
    for element in root.iter():
        tag = element.tag.removeprefix(SCXML_NS)
        if tag in IMPURE_TAGS:
            raise ValueError(f"{where}: <{tag}> is executable content; a robot_state_machine machine only chooses a "
                             f"state (put the action in the component that reads the state)")
        if tag in UNSUPPORTED_TAGS:
            raise ValueError(f"{where}: <{tag}> makes the state more than one leaf; not supported yet")

    inputs: dict[str, Any] = {}
    for data in root.iter(f"{SCXML_NS}data"):
        expr = data.get("expr")
        inputs[data.get("id")] = ast.literal_eval(expr) if expr is not None else None

    leaves: list[str] = []
    compound: list[str] = []
    leaves_under: dict[str, tuple[str, ...]] = {}
    transitions: list[Transition] = []

    def walk(element: ET.Element) -> list[str]:
        under: list[str] = []
        for child in element:
            tag = child.tag.removeprefix(SCXML_NS)
            if tag not in ("state", "final"):
                continue
            state_id = child.get("id")
            inner = walk(child)
            if inner:
                compound.append(state_id)
                leaves_under[state_id] = tuple(inner)
                under.extend(inner)
            else:
                leaves.append(state_id)
                under.append(state_id)
        return under

    walk(root)
    order = 0
    for state in root.iter():
        if state.tag.removeprefix(SCXML_NS) not in ("state", "final"):
            continue
        for row in state.findall(f"{SCXML_NS}transition"):
            order += 1
            transitions.append(Transition(source=state.get("id"), target=row.get("target"), event=row.get("event"),
                                          cond=row.get("cond"), order=order))

    initial = root.get("initial") or (leaves[0] if leaves else "")
    while initial in leaves_under:  # an initial compound state starts in its own initial child
        parent = next(s for s in root.iter() if s.get("id") == initial)
        initial = parent.get("initial") or leaves_under[initial][0]

    chart = load(source, format="scxml") if inline else load(str(path))
    return Machine(name=root.get("name") or (path.stem if path else "machine"), path=path, initial=initial, states=tuple(leaves),
                   compound=tuple(compound), inputs=inputs, transitions=tuple(transitions), groups=leaves_under,
                   _chart=chart)


__all__ = ["IMPURE_TAGS", "Machine", "Transition", "UNSUPPORTED_TAGS", "load_machine"]
