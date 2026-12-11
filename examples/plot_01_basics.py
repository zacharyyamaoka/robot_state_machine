"""
01 · Step a machine
===================

A door as an SCXML machine: `push` opens it unless it is locked, `close` shuts it. Each step is a pure call
(state, inputs, event) -> state; the picture is the run below, one row per step.
"""

import matplotlib.pyplot as plt

from robot_state_machine import load_machine

door = load_machine("""
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Door" initial="closed">
  <datamodel><data id="locked" expr="False"/></datamodel>
  <state id="closed"><transition event="push" cond="not locked" target="open"/></state>
  <state id="open"><transition event="close" target="closed"/></state>
</scxml>""")

state, rows = None, []
for event, inputs in [("push", {"locked": True}), ("push", {"locked": False}), ("close", {}), ("push", {})]:
    after = door.step(state, inputs, event=event)
    rows.append((state or door.initial, event, str(inputs or "-"), after))
    print(rows[-1])
    state = after

figure, axes = plt.subplots(figsize=(6.4, 4))  # 16:10, the shape of a gallery card
axes.axis("off")
table = axes.table(cellText=rows, colLabels=["state", "event", "inputs", "next state"], loc="center", cellLoc="center")
table.scale(1, 2)
table.set_fontsize(12)
plt.show()
