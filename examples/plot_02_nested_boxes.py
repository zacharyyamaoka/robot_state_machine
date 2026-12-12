"""
02 · Nest states in boxes
=========================

A part's states say *why* (`faulted`, `read_failed`), but a consumer only wants one of five readiness words. So the
states sit inside five boxes named for those words, and `box_of(state)` turns the fine state into the coarse one.
`explain` names the row of the file that took a step, so you can read why the part is where it is.
"""

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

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

print("boxes:", {leaf: part.box_of(leaf) for leaf in part.states})
print("ancestors of read_failed:", part.ancestors("read_failed"))

# A run: the driver comes up, the diagnostics arrive, the bus drops, the driver answers again.
up = {"driver_status": "operational", "diagnostics_level": "ok"}
run = [("driver offline", {}), ("driver answers", up), ("bus error", {**up, "error": True}),
       ("error clears", up), ("driver offline", {}), ("driver back", up), ("driver back, again", up)]
state, rows = None, []
for what, inputs in run:
    row = part.explain(state, inputs)  # the row of the file this step takes
    state = part.step(state, inputs)
    rows.append((what, f"#{row.order}  {row.cond or 'otherwise'}", state, part.box_of(state)))
    print(rows[-1])

COLOURS = {"initialization": "#fde8b0", "operational": "#bfe5c0", "maintenance": "#c9d6f2",
           "offline": "#f4c1c1"}
figure, (left, right) = plt.subplots(1, 2, figsize=(14, 8.75), gridspec_kw={"width_ratios": [0.8, 1.9]})
left.set_xlim(0, 1)
left.set_ylim(0, len(COLOURS))
left.axis("off")
left.set_title("the states, inside their boxes", fontsize=18)
for index, (box, colour) in enumerate(COLOURS.items()):
    inside = [leaf for leaf in part.states if part.box_of(leaf) == box]
    y = len(COLOURS) - index - 1
    left.add_patch(FancyBboxPatch((0.02, y + 0.06), 0.96, 0.88, boxstyle="round,pad=0.01", fc=colour, ec="#777"))
    left.text(0.05, y + 0.78, box, fontsize=17, weight="bold", va="center")
    left.text(0.05, y + 0.33, "  ".join(inside), fontsize=12, va="center")

right.axis("off")
right.set_title("the run, and the row that took each step", fontsize=18)
table = right.table(cellText=rows, colLabels=["input", "row taken", "state", "status (box)"], loc="center",
                    cellLoc="left", colWidths=[0.22, 0.4, 0.19, 0.19])
table.auto_set_font_size(False)
table.set_fontsize(11)
table.scale(1, 2.6)
for (row, column), cell in table.get_celld().items():
    if row > 0 and column == 3:
        cell.set_facecolor(COLOURS[rows[row - 1][3]])
plt.tight_layout()
plt.show()
