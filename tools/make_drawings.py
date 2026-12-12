"""Draw the real robot_components machines into docs/assets/drawings/*.svg, for the how-to and explanation pages.

    python3 tools/make_drawings.py [path/to/robot_components/src/robot_components/machines]

Static pictures of real files: re-run it when a machine changes. Needs `dot` and robot_state_machine on the path
(`uv run --with matplotlib python tools/make_drawings.py`). WHY committed, not generated at docs-build time: the machines live in another
repo that the docs build must not need.
"""

import runpy
import subprocess
import sys
from pathlib import Path

from robot_state_machine import load_machine

MACHINES = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/bam/robot_components/src/robot_components/machines")
OUT = Path(__file__).resolve().parent.parent / "docs" / "assets" / "drawings"
COLOURS = {"initialization": "#fde8b0", "operational": "#bfe5c0", "maintenance": "#c9d6f2",
           "software_update": "#e3d0f0", "offline": "#f4c1c1"}

# WHY pinned: every part machine reads like_keras' lifecycle first (5 values); the moves and boxes drawings show the
# running part (lifecycle 'active'), or the graph grows ~5x and dot runs out of memory. The lifecycle rows are in *-rules.
ACTIVE = {"lifecycle": "active"}

# (machine file, drawing name, to_dot arguments)
DRAWINGS = [
    ("servo.scxml", "servo-rules", {"style": "rules"}),
    ("servo.scxml", "servo-moves", {"style": "moves", "fixed": ACTIVE}),
    ("servo.scxml", "servo-moves-focus-ready", {"style": "moves", "focus": "ready", "fixed": ACTIVE}),
    ("servo.scxml", "servo-boxes", {"style": "boxes", "fixed": ACTIVE}),
    ("robot.scxml", "robot-rules", {"style": "rules"}),
    ("robot.scxml", "robot-boxes", {"style": "boxes"}),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for file, name, arguments in DRAWINGS:
        machine = load_machine(MACHINES / file)
        top = next(state for state, parent in machine.parents.items() if parent is None)
        colors = {**COLOURS, top: "#ffffff"}  # the one outer box stays white; the five status boxes carry colour
        source = machine.to_dot(colors=colors, **arguments).replace('bgcolor="transparent"', 'bgcolor="white"')
        svg = subprocess.run(["dot", "-Tsvg"], input=source, text=True, capture_output=True, check=True).stdout
        (OUT / f"{name}.svg").write_text(svg)
        print(f"{name}.svg  {len(svg) // 1024} KiB")
    publishing_patterns()


def publishing_patterns() -> None:
    """The how-to's picture: gallery example 04, run, its figure saved as a PNG (needs matplotlib)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.show = lambda *args, **kwargs: plt.gcf().savefig(OUT / "publishing-patterns.png", dpi=80)
    runpy.run_path(str(OUT.parents[2] / "examples" / "plot_04_in_a_component.py"))
    print("publishing-patterns.png")


if __name__ == "__main__":
    main()
