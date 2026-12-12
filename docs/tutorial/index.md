# Tutorial

Learn it by doing, simple to complex. Four steps, each one a runnable file in the [gallery](../gallery/index.md)
(`examples/plot_NN_*.py`, run on every docs build, so the pictures are what the code printed).

| Step | You learn to | Example |
|---|---|---|
| [1. Write and step a machine](01-write-and-step.md) | write an SCXML file, step it, read its states and inputs | `plot_01_basics` |
| [2. Nest states in boxes](02-nest-states-in-boxes.md) | group states into boxes, turn a fine state into a coarse status with `box_of` | `plot_02_nested_boxes` |
| [3. Explain a step](03-explain-a-step.md) | ask which row of the file a step took, and why | `plot_02_nested_boxes` |
| [4. Draw it](04-draw-it.md) | draw the file, every move, or the status level | `plot_03_three_drawings` |

When you have the four, [how to use a machine inside a component](../how-to/use-a-machine-in-a-component.md) is the
step that makes it a robot part's status, and `plot_04_in_a_component` shows it running.

You need Python 3.12+ and this package (from its repo: `uv add git+https://github.com/zacharyyamaoka/robot_state_machine`). Drawing needs the Graphviz
`dot` program.
