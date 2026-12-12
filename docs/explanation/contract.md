# Contract

What goes in, what comes out, and what it refuses. Anything a caller may rely on is written here; anything not
written here may change. (Every line is checked by `tests/test_machine.py`.)

```mermaid
flowchart LR
  given([an SCXML file or string<br/>a state name<br/>inputs and an event]) --> package[load_machine, then Machine.step]
  package --> returned([the next leaf state<br/>explain: the row taken<br/>box_of: the status box])
  package -.-> refused{{ValueError: executable content, parallel, history, unknown state<br/>KeyError: undeclared input}}
```

## In

- **A machine:** `load_machine(source)`, where `source` is a path to an SCXML file, or the document itself as a string
  that starts with `<`. The file must be W3C SCXML with `datamodel="python"`.
- **Inputs:** every `<data id="x" expr="..."/>` is an input called `x`; `expr` must be a Python literal (a number, a
  string, `True`/`False`/`None`). It is the default used when a caller leaves the input out.
- **A step:** `step(state, inputs=None, *, event="tick")`. `state` is a leaf state name, or `None`/`""` for the
  machine's initial state. `inputs` is a mapping of input name to value. `event` names the row set to consider.
- **Conditions** are a small safe language: input names, constants, `not` / `and` / `or`, comparisons and
  `In('state')`. Anything else is for the component to compute and pass in as an input.

## Out

- **`step`** returns the next state's name: always a **leaf** (never a box), always a string from `machine.states`.
  Pure: the same `(state, event, inputs)` always gives the same answer. It is memoized per `Machine`.
- **`explain(state, inputs, event=)`** returns the `Transition` the step takes, or `None` when no row is enabled.
- **`box_of(state)`** returns the box directly below the one outer state, which is a component's status.
- **`ancestors(state)`** returns the boxes a state sits in, outermost first.
- **`edges(event=)`** returns every `(from, to)` move with the rows that cause it, found by running the engine over
  `domain()`. Self-moves are left out. It raises `RuntimeError` if the engine and `explain` disagree on any combination.
- **`check()`** returns a list of problem lines; empty means fine.
- **`to_dot(style, event=, colors=, focus=)`** returns Graphviz text for `"rules"`, `"moves"` or `"boxes"`;
  **`to_mermaid()`** returns a Mermaid `stateDiagram-v2`.
- **Data on `Machine`:** `name`, `initial`, `states` (leaves, document order), `compound` (boxes), `inputs` (name to
  default), `transitions` (rows in document order, each with `order`), `groups`, `parents`.

## Refuses (and says why)

| Refused | When | How |
|---|---|---|
| Executable content: `assign`, `script`, `send`, `raise`, `log`, `invoke`, `onentry`, `onexit`, `cancel`, `foreach`, `if`, `donedata` (`IMPURE_TAGS`) | at load | `ValueError` naming the tag: a machine only chooses a state |
| `<parallel>`, `<history>` (`UNSUPPORTED_TAGS`) | at load | `ValueError`: the state would be more than one leaf |
| A root that is not `<scxml>` | at load | `ValueError` |
| An input name the file does not declare | `step` | `KeyError`, listing the declared names |
| A state name the machine does not have (a box name starts from `enter(box)`) | `step` | `ValueError`, listing the states |
| Too many input combinations to enumerate | `edges` | `ValueError` past `limit` (default 200 000): draw with `rules` or `boxes` instead |

## Limits

- **Rows with no `event`** are refused at load: SCXML would fire such an eventless row by itself after any event, so
  one step could take several rows.
- **A bounded memo.** The memo keeps the last `MEMO_SIZE` (4096) distinct `(state, event, inputs)` answers, oldest
  dropped first. Inputs that carry a raw, continuously changing number make every step a miss (~500 us); pass
  decisions, not measurements (see [why pure](why-pure.md#the-memo)).

## What is *not* promised

- **The `Machine` fields starting with `_`** and the engine behind them.
