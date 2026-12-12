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
- **readable**: `states`, `inputs` and `transitions` (in document order, with their conds) are plain data for a viewer;
  `explain` names the row a step takes; `to_dot` draws it three ways (the rules as written, every move, the moves
  between boxes) and `to_mermaid` once.
- **nested**: states may sit inside boxes (compound states). `box_of(state)` is the box below the top, which is how a
  component turns a fine state (`faulted`) into a coarse status (`maintenance`).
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

MEMO_SIZE = 4096
"""How many (state, event, inputs) answers a machine remembers. WHY a cap: an input that is a raw measurement (a float
that changes every tick) makes every step a new key; uncapped, the memo would grow forever. Pass decisions (a bool, an
enum), not measurements, and the memo stays small and every step is a hit."""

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
    parents: Mapping[str, str | None]
    """Each state (leaf or compound) -> the compound state it sits in (None at the top)."""
    _chart: Any = field(repr=False, compare=False)
    _initials: dict = field(default_factory=dict, repr=False, compare=False)
    _memo: dict = field(default_factory=dict, repr=False, compare=False)

    def step(self, state: str | None, inputs: Mapping[str, Any] | None = None, *, event: str = "tick") -> str:
        """The state after `event` arrives in `state` with these `inputs` (None/"" = the machine's initial state; a
        box (compound state) = the state that box starts in, `enter(box)`).

        Inputs left out take their datamodel default; a name the machine does not declare raises (a typo would
        otherwise silently read the default forever)."""
        values = self._values(inputs)
        start = self.enter(state) if state in self.groups else (state or self.initial)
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
            if len(self._memo) >= MEMO_SIZE:
                self._memo.pop(next(iter(self._memo)))  # WHY oldest first: dicts keep insertion order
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

    def ancestors(self, state: str) -> tuple[str, ...]:
        """The compound states `state` sits in, outermost first (empty for a top-level state).

        A component uses it to publish a coarse status from a fine state: robot_components' parts nest their leaves
        inside the five robot_msgs std.MODES, so the status is the ancestor that is a MODE."""
        chain: list[str] = []
        parent = self.parents.get(state)
        while parent is not None:
            chain.append(parent)
            parent = self.parents.get(parent)
        return tuple(reversed(chain))

    def explain(self, state: str | None, inputs: Mapping[str, Any] | None = None, *,
                event: str = "tick") -> Transition | None:
        """The row that `step` takes from `state` with these inputs (None = no row is enabled: the state stays).

        SCXML's selection for one active leaf: look at the leaf's own rows, then its parent's, outwards; within one
        state, rows in document order; the first enabled one wins. Read here with a small safe evaluator of the cond
        language (names, constants, not/and/or, comparisons, In('state')); `edges` checks it against the engine on
        every input it enumerates, so the two cannot drift apart unnoticed."""
        values = self._values(inputs)
        start = state or self.initial
        active = {start, *self.ancestors(start)}
        for owner in (start, *reversed(self.ancestors(start))):
            for row in self.transitions:
                if row.source != owner or row.event != event:
                    continue
                if row.cond is None or _evaluate(row.cond, values, active):
                    return row
        return None

    def domain(self, fixed: Mapping[str, Any] | None = None) -> dict[str, tuple[Any, ...]]:
        """For every input, a few values that between them reach every row: its default, each constant a cond compares
        it with, and for a number one step either side of each constant; for a string, one value no cond names.

        WHY this is enough: conds compare an input with constants, so the answer can only change at those constants.

        `fixed` pins chosen inputs to one value each (a drawing of one lifecycle phase, say); raises KeyError for a
        name the machine does not declare."""
        fixed = dict(fixed or {})
        if set(fixed) - set(self.inputs):
            raise KeyError(f"{self.name}: no input named {sorted(set(fixed) - set(self.inputs))}")
        constants: dict[str, set] = {name: set() for name in self.inputs}
        for row in self.transitions:
            for name, constant in _comparisons(row.cond):
                if name in constants:
                    constants[name].add(constant)
        domain: dict[str, tuple[Any, ...]] = {}
        for name, default in self.inputs.items():
            values: list[Any] = [default]
            if isinstance(default, bool) or default is None and not constants[name]:
                values += [True, False]
            for constant in sorted(constants[name], key=repr):
                if isinstance(constant, (int, float)) and not isinstance(constant, bool):
                    values += [constant - 1, constant, constant + 1]
                elif isinstance(constant, tuple):
                    values += list(constant)
                else:
                    values.append(constant)
            if isinstance(default, str) or any(isinstance(c, str) for c in constants[name]):
                values.append("<other>")
            domain[name] = (fixed[name],) if name in fixed else tuple(dict.fromkeys(values))
        return domain

    def edges(self, *, event: str = "tick", limit: int = 200_000,
              fixed: Mapping[str, Any] | None = None) -> dict[tuple[str, str], tuple[Transition, ...]]:
        """Every (from, to) move the machine can make on `event`, with the rows that make it: every leaf stepped on
        every combination of `domain()` by the engine. Self-moves (staying put) are left out.

        Raises RuntimeError if the engine and `explain` disagree on any combination, and ValueError past `limit`
        combinations (a machine with many free inputs is drawn compact instead)."""
        import itertools

        domain = self.domain(fixed)
        names = list(domain)
        count = len(self.states)
        for values in domain.values():
            count *= len(values)
        if count > limit:
            raise ValueError(f"{self.name}: {count} combinations to enumerate (limit {limit}); draw it compact")
        found: dict[tuple[str, str], dict[int, Transition]] = {}
        for leaf in self.states:
            for combination in itertools.product(*(domain[name] for name in names)):
                inputs = dict(zip(names, combination))
                target = self.step(leaf, inputs, event=event)
                row = self.explain(leaf, inputs, event=event)
                expected = leaf if row is None else self.enter(row.target or leaf)
                if expected != target:
                    raise RuntimeError(f"{self.name}: from {leaf} with {inputs} the engine says {target}, explain says "
                                       f"{expected} (row {row})")
                if target != leaf:
                    found.setdefault((leaf, target), {})[row.order] = row
        return {key: tuple(rows[order] for order in sorted(rows)) for key, rows in found.items()}

    def enter(self, state: str) -> str:
        """The state a transition to `state` lands in: itself, or for a box (compound state) the state it starts in
        (its `initial` attribute, else its first)."""
        while state in self.groups:
            state = self._initial_child.get(state) or self.groups[state][0]
        return state

    @property
    def _initial_child(self) -> dict[str, str]:
        return object.__getattribute__(self, "_initials")

    def _values(self, inputs: Mapping[str, Any] | None) -> dict[str, Any]:
        values = dict(self.inputs)
        if inputs:
            unknown = set(inputs) - set(self.inputs)
            if unknown:
                raise KeyError(f"{self.name}: no input named {sorted(unknown)}; it declares {sorted(self.inputs)}")
            values.update(inputs)
        return values

    def box_of(self, state: str) -> str:
        """The outermost box `state` sits in below the top (the machine's one top-level compound state, if it has a
        single one): in robot_components' part machines, its std.MODES status. A state with no box is its own."""
        chain = self.ancestors(state)
        top = [s for s, p in self.parents.items() if p is None]
        if len(top) == 1 and chain and chain[0] == top[0]:
            chain = chain[1:]
        return chain[0] if chain else state

    def to_dot(self, style: str = "rules", *, event: str = "tick", colors: Mapping[str, str] | None = None,
               focus: str | None = None, fixed: Mapping[str, Any] | None = None) -> str:
        """Graphviz DOT source of the machine, in one of three drawings of the same machine:

        - `"rules"`: the file as written. A compound state is a box around its states. A row written on a compound
          state applies from every state inside it, so it starts at that box's note ("any state in X, first match
          wins"); a row whose cond is `In('y')` starts at y; a row on a leaf starts at the leaf. Few arrows, each one
          a line of the file with its priority number.
        - `"moves"`: what can actually happen. Every state to every state it can reach, found by stepping the engine on
          every input combination (`edges`); each arrow lists the rows that can take it. Every arrow, no shorthand;
          past a dozen states it is a tangle, so pass `focus="<state>"` to draw only the arrows out of one state.
        - `"boxes"`: the moves between the boxes (`box_of`: a part's five std.MODES), each arrow listing the rows
          that can take it. The status-level picture: what a consumer of `status` can see happen.

        `colors` maps a state (leaf or compound) to a fill colour; a compound state's box takes a paler shade.
        `fixed` pins inputs for the "moves" and "boxes" drawings (see `domain`): only moves possible with them held."""
        if style not in ("rules", "moves", "boxes"):
            raise ValueError(f"style must be 'rules', 'moves' or 'boxes', not {style!r}")
        if style == "boxes":
            return self._boxes_dot(event=event, colors=colors or {}, fixed=fixed)
        colors = dict(colors or {})
        owners = {row.source for row in self.transitions if row.event == event and row.source in self.groups}
        out = ['digraph machine {', '  rankdir=LR; bgcolor="transparent"; compound=true;' + (" newrank=true;" if style == "moves" else ""),
               # WHY newrank: with ~100 arrows between nodes in nested boxes, the default ranking makes dot give up ("lost edge")
               '  node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=12 fillcolor="#eef3fb" '
               'color="#5b7db8"];', '  edge [fontname="Helvetica" fontsize=9 color="#555555"];',
               f'  "::start" [shape=point width=0.12]; "::start" -> "{self.initial}";']

        def fill(state: str) -> str:
            for owner in (state, *reversed(self.ancestors(state))):
                if owner in colors:
                    return colors[owner]
            return "#eef3fb"

        def draw(state: str, depth: int) -> None:
            pad = "  " * (depth + 1)
            if state not in self.groups:
                out.append(f'{pad}"{state}" [fillcolor="{fill(state)}"];')
                return
            out.append(f'{pad}subgraph "cluster_{state}" {{ label="{state}"; fontname="Helvetica-Bold"; fontsize=12; '
                       f'style="rounded,filled"; fillcolor="{_soft(fill(state))}"; color="#9a9a9a";')
            if style == "rules" and state in owners:
                out.append(f'{pad}  "any::{state}" [label="any state in {state}\\n(first match wins)" shape=note '
                           'fontsize=10 fillcolor="#fff7e0" color="#c49a2c"];')
            else:
                out.append(f'{pad}  "anchor::{state}" [shape=point style=invis width=0];')
            for child in (c for c, p in self.parents.items() if p == state):
                draw(child, depth + 1)
            out.append(f"{pad}}}")

        for state in (s for s, p in self.parents.items() if p is None):
            draw(state, 0)

        def node(state: str) -> tuple[str, str]:
            """The DOT node an arrow attaches to for `state`, and the cluster to clip it at (compound states)."""
            if state not in self.groups:
                return f'"{state}"', ""
            inner = f'"any::{state}"' if style == "rules" and state in owners else f'"anchor::{state}"'
            return inner, f"cluster_{state}"

        if style == "moves":
            for (source, target), rows in self.edges(event=event, fixed=fixed).items():
                if focus is not None and source != focus:
                    continue
                label = "\\l".join(_dot(_label(row)) for row in rows) + "\\l"
                out.append(f'  "{source}" -> "{target}" [label="{label}"];')
        else:
            for row in self.transitions:
                if row.event != event or row.target is None:
                    continue
                inside = {row.source} | {state for state in self.parents if row.source in self.ancestors(state)}
                only_in = _in_state(row.cond)
                if only_in and only_in in inside:
                    tail, ltail = node(only_in)
                elif row.source in self.groups:
                    tail, ltail = f'"any::{row.source}"', ""
                else:
                    tail, ltail = node(row.source)
                head, lhead = node(row.target)
                if lhead and row.target in inside | set(self.ancestors(row.source)):
                    lhead = ""  # WHY: graphviz cannot clip an arrow at a box that also holds its tail
                extra = (f' ltail="{ltail}"' if ltail else "") + (f' lhead="{lhead}"' if lhead else "")
                out.append(f'  {tail} -> {head} [label="{_dot(_label(row))}"{extra}];')
        out.append("}")
        return "\n".join(out)

    def _boxes_dot(self, *, event: str, colors: Mapping[str, str], fixed: Mapping[str, Any] | None = None) -> str:
        boxes = list(dict.fromkeys(self.box_of(leaf) for leaf in self.states))
        moves: dict[tuple[str, str], dict[int, Transition]] = {}
        for (source, target), rows in self.edges(event=event, fixed=fixed).items():
            a, b = self.box_of(source), self.box_of(target)
            if a != b:
                moves.setdefault((a, b), {}).update({row.order: row for row in rows})
        out = ['digraph boxes {', '  rankdir=LR; bgcolor="transparent";',
               '  node [shape=box style="rounded,filled" fontname="Helvetica-Bold" fontsize=13 color="#5b7db8"];',
               '  edge [fontname="Helvetica" fontsize=9 color="#555555"];',
               f'  "::start" [shape=point width=0.12]; "::start" -> "{self.box_of(self.initial)}";']
        for box in boxes:
            inside = [leaf for leaf in self.states if self.box_of(leaf) == box]
            label = box if inside == [box] else f'<<b>{box}</b><br/><font point-size="9">{", ".join(inside)}</font>>'
            label = label if label.startswith("<") else f'"{label}"'
            out.append(f'  "{box}" [label={label} fillcolor="{colors.get(box, "#eef3fb")}"];')
        for (a, b), rows in moves.items():
            label = "\\l".join(_dot(_label(rows[order])) for order in sorted(rows)) + "\\l"
            out.append(f'  "{a}" -> "{b}" [label="{label}"];')
        out.append("}")
        return "\n".join(out)

    def to_mermaid(self) -> str:
        """A Mermaid `stateDiagram-v2`: boxes nested as written, each row an arrow from the state it is written on,
        labelled `#order cond` (first match wins in that order)."""
        lines = ["stateDiagram-v2", f"    [*] --> {self.initial}"]

        def draw(state: str, depth: int) -> None:
            pad = "    " * depth
            if state in self.groups:
                lines.append(f"{pad}state {state} {{")
                lines.append(f"{pad}    [*] --> {self.enter(state)}")
                for child in (c for c, p in self.parents.items() if p == state):
                    draw(child, depth + 1)
                lines.append(f"{pad}}}")
            else:
                lines.append(f"{pad}{state}")

        for state in (s for s, p in self.parents.items() if p is None):
            draw(state, 1)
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


def _label(row: Transition) -> str:
    return f"#{row.order} " + (row.cond or "otherwise")


def _dot(text: str) -> str:
    return text.replace('"', '\\"')


def _soft(color: str) -> str:
    """A paler version of a #rrggbb fill, for a compound state's box behind its leaves."""
    if not (color.startswith("#") and len(color) == 7):
        return color
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(*(round(c + (255 - c) * 0.55) for c in (r, g, b)))


def _in_state(cond: str | None) -> str | None:
    """The state a cond of the form `In('x')` (alone, or `In('x') and ...`) restricts the row to, else None."""
    if not cond:
        return None
    tree = ast.parse(cond, mode="eval").body
    first = tree.values[0] if isinstance(tree, ast.BoolOp) and isinstance(tree.op, ast.And) else tree
    if isinstance(first, ast.Call) and getattr(first.func, "id", None) == "In" and first.args \
            and isinstance(first.args[0], ast.Constant):
        return first.args[0].value
    return None


def _comparisons(cond: str | None) -> list[tuple[str, Any]]:
    """(input name, constant) for every comparison in a cond (`x == 'a'`, `n > 3`, `x in ('a', 'b')`)."""
    if not cond:
        return []
    found = []
    for node in ast.walk(ast.parse(cond, mode="eval")):
        if isinstance(node, ast.Compare):
            sides = [node.left, *node.comparators]
            names = [side.id for side in sides if isinstance(side, ast.Name)]
            for side in sides:
                try:
                    constant = ast.literal_eval(side)
                except ValueError:
                    continue
                found += [(name, constant) for name in names]
    return found


_OPS = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
        ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}


def _evaluate(cond: str, values: Mapping[str, Any], active: set[str]) -> bool:
    """A cond's truth: the cond language of the machines here (names, constants, tuples, not/and/or, comparisons,
    In('state')), and nothing else - anything outside it raises instead of being guessed at."""

    def value(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression):
            return value(node.body)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Tuple):
            return tuple(value(item) for item in node.elts)
        if isinstance(node, ast.Name):
            if node.id in ("True", "False", "None"):
                return {"True": True, "False": False, "None": None}[node.id]
            return values[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return not value(node.operand)
        if isinstance(node, ast.BoolOp):
            parts = (value(item) for item in node.values)
            return all(parts) if isinstance(node.op, ast.And) else any(parts)
        if isinstance(node, ast.Compare):
            left = value(node.left)
            for op, right_node in zip(node.ops, node.comparators):
                right = value(right_node)
                if type(op) not in _OPS or not _OPS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "In":
            return value(node.args[0]) in active
        raise ValueError(f"cond {cond!r}: {ast.dump(node)} is outside the cond language explain reads")

    try:
        return bool(value(ast.parse(cond, mode="eval")))
    except TypeError:
        return False  # WHY: the engine's evaluator treats a comparison it cannot make ('<other>' > 3) as not enabled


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

    parents: dict[str, str | None] = {}
    initials: dict[str, str] = {}

    def walk(element: ET.Element) -> list[str]:
        under: list[str] = []
        for child in element:
            tag = child.tag.removeprefix(SCXML_NS)
            if tag not in ("state", "final"):
                continue
            state_id = child.get("id")
            parents[state_id] = element.get("id") if element is not root else None
            if child.get("initial"):
                initials[state_id] = child.get("initial")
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
            if not row.get("event"):
                raise ValueError(f"{where}: a <transition> in {state.get('id')!r} has no event. SCXML fires such a row "
                                 f"on its own after any event, so one step could take several rows; give it an "
                                 f"event (\"tick\") - a robot_state_machine step takes exactly one")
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
                   parents=parents, _chart=chart, _initials=initials)


__all__ = ["IMPURE_TAGS", "MEMO_SIZE", "Machine", "Transition", "UNSUPPORTED_TAGS", "load_machine"]
