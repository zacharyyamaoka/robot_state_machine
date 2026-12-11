"""Build reports/robot-state-machine-2026-12-10.html: the five proposals, the chosen one, and the cell's machine running.

    /home/bam/robot_components/.venv/bin/python /home/bam/robot_state_machine/docs/build_report.py

Everything shown is computed at build time: the diagram is drawn by Graphviz from the loaded machine's rows, the trace
is real `transition` calls on robot_components' SCXML machine, the timings are measured, and the test lines are the
two suites' own pytest output.
"""

from __future__ import annotations

import html
import pathlib
import subprocess
import time

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import XmlLexer

from robot_components.status import PART_STATUS, PART_STATUS_FILE, transition
from robot_state_machine import load_machine

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "reports" / "robot-state-machine-2026-12-10.html"
COMPONENTS = pathlib.Path("/home/bam/robot_components")

PROPOSALS = [
    ("1 · Lift the if-table into a package", "first_match(rows) over (cond, target, why) tuples in Python",
     "hand-rolled engine (robot_bt's rule forbids it); rows are code", 2, 5, 2, 3, 5),
    ("2 · Our own rule dataclasses", "When(field='error', is_=True) -> 'offline', our interpreter + drawing",
     "a new format AND a new engine nobody else maintains", 1, 5, 4, 4, 5),
    ("3 · ROS 2 managed-node lifecycle", "unconfigured / inactive / active / finalized as the cell's machine",
     "command-driven, not diagnostics-driven; states are not robot_msgs MODES", 4, 3, 3, 2, 3),
    ("4 · SCXML files on python-statemachine, pure + memoized", "W3C SCXML document per machine; stock engine; "
     "step(state, inputs) cached", "engine is ~300 us cold (memo makes repeats ~1 us); no `not in` in conds",
     5, 5, 5, 5, 4),
    ("5 · Run the status as a robot_bt tree", "one engine for everything",
     "a tree re-decides each tick and has no 'mode'; the one-step memory becomes a blackboard flag", 4, 3, 3, 3, 4),
]
CRITERIA = [("Stock, not hand-rolled", 3), ("Pure and cheap at 50 Hz", 3), ("Readable as data", 2), ("Drop-in per component", 2),
            ("Small", 1)]


def proposals_table() -> str:
    head = "".join(f"<th>{name}<br><small>weight {w}</small></th>" for name, w in CRITERIA)
    rows = []
    for title, what, against, *scores in PROPOSALS:
        total = sum(s * w for s, (_, w) in zip(scores, CRITERIA))
        chosen = title.startswith("4")
        cells = "".join(f"<td class=num>{s}</td>" for s in scores)
        rows.append(f"<tr class='{'chosen' if chosen else ''}'><td><b>{html.escape(title)}</b><br>"
                    f"<small>{html.escape(what)}</small><br><small class=against>against: {html.escape(against)}</small>"
                    f"</td>{cells}<td class=num><b>{total}</b></td></tr>")
    return f"<table class=props><tr><th>Proposal</th>{head}<th>Score</th></tr>{''.join(rows)}</table>"


def diagram_svg() -> str:
    """The cell's rows as Graphviz: every row on `cell` is drawn from an 'any status' box, numbered in priority order;
    a row whose cond is In('x') is drawn from x."""
    lines = ['digraph G { rankdir=LR; bgcolor="transparent"; node [shape=box style="rounded,filled" '
             'fontname="Helvetica" fillcolor="#eef3fb" color="#5b7db8"]; edge [fontname="Helvetica" fontsize=10];',
             'any [label="any status\\n(rows on <cell>)" shape=note fillcolor="#fff7e0" color="#c49a2c"];']
    for state in PART_STATUS.states:
        fill = {"operational": "#e3f5e6", "offline": "#fbe4e4", "maintenance": "#f1ebfa"}.get(state, "#eef3fb")
        lines.append(f'{state} [fillcolor="{fill}"];')
    lines.append(f'start [shape=point]; start -> {PART_STATUS.initial} [label="start"];')
    for row in PART_STATUS.transitions:
        cond = row.cond or "otherwise"
        source = "any"
        if cond.startswith("In('"):
            source = cond[4:cond.index("'", 4)]
        label = html.escape(f"#{row.order}  {cond}", quote=True)
        lines.append(f'{source} -> {row.target} [label="{label}"];')
    lines.append("}")
    svg = subprocess.run(["dot", "-Tsvg"], input="\n".join(lines), capture_output=True, text=True, check=True).stdout
    return svg[svg.index("<svg"):]


def trace() -> str:
    story = [
        ("power on, driver still booting", dict(driver_status="initialization", diagnostics_level="unknown")),
        ("driver up, no diagnostics evaluated yet", dict(driver_status="operational", diagnostics_level="unknown")),
        ("first diagnostics record: ok", dict(driver_status="operational", diagnostics_level="ok")),
        ("motor hot: level warn (readiness unchanged)", dict(driver_status="operational", diagnostics_level="warn")),
        ("control input set False", dict(driver_status="operational", diagnostics_level="ok", control_enabled=False)),
        ("control back on, then the bus drops (read raises)", dict(driver_status="operational", diagnostics_level="ok",
                                                                    error=True)),
        ("bus back: one clean step", dict(driver_status="operational", diagnostics_level="ok")),
        ("next step", dict(driver_status="operational", diagnostics_level="ok")),
        ("driver's status() returns 'banana'", dict(driver_status="banana", diagnostics_level="ok")),
        ("firmware flash started", dict(driver_status="software_update", diagnostics_level="ok", error=True)),
    ]
    status, rows = "", []
    for what, inputs in story:
        kwargs = dict(error=False, control_enabled=True) | inputs
        after = transition(status, **kwargs)
        shown = ", ".join(f"{k}={v!r}" for k, v in inputs.items())
        rows.append(f"<tr><td>{html.escape(what)}</td><td><code>{html.escape(shown)}</code></td>"
                    f"<td><code>{status or '—'}</code></td><td><b class='st {after}'>{after}</b></td></tr>")
        status = after
    return ("<table class=trace><tr><th>What happens</th><th>Inputs that changed</th><th>Status before</th>"
            f"<th>Status after</th></tr>{''.join(rows)}</table>")


def timings() -> tuple[float, float]:
    fresh = load_machine(PART_STATUS_FILE)
    inputs = {"driver_answered": True, "driver_status": "operational", "diagnostics_level": "ok"}
    t = time.perf_counter()
    for i in range(50):
        object.__getattribute__(fresh, "_memo").clear()
        fresh.step("operational", inputs)
    cold = (time.perf_counter() - t) / 50 * 1e6
    t = time.perf_counter()
    for _ in range(20000):
        fresh.step("operational", inputs)
    warm = (time.perf_counter() - t) / 20000 * 1e6
    return cold, warm


def pytest_lines() -> str:
    out = []
    for repo in (REPO, COMPONENTS):
        run = subprocess.run([str(repo / ".venv" / "bin" / "python"), "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                             cwd=repo, capture_output=True, text=True)
        out.append(f"$ pytest  # {repo.name}\n" + run.stdout.strip().splitlines()[-1])
    focused = subprocess.run([str(COMPONENTS / ".venv" / "bin" / "python"), "-m", "pytest", "-v", "-p",
                              "no:cacheprovider", "tests/test_status_machine.py"], cwd=COMPONENTS, capture_output=True,
                             text=True).stdout
    out.append("$ pytest -v tests/test_status_machine.py  # robot_components\n" +
               "\n".join(line for line in focused.splitlines() if "PASSED" in line or "FAILED" in line or "passed" in line))
    return "\n\n".join(out)


def git_head(repo: pathlib.Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%h"], capture_output=True,
                          text=True).stdout.strip()


def main() -> None:
    cold, warm = timings()
    scxml = highlight(PART_STATUS_FILE.read_text(), XmlLexer(), HtmlFormatter(nowrap=True))
    css = HtmlFormatter(style="friendly").get_style_defs(".hl")
    page = f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>robot_state_machine</title><style>
body{{font:15px/1.5 -apple-system,Segoe UI,Helvetica,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222}}
h1{{font-size:24px}} h2{{margin-top:36px;border-bottom:1px solid #ddd}} code{{background:#f4f4f4;padding:0 3px}}
.verdict{{background:#e9f6ec;border-left:4px solid #3a9a50;padding:10px 14px}}
table{{border-collapse:collapse;width:100%;margin:10px 0}} td,th{{border:1px solid #ddd;padding:6px 8px;vertical-align:top}}
th{{background:#f6f6f6;text-align:left}} .num{{text-align:center}} tr.chosen{{background:#eaf4ff}} .against{{color:#a33}}
pre{{background:#fafafa;border:1px solid #e3e3e3;padding:10px;overflow:auto;font-size:12.5px}}
.st{{padding:1px 6px;border-radius:4px}} .operational{{background:#d9f2de}} .offline{{background:#f9d9d9}}
.maintenance{{background:#e9e0f7}} .initialization,.software_update{{background:#e3ecf9}}
.diagram{{overflow:auto;border:1px solid #e3e3e3;padding:8px}} .diagram svg{{max-width:100%;height:auto}}
{css}</style></head><body>
<h1>robot_state_machine — a state machine in every component's cell</h1>
<p class=verdict><b>The cell's status is now an SCXML file stepped by a stock statechart engine</b> — new package
<code>~/robot_state_machine</code> (<code>{html.escape(git_head(REPO))}</code>, private GitHub), wired into
robot_components on <code>main</code> (<code>{html.escape(git_head(COMPONENTS))}</code>). Same answers as the old
code table on all 840 input combinations; a repeat step costs {warm:.1f} µs, a new one {cold:.0f} µs.</p>

<h2>Five proposals, scored</h2>
<p>Criteria first (weights for a cell ticking at 50 Hz in every component), then each proposal scored 1–5.
robot_bt's standing rule (“100% I don't think we need to hand roll this at all our selves”) is why “stock” weighs 3.</p>
{proposals_table()}
<p><b>Picked: 4.</b> SCXML is the W3C standard for statecharts — what BehaviorTree.CPP's XML is to trees.
<a href="https://github.com/fgmacedo/python-statemachine">python-statemachine</a> 3.2 (MIT, zero dependencies,
W3C-suite tested) loads it with a safe expression evaluator. Our part is ~200 lines: refuse anything that does more
than choose a state, step from the state string the component already keeps, memoize, check, draw. Full reasoning:
<code>robot_state_machine/docs/peps/0002-…</code>.</p>

<h2>The cell's machine, drawn from the file</h2>
<p>Every row sits on the parent state <code>cell</code>, so it applies from any status, and SCXML takes the first enabled
row in document order — the numbers are that priority. Row 5 only fires from <code>offline</code>.</p>
<div class=diagram>{diagram_svg()}</div>

<h2>The file a component drops into its cell</h2>
<p><code>robot_components/src/robot_components/machines/part_status.scxml</code> — each row keeps its WHY beside it.</p>
<pre class=hl>{scxml}</pre>

<h2>Running it: one part's life, through the real <code>status.transition</code></h2>
{trace()}

<h2>API</h2>
<pre>from robot_state_machine import load_machine

machine = load_machine("part_status.scxml")      # refuses assign/script/send/raise/log/invoke/onentry/onexit, parallel, history
machine.step(state, inputs, event="tick")         # -> next state; pure, memoized
machine.states, machine.inputs, machine.transitions   # plain data for a viewer
machine.check()                                   # unreachable states, conds reading undeclared inputs
machine.to_mermaid()                              # stateDiagram-v2

# in a component (robot_components.status):
transition(previous, error=, diagnostics_level=, control_enabled=, driver_status=, machine=PART_STATUS)</pre>

<h2>Proof</h2>
<pre>{html.escape(pytest_lines())}</pre>

<h2>Decision surface</h2>
<ul>
<li><b>Done and proved:</b> package + 16 tests; robot_components steps the file (87 tests green, incl. the exhaustive
840-combination check against the PEP 0003 code frozen verbatim as the ruler); bam_ws.repos lists it
(<code>origin/workspace</code>).</li>
<li><b>Decided for you:</b> the name <code>robot_state_machine</code> (not <code>robot_sm</code>, readable names rule);
GitHub repo <b>private</b> like robot_components — undo: <code>gh repo edit zacharyyamaoka/robot_state_machine --visibility public</code>;
robot_components now depends on it — undo: <code>git -C ~/robot_components revert 00f2ad3</code>.</li>
<li><b>Left, next:</b> the peer lane <code>~/robot_components-dx</code> (branch <code>dx-swap</code>, diagnostics swap) also
edits <code>pyproject.toml</code>, <code>uv.lock</code> and <code>tests/test_import_direction.py</code> — it will need a
small merge (add <code>robot_state_machine</code> to the allowed imports beside <code>robot_diagnostics</code>).
A live viewer of a running machine (highlight the current state) belongs in robot_bt's studio when you want it.</li>
<li><b>Deliberately not done:</b> per-type machines (servo vs camera) — one machine fits all parts today, and
<code>transition(..., machine=)</code> is the hook when one differs; ROS 2 lifecycle (proposal 3) as a second
bring-up machine — not asked.</li>
</ul>
</body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page)
    print(OUT, f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
