"""
03 · Draw it three ways
=======================

One machine, three drawings, each answering a different question. `rules` is the file as written (few arrows, each a
row with its priority number). `moves` is every move the engine can make (every arrow, so it tangles past about 12
states: `focus=` keeps the arrows out of one state). `boxes` is the status-level picture a consumer of `status` sees.

Needs the Graphviz `dot` program; without it this page draws a note instead.
"""

import shutil
import subprocess
from io import BytesIO

import matplotlib.image as mpimg
import matplotlib.pyplot as plt

from robot_state_machine import load_machine

part = load_machine("""
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Part" initial="part">
  <datamodel>
    <data id="driver_status" expr="'offline'"/>
    <data id="error" expr="False"/>
    <data id="control_enabled" expr="True"/>
    <data id="diagnostics_level" expr="'unknown'"/>
  </datamodel>
  <state id="part" initial="initialization">
    <transition event="tick" cond="driver_status == 'offline'" target="unreachable"/>
    <transition event="tick" cond="driver_status == 'initialization'" target="starting"/>
    <transition event="tick" cond="error" target="read_failed"/>
    <transition event="tick" cond="In('offline')" target="restarting"/>
    <transition event="tick" cond="not control_enabled" target="disabled"/>
    <transition event="tick" cond="diagnostics_level == 'unknown'" target="awaiting_diagnostics"/>
    <transition event="tick" target="ready"/>
    <state id="initialization" initial="awaiting_diagnostics">
      <state id="starting"/><state id="restarting"/><state id="awaiting_diagnostics"/>
    </state>
    <state id="operational" initial="ready"><state id="ready"/></state>
    <state id="maintenance" initial="disabled"><state id="disabled"/></state>
    <state id="offline" initial="unreachable"><state id="unreachable"/><state id="read_failed"/></state>
  </state>
</scxml>""")

COLOURS = {"initialization": "#fde8b0", "operational": "#bfe5c0", "maintenance": "#c9d6f2", "offline": "#f4c1c1"}
colors = {**COLOURS, "part": "#ffffff"}  # a box and every state in it share a colour (the box paler)

DRAWINGS = [
    ("rules: the file as written", part.to_dot("rules", colors=colors)),
    ("moves: every arrow the engine can take", part.to_dot("moves", colors=colors)),
    ("moves, focus='ready': only the arrows out of one state", part.to_dot("moves", colors=colors, focus="ready")),
    # WHY top-to-bottom here: four boxes in a row are too wide for a card; the library draws left to right
    ("boxes: the status-level picture", part.to_dot("boxes", colors=COLOURS).replace("rankdir=LR", "rankdir=TB")),
]

if shutil.which("dot") is None:
    print("Graphviz `dot` is not installed; showing the DOT source size instead of the pictures.")
    for title, source in DRAWINGS:
        print(f"{title}: {len(source.splitlines())} lines of DOT")
    figure, axes = plt.subplots(figsize=(6.4, 4))
    axes.axis("off")
    axes.text(0.5, 0.5, "install Graphviz (`dot`)\nto see the three drawings", ha="center", va="center", fontsize=18)
    plt.show()
else:
    for title, source in DRAWINGS:
        png = subprocess.run(["dot", "-Tpng", "-Gdpi=130"], input=source.encode(), capture_output=True, check=True).stdout
        picture = mpimg.imread(BytesIO(png), format="png")
        height, width = picture.shape[:2]
        print(f"{title}: {source.count('->') - 1} arrows, {width}x{height}px")
        figure, axes = plt.subplots(figsize=(12.8, 8))
        axes.imshow(picture)
        axes.axis("off")
        axes.set_title(title, fontsize=22)
        plt.tight_layout()
        plt.show()
