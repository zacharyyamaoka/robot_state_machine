# The three drawings, and when each is clearer

One machine has three honest pictures. They differ in what they choose to show, and each hides something the others
show. All three come from [`to_dot`](../reference/index.md). They are drawn here from robot_components' servo machine (ten
states); the `plot_03_three_drawings` example draws a smaller part machine all three ways.

```mermaid
flowchart LR
  file[(machine.scxml)] --> machine[load_machine]
  machine --> rules["to_dot rules: the rows as written"]
  machine --> moves["to_dot moves: every possible move"]
  machine --> boxes["to_dot boxes: the status level"]
  machine --> mer["to_mermaid: a quick web picture"]
```

## `rules`: the file as written

![rules](../assets/drawings/servo-rules.svg)

- **Shows:** each `<transition>` row, once, with its priority number.
- **The "any state" note:** a row on a box applies from every state inside it. Drawing that as one arrow from every
  state would bury the picture, so the box gets one note, *"any state in X (first match wins)"*, and the arrows start
  there. Read it as: from wherever you are in the box, try these rows in number order.
- **An `In('y')` row** starts at `y`, because that is the only place it can fire.
- **Hides:** which states can really reach which. It is the file, not the behaviour.
- **Clearer for:** reviewing the file and finding a row. Few arrows however many states, because the table is the
  size of the file.

## `moves`: every arrow, computed

![moves](../assets/drawings/servo-moves.svg)

- **Shows:** every (from, to) pair the machine can actually make, with the rows that can cause it. Found by stepping
  the engine on inputs chosen to reach every row, so it is not what the file *looks* like it does but what it does.
- **No shorthand:** a catch-all row (`otherwise`) becomes an arrow from every state. This is the "all the things
  connected" picture.
- **Hides:** nothing, which is the problem. The arrow count grows with the square of the states. It reads at a
  glance up to about 12 states; past that it is a tangle (the servo's ten states already give 73 arrows).
- **`focus="ready"`** draws only the arrows out of one state: the tangle becomes a fan you can read.

![moves, focus ready](../assets/drawings/servo-moves-focus-ready.svg)

- **Clearer for:** "can this ever go from A to B, and by which row?", and for finding a state that is unreachable or a
  row that never wins.

## `boxes`: the status level

![boxes](../assets/drawings/servo-boxes.svg)

- **Shows:** only the boxes (`box_of`), with the moves between them, each arrow listing the rows that can take it. The
  states inside a box are listed under its name.
- **Hides:** why. A move from `operational` to `maintenance` is one arrow whether the cause was a disable or a fault.
- **Clearer for:** explaining the status. This is everything a consumer of `status` can ever see happen, and five
  boxes stay readable however many states are inside them.

## Choosing

| Question | Draw |
|---|---|
| Is the file right? Which row is #5? | `rules` |
| Can it get from A to B? What leads out of A? | `moves`, with `focus=` past about 12 states |
| What can a consumer of `status` see? | `boxes` |
| I want one for a web page | `to_mermaid()` (the rows, like `rules`) |

A machine in the 5 to 12 state range is happy with `moves`; a part with its own states (a servo with ten) wants
`rules` to review and `boxes` to explain. Use the same `colors` map in every picture so one colour always means one
status. [How to draw each one](../how-to/draw-a-machine.md).
