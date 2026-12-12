# Draw a machine

**Goal:** a picture of a machine that answers the question you actually have.

First pick the drawing. All three come from `machine.to_dot(style)`; [the explanation](../explanation/the-three-drawings.md)
has the reasoning.

| You want to | Use |
|---|---|
| review the file, find a row | `"rules"` |
| know whether A can ever lead to B, and by which row | `"moves"` (with `focus=` past about 12 states) |
| show the status level to someone | `"boxes"` |

```mermaid
flowchart LR
  machine[a loaded machine] --> pick{which question?}
  pick -- review the file --> rules["to_dot rules"]
  pick -- can A reach B --> moves["to_dot moves"]
  pick -- show the status level --> boxes["to_dot boxes"]
  rules --> dot[dot -Tsvg]
  moves --> dot
  boxes --> dot
  dot --> svg([an SVG])
```

## Render it

`to_dot` returns Graphviz text. Needs the `dot` program (`apt install graphviz`).

```python
import subprocess

from robot_state_machine import load_machine

servo = load_machine("servo.scxml")
svg = subprocess.run(["dot", "-Tsvg"], input=servo.to_dot("rules"), text=True, capture_output=True, check=True).stdout
open("servo.svg", "w").write(svg)
```

Use `-Tpng -Gdpi=130` for a PNG. The background is transparent; to put it on a page of another colour, replace
`bgcolor="transparent"` with a colour in the text first.

## The file as written

![servo, rules](../assets/drawings/servo-rules.svg)

The note *"any state in part (first match wins)"* stands for every state inside the outer box: each numbered arrow is
a row in the file, and the number is its priority. The `In('offline')` row starts at `offline`, because that is the
only place it can fire.

## Every move

```python
servo.to_dot("moves")
```

![servo, moves](../assets/drawings/servo-moves.svg)

Ten states, 73 arrows: this is the tangle. Keep the picture for a small machine, or aim it at one state:

```python
servo.to_dot("moves", focus="ready")      # only the arrows out of `ready`
```

![servo, moves out of ready](../assets/drawings/servo-moves-focus-ready.svg)

## The status level

```python
servo.to_dot("boxes")
```

![servo, boxes](../assets/drawings/servo-boxes.svg)

## Colour

`colors` maps a state or box to a fill colour. Give each status box one colour and its states share it (the box takes a
paler shade), so the same colour means the same status in every picture:

```python
STATUS_COLOURS = {"initialization": "#fde8b0", "operational": "#bfe5c0", "maintenance": "#c9d6f2",
                  "software_update": "#e3d0f0", "offline": "#f4c1c1"}
servo.to_dot("rules", colors=STATUS_COLOURS)
```

## In a web page

`to_mermaid()` returns a Mermaid `stateDiagram-v2`; a page that renders Mermaid (this site does) can show it
directly. It draws the rows of the file, like `"rules"`, with one arrow per row.

```python
print(servo.to_mermaid())
```

The pictures on this page are made by `tools/make_drawings.py` from robot_components' real machines.
