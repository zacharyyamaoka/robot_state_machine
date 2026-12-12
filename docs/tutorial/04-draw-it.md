# 4. Draw it

The same machine can be drawn three ways, and each answers a different question. All three come from `to_dot`
(Graphviz DOT text; render it with `dot -Tsvg` or `-Tpng`). `to_mermaid()` gives a fourth, quick one for a web page.

```python
open("motor.dot", "w").write(motor.to_dot("rules"))
```

```bash
dot -Tsvg motor.dot -o motor.svg
```

```mermaid
flowchart LR
  motor[motor machine] --> rules["rules: one arrow per row"]
  motor --> moves["moves: every possible move"]
  motor --> boxes["boxes: the status level"]
```

## `rules`: the file as written

```python
motor.to_dot("rules")
```

One arrow per `<transition>` row, labelled with its priority number and `cond`. A row written on a box applies from
every state in it, so it starts at a small note, *"any state in motor (first match wins)"*, drawn inside the box. A
row whose `cond` is `In('x')` starts at `x`. Few arrows, and each one is a line you can find in the file.

Use it to **read or review the file**.

## `moves`: every move that can happen

```python
motor.to_dot("moves")
motor.to_dot("moves", focus="ready")      # only the arrows out of one state
```

Every state to every state it can really reach, with the rows that can take that move. The package finds them by
stepping the engine on a few inputs chosen to reach every row (`domain()`), and `edges()` raises if the engine and
`explain` ever disagree. You can see the result as data:

```python
motor.edges()
# {('unreachable', 'ready'): (Transition(... order=3),), ('unreachable', 'faulted'): (...), ...}
```

This is the picture of "everything connected" that you may be used to. Its cost is that it is *every* arrow: it is
fine up to about a dozen states and a tangle past that, and the "any state" shorthand is gone, so a catch-all row
becomes one arrow from every state. When it tangles, pass `focus="<state>"` for the arrows out of one state.

Use it to **answer "can this ever go from A to B, and by which row?"**

## `boxes`: the status level

```python
motor.to_dot("boxes")
```

Only the boxes (`box_of`), with the moves between them, each arrow listing the rows that can take it. The states
inside a box are listed in small text under its name. This is what a consumer of `status` can ever see happen.

Use it to **explain the status to someone who reads statuses**.

## Colour and Mermaid

`colors` maps a state or box to a fill colour; a box takes a paler shade of its colour than its states. And
`to_mermaid()` returns a `stateDiagram-v2` for pages that already render Mermaid (this site does):

```python
motor.to_dot("boxes", colors={"offline": "#f4c1c1", "maintenance": "#c9d6f2", "operational": "#bfe5c0"})
```

## All three, side by side

The gallery example draws one part machine all three ways (and the `focus=` view). The pictures are the real output.

| | `rules` | `moves` | `boxes` |
|---|---|---|---|
| Shows | the rows of the file | every possible move | moves between boxes |
| Arrows | one per row | one per (from, to) pair | one per (box, box) pair |
| Grows with | rows | states squared | boxes squared |
| Best for | reviewing the file | "can it go from A to B?" | explaining the status |

More on when each reads best: [the three drawings](../explanation/the-three-drawings.md). The recipe:
[draw a machine](../how-to/draw-a-machine.md).

**Run it:** `plot_03_three_drawings`.

You now know the whole API. The next page is the one for robot work:
[use a machine inside a component](../how-to/use-a-machine-in-a-component.md).
