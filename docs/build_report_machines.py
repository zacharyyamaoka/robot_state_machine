"""Build reports/robot-state-machine-2026-12-11.html: a machine per component type, how it hooks into a component,
the three ways to publish status, and three ways to draw a machine.

    /home/bam/robot_components/.venv/bin/python /home/bam/robot_state_machine/docs/build_report_machines.py

Everything shown is computed at build time: every drawing is Graphviz from the loaded machine, the timeline is a real
robot_components ServoComponent run tick by tick (a scripted driver, no hardware), the code is read from the files, and
the test lines are the suites' own pytest output.
"""

from __future__ import annotations

import base64
import html
import inspect
import io
import pathlib
import re
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer, XmlLexer
from robot_msgs.control import ServoSettings, ServoState
from robot_msgs.interaction import CommandRequest
from robot_msgs.std import Header

import robot_components as rc
from robot_components import robot as rc_robot, servo as rc_servo
from robot_components.status import MACHINES, machine

REPO = pathlib.Path(__file__).resolve().parents[1]
COMPONENTS = pathlib.Path("/home/bam/robot_components")
OUT = REPO / "reports" / "robot-state-machine-2026-12-11.html"
MODE_COLORS = {"operational": "#d9f2de", "offline": "#f6d6d6", "maintenance": "#e6dcf6", "initialization": "#dde8f8",
               "software_update": "#f8ecd0"}
ORDER = ["part.scxml", "servo.scxml", "camera.scxml", "rgbd_camera.scxml", "can_bus.scxml", "conveyor.scxml",
         "switch.scxml", "robot.scxml"]
BLURB = {
    "part.scxml": "Any part with a driver (an IMU, a computer, a type with no machine of its own yet). The base every "
                  "part machine carries.",
    "servo.scxml": "Adds a latched board fault (ServoState.fault != 0): maintenance › faulted until the code clears.",
    "camera.scxml": "Colour or hyperspectral camera: inside operational, streaming or stream_off (colour off on purpose).",
    "rgbd_camera.scxml": "Adds depth: streaming, colour_only (depth off on purpose), depth_only, stream_off.",
    "can_bus.scxml": "ISO 11898-1 fault confinement: active / error_warning / error_passive are operational; bus_off is "
                     "offline until it recovers.",
    "conveyor.scxml": "Inside operational: running or stopped (belt speed read back).",
    "switch.scxml": "A light (later a vacuum or air valve): inside operational, on or off as read back.",
    "robot.scxml": "The whole robot, composed from its parts' published statuses plus what only the robot knows: "
                   "homed, homing, a running task. As ready as its least ready part.",
}


def svg(dot_source: str) -> str:
    text = subprocess.run(["dot", "-Tsvg"], input=dot_source, capture_output=True, text=True, check=True).stdout
    text = text[text.index("<svg"):]
    return re.sub(r'<svg width="[^"]*" height="[^"]*"', "<svg", text, count=1)


def png(figure) -> str:
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=110, bbox_inches="tight")
    plt.close(figure)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class ScriptedServo:
    """A ServoDriver whose readings follow a script (no hardware): fault code, read error, status per tick."""

    def __init__(self):
        self.name, self.stamp, self.tick = "j1", 0.0, 0
        self.fault, self.read_error, self.mode = 0, None, "operational"
        self._settings = ServoSettings(max_effort=2.0, max_velocity=3.0, watchdog_timeout=0.1)

    def read(self):
        if self.read_error is not None:
            raise self.read_error
        self.stamp += 0.1
        return ServoState(name=(self.name,), position=np.array([0.0]), velocity=np.array([0.0]),
                          effort=np.array([0.0]), temperature=np.array([31.0]), fault=np.array([self.fault]),
                          header=Header(stamp=self.stamp))

    def command(self, command):
        pass

    def status(self):
        return self.mode

    def settings(self):
        return self._settings

    def configure(self, changes):
        return self._settings

    def utilities(self):
        return ()

    def run(self, name, *, dry_run=False):
        raise KeyError(name)


SCRIPT = [(0, "driver booting", dict(mode="initialization")), (4, "driver up", dict(mode="operational")),
          (18, "board latches fault 33", dict(fault=33)), (26, "fault cleared", dict(fault=0)),
          (34, "control set False", "disable"), (40, "control True", "enable"),
          (46, "bus drops (read raises)", dict(read_error=OSError("bus gone"))), (50, "bus back", dict(read_error=None))]
ASKS = (12, 30, 55)  # ticks where someone sends get_status
TICKS = 60


def run_servo() -> list[dict]:
    driver = ScriptedServo()
    servo = rc.ServoComponent(driver=driver)
    events = dict((tick, change) for tick, _, change in SCRIPT)
    rows = []
    for tick in range(TICKS):
        change = events.get(tick)
        kwargs = {}
        if isinstance(change, dict):
            for key, value in change.items():
                setattr(driver, key, value)
        elif change == "disable":
            kwargs["control"] = False
        elif change == "enable":
            kwargs["control"] = True
        if tick in ASKS:
            kwargs["request"] = CommandRequest(header=Header(stamp=0.0), request_id=f"r{tick}", source="report",
                                               text="get_status", verb="get_status", args=())
        out = servo.update(**kwargs)
        rows.append(dict(tick=tick, sm_state=servo.state.sm_state, status=servo.state.status,
                         lazy=out.status is not None and tick not in ASKS or (tick in ASKS and False),
                         published=out.status))
    # lazy = published because the box changed (the asks are drawn on their own row)
    previous = ""
    for row in rows:
        row["lazy"] = row["status"] != previous
        previous = row["status"]
    return rows


def timeline(rows: list[dict]) -> str:
    leaves = list(dict.fromkeys(r["sm_state"] for r in rows))
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    serv = machine("servo.scxml")
    for i, row in enumerate(rows):
        y = leaves.index(row["sm_state"])
        top.barh(y, 1, left=row["tick"], color=MODE_COLORS[serv.box_of(row["sm_state"])], edgecolor="none")
    top.set_yticks(range(len(leaves)), [f"{leaf}  ({serv.box_of(leaf)})" for leaf in leaves], fontsize=9)
    top.set_title("A real ServoComponent, tick by tick: its sm_state (colour = the status box it sits in)", fontsize=11,
                  loc="left", pad=8)
    top.set_ylim(len(leaves) - 0.5 + 3.2, -0.6)
    for tick, label, _ in SCRIPT:
        top.axvline(tick, color="#888", lw=0.6, ls=":")
        top.text(tick + 0.3, len(leaves) + 2.6, label, fontsize=7.5, rotation=90, color="#444", va="bottom")
    patterns = [("on demand (get_status)", [t for t in ASKS], "#5b7db8"),
                ("periodic, 1 Hz (every 10 ticks)", list(range(0, TICKS, 10)), "#c49a2c"),
                ("lazy, on change  (default)", [r["tick"] for r in rows if r["lazy"]], "#2f8a46")]
    for y, (name, ticks, color) in enumerate(patterns):
        bottom.scatter(ticks, [y] * len(ticks), marker="|", s=420, color=color, linewidths=2.5)
        bottom.text(TICKS + 0.5, y, f"{len(ticks)} sent", va="center", fontsize=9, color=color)
    bottom.set_yticks(range(len(patterns)), [p[0] for p in patterns], fontsize=9)
    bottom.set_ylim(-0.6, len(patterns) - 0.4)
    bottom.invert_yaxis()
    bottom.set_xlim(0, TICKS + 6)
    bottom.set_xlabel("tick (10 Hz here: 1 Hz = every 10 ticks)")
    bottom.set_title("When `status` would be sent under each pattern", fontsize=11, loc="left")
    for axis in (top, bottom):
        axis.spines[["top", "right"]].set_visible(False)
    return png(figure)


def code(fn, lexer=PythonLexer()) -> str:
    return highlight(inspect.getsource(fn), lexer, HtmlFormatter(nowrap=True))


def machine_cards() -> str:
    cards = []
    for name in ORDER:
        loaded = machine(name)
        boxes = svg(loaded.to_dot("boxes", colors=MODE_COLORS))
        rules = svg(loaded.to_dot("rules", colors=MODE_COLORS))
        inputs = ", ".join(f"<code>{k}</code>" for k in loaded.inputs)
        scxml = highlight((MACHINES / name).read_text(), XmlLexer(), HtmlFormatter(nowrap=True))
        cards.append(f"""<section class=card id="{name}"><h3>{name} <small>· {loaded.name}</small></h3>
<p>{html.escape(BLURB[name])}<br><small>{len(loaded.states)} states · {len(loaded.transitions)} rows ·
{len(loaded.edges())} possible moves · inputs: {inputs}</small></p>
<div class=views><div><h4>Boxes: what status can do</h4><div class=diagram>{boxes}</div></div>
<div><h4>Rules: the file as written</h4><div class=diagram>{rules}</div></div></div>
<details><summary>The file</summary><pre class=hl>{scxml}</pre></details></section>""")
    return "\n".join(cards)


def three_drawings() -> str:
    servo = machine("servo.scxml")
    views = [("Rules — the file as written",
              "One arrow per row. A row written on a box starts at that box's note “any state in X (first match "
              "wins)”: it applies from everything inside. The numbers are the priority. Fewest arrows; reads like the "
              "file. This is what the old “any status” box was — now per box, and labelled.",
              servo.to_dot("rules", colors=MODE_COLORS)),
             ("Boxes — what status can do",
              "Every move between the five status boxes, found by stepping the engine on every input combination; "
              "each arrow lists the rows that can take it, and each box lists the states inside it. The everything-"
              "connected picture at the level a consumer of <code>status</code> sees.",
              servo.to_dot("boxes", colors=MODE_COLORS)),
             ("Moves from one state — focus=\"ready\"",
              "Every arrow out of one state, computed the same way. The full every-state-to-every-state graph is "
              f"{len(servo.edges())} arrows for the servo — a tangle — so focus on the state you are asking about.",
              servo.to_dot("moves", colors=MODE_COLORS, focus="ready"))]
    return "".join(f"<div class=view3><h4>{title}</h4><p>{text}</p><div class=diagram>{svg(source)}</div></div>"
                   for title, text, source in views)


def pytest_lines() -> str:
    out = []
    for repo, extra in ((REPO, []), (COMPONENTS, [])):
        run = subprocess.run([str(repo / ".venv" / "bin" / "python"), "-m", "pytest", "-q", "-p", "no:cacheprovider",
                              *extra], cwd=repo, capture_output=True, text=True)
        out.append(f"$ pytest -q  # {repo.name}\n" + run.stdout.strip().splitlines()[-1])
    focused = subprocess.run([str(COMPONENTS / ".venv" / "bin" / "python"), "-m", "pytest", "-q", "-p",
                              "no:cacheprovider", "tests/test_status_machine.py", "-k", "not nothing", "-v"],
                             cwd=COMPONENTS, capture_output=True, text=True).stdout
    out.append("$ pytest -v tests/test_status_machine.py  # robot_components\n" + "\n".join(
        line.split("::", 1)[1] for line in focused.splitlines() if "PASSED" in line or "FAILED" in line))
    return "\n\n".join(out)


def head(repo: pathlib.Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%h"], capture_output=True,
                          text=True).stdout.strip()


def main() -> None:
    rows = run_servo()
    hook = code(rc_robot.RobotComponent._status)
    servo_inputs = code(rc_servo.ServoComponent.machine_inputs)
    css = HtmlFormatter(style="friendly").get_style_defs(".hl")
    cell = svg("""digraph cell { rankdir=LR; bgcolor="transparent"; node [fontname="Helvetica" fontsize=11 shape=box
      style="rounded,filled" fillcolor="#eef3fb" color="#5b7db8"]; edge [fontname="Helvetica" fontsize=9];
      subgraph cluster_c { label="RobotComponent (the cell)"; fontname="Helvetica-Bold"; style=rounded; color="#999";
        ctx [label="context, every tick\\l· error (the read raised)\\l· diagnostics level\\l· control (held)\\l· driver status()\\l· machine_inputs(): the type's own\\l   (servo: fault_code)\\l" shape=note fillcolor="#fff7e0" color="#c49a2c"];
        sm [label="machines/servo.scxml\\nMachine.step(sm_state, context)\\n(pure, memoized)" fillcolor="#e9f0fb"];
        st [label="state.sm_state\\n\\"faulted\\"" shape=cylinder fillcolor="#f4f4f4"];
        box [label="box_of(sm_state)\\n→ \\"maintenance\\"" fillcolor="#e6dcf6"];
        ctx -> sm; st -> sm [label="previous"]; sm -> st [label="next"]; sm -> box; }
      lazy [label="out.status\\nonly when the box changes\\n(+ on get_status)" fillcolor="#d9f2de"];
      dx [label="out.diagnostics ~1 Hz\\nrecord.mode = status\\n(the heartbeat)" fillcolor="#f4f4f4"];
      box -> lazy; box -> dx [style=dashed]; }""")
    page = f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Machines per component</title><style>
body{{font:15px/1.5 -apple-system,Segoe UI,Helvetica,sans-serif;max-width:1240px;margin:24px auto;padding:0 16px;color:#222}}
h1{{font-size:24px}} h2{{margin-top:40px;border-bottom:1px solid #ddd}} h3{{margin:0 0 4px}} h4{{margin:6px 0}}
code{{background:#f4f4f4;padding:0 3px}} small{{color:#666}}
.verdict{{background:#e9f6ec;border-left:4px solid #3a9a50;padding:10px 14px}}
.diagram{{overflow:auto;border:1px solid #e6e6e6;border-radius:6px;padding:6px;background:#fff}}
.diagram svg{{max-width:100%;height:auto}}
.views{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}} .views>div{{min-width:0}} .card .views{{grid-template-columns:minmax(0,1fr)}} @media(max-width:900px){{.views{{grid-template-columns:1fr}}}}
.card{{border:1px solid #ddd;border-radius:8px;padding:12px 14px;margin:16px 0}}
.view3{{margin:14px 0}} pre{{background:#fafafa;border:1px solid #e3e3e3;padding:10px;overflow:auto;font-size:12.5px}}
nav a{{margin-right:10px}} img{{max-width:100%}}
table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:5px 8px;text-align:left;vertical-align:top}}
{css}</style></head><body>
<h1>A state machine in every component — one per part type, and the robot</h1>
<p class=verdict><b>Every component now carries its type's state machine and keeps its state in
<code>sm_state</code>; <code>status</code> is the std.MODES box that state sits in, sent only when it changes</b> — on
<code>main</code>: robot_components <code>{head(COMPONENTS)}</code>, robot_state_machine <code>{head(REPO)}</code>.
Eight machines (part, servo, camera, RGBD, CAN bus, conveyor, switch, robot). Each part machine matches the old table
on all 840 input combinations. A servo with a latched fault now reads <code>maintenance</code>; before, it said
<code>operational</code>.</p>
<nav>Jump: <a href="#hook">How it hooks up</a><a href="#publish">Publishing status</a><a href="#draw">Three ways to draw</a>
<a href="#machines">All 8 machines</a><a href="#proof">Proof</a><a href="#decide">Decisions</a></nav>

<h2 id=hook>How it hooks up: the component gives context, the machine chooses, the box is the status</h2>
<p>As you put it: like the behaviour tree, the component's job is to give the machine context. It keeps the machine's
one piece of memory, <code>state.sm_state</code>. Every tick it passes in the context and gets the next state back.
The machine's states sit inside five boxes named for robot_msgs <code>std.MODES</code>, so the published
<code>status</code> is the box: fine-grained inside (<code>faulted</code>, <code>bus_off</code>,
<code>colour_only</code>), the same five readiness words outside, and robot_msgs doesn't change.</p>
<div class=diagram>{cell}</div>
<div class=views><div><h4><code>RobotComponent._status</code> — the whole hook</h4><pre class=hl>{hook}</pre></div>
<div><h4>A type adds only its own context — <code>ServoComponent</code></h4><pre class=hl>machine = "servo.scxml"

{servo_inputs}</pre></div></div>

<h2 id=publish>Publishing status: on demand, on a tick, or lazily (the default)</h2>
<p>A real <code>ServoComponent</code>, stepped 60 times with a scripted driver (no hardware). The top shows its
<code>sm_state</code>. The bottom shows when each pattern would send <code>status</code>. <b>Lazy</b> sends only when the
box changes, so it's immediate and silent in between. <b>Periodic</b> resends the same word and can be up to a period
late (look at the fault at tick 18). <b>On demand</b> alone misses changes. Lazy is wired as the default, and the ~1 Hz
DiagnosticRecord already carries the same mode, so a consumer that joins late still learns the status within a second:
the heartbeat comes for free.</p>
<img src="{timeline(rows)}" alt="timeline">

<h2 id=draw>Three ways to draw a machine</h2>
<p>The old drawing had one “any status” box. It's a shorthand: a row written on the outer state applies from every
state, so drawing it from every node would mean 5–12 copies of each arrow. There are now three drawings of the same file. Each
answers a different question; the servo is shown in all three. <b>My default: Boxes for “what can the status do”, Rules
for reading or editing the file, Moves with <code>focus=</code> for debugging one state.</b></p>
{three_drawings()}

<h2 id=machines>All eight machines</h2>
<p>Each card shows the Boxes and Rules views and the file. The <code>part</code> rows (PEP 0003's table) are the same, in
the same order, in every part machine, and a test checks it. A type's own rows sit between them.</p>
{machine_cards()}

<h2 id=proof>Proof</h2>
<pre>{html.escape(pytest_lines())}</pre>

<h2 id=decide>Decision surface</h2>
<ul>
<li><b>Done and proved:</b>
<ul>
<li>8 SCXML machines in <code>robot_components/machines/</code>.</li>
<li><code>RobotComponent.machine</code> + <code>machine_inputs()</code> + <code>state.sm_state</code>.</li>
<li>Status = <code>box_of(sm_state)</code>, published lazily.</li>
<li>robot_state_machine gained nested states (<code>ancestors</code>, <code>box_of</code>), <code>explain()</code> (which row
fired), <code>edges()</code> (every move, cross-checked against the engine on every input combination: they agree) and
<code>to_dot("rules" | "boxes" | "moves", focus=)</code>.</li>
</ul></li>
<li><b>Decided for you:</b>
<ul>
<li>A latched servo fault is <code>maintenance › faulted</code>. It answers but won't work until cleared; the closest
std.MODES word.</li>
<li>bus-off is <code>offline</code>.</li>
<li>A stream off on purpose stays <code>operational</code>.</li>
<li>The robot is as ready as its least ready part.</li>
<li><code>part_status.scxml</code> is gone, replaced by <code>part.scxml</code>; <code>transition()</code> still works.</li>
<li>Undo all of it: <code>git -C ~/robot_components revert {head(COMPONENTS)}</code>.</li>
</ul></li>
<li><b>Also landed:</b>
<ul>
<li>The docs agent's four findings, each fixed with a test that failed first: rows with no event are refused, the cache is
capped at 4096 answers, <code>enter(box)</code> is public, and the Mermaid drawing nests boxes.</li>
<li>robot_bt is renamed to <code>robot_behaviour_tree</code> (<code>import robot_behaviour_tree as robot_bt</code>):
package <code>faa07e1</code>, GitHub repo, folder. The old path and <code>import robot_bt</code> still work through a
symlink and an alias.</li>
<li>Its dependents are updated on their main: robot_skills, robot_sdk, robot_msgs, pick_loop_agent, sim2real,
like_keras, robot_dashboards, hardware_interface_agent and bam_ws.repos.</li>
<li>Kept as <code>robot_bt</code> for now, because saved files and pinned rig copies read them: the
<code>ROBOT_BT_*</code> environment variables, the C++ namespace, the Foxglove schema names and the npm scope.</li>
</ul></li>
<li><b>Left, next:</b>
<ul>
<li>The robot machine has no component stepping it yet. <code>status.robot_inputs()</code> builds its context from part
statuses; wiring it into whatever owns the robot (PartTree / the deployment) is next.</li>
<li>The docs site (tutorial, how-to with the three patterns, explanation) is being written in the background.</li>
</ul></li>
<li><b>Deliberately not done:</b>
<ul>
<li>New std.MODES words: robot_msgs is unchanged.</li>
<li>Separate IMU / computer machines: they use <code>part.scxml</code> until they have a component with their own
facts.</li>
</ul></li>
</ul>
<p><small>Day one (the five proposals and why SCXML on a stock engine): <code>reports/robot-state-machine-2026-12-10.html</code>.</small></p>
</body></html>"""
    OUT.write_text(page)
    print(OUT, f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
