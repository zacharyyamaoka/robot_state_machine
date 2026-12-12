"""
04 · A machine inside a component
=================================

A component keeps one string, `sm_state`, and on every tick hands the machine its context (the inputs). The machine
answers with the next state; the component turns it into `status` (the box the state sits in). The only open question
is *when to publish* that status. This runs one part for 6 seconds at 10 Hz under three answers:

- **on demand**: only when somebody asks (`get_status`);
- **on a set tick**: every second, whether or not it changed;
- **lazy** (the recommended one): when the status changes or when asked, and the ~1 Hz diagnostics record carries it
  too, as a heartbeat.

The top strip is the part's `sm_state` over time. Each row below is one publishing pattern; a dot is a message on the
`status` port (a hollow dot is the status riding on the diagnostics heartbeat). The red line is a consumer that joins
late: when does it first learn the status?
"""

import matplotlib.pyplot as plt

from robot_state_machine import load_machine

PART = load_machine("""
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

TICKS, PERIOD = 60, 0.1  # 6 s at 10 Hz
HEARTBEAT = 10  # the diagnostics record: once a second
ASKS = {15, 52}  # ticks at which somebody calls get_status
LATE_JOINER = 33


class Part:
    """The component's shell: it keeps `sm_state` and `status`, and gives the machine its context every tick."""

    def __init__(self):
        self.sm_state, self.status, self.diagnostics_level = None, None, "unknown"

    def context(self, tick):
        """What the component knows this tick (the machine's inputs)."""
        if tick == HEARTBEAT:  # the first diagnostics record arrives one second in
            self.diagnostics_level = "ok"
        return {"driver_status": "offline" if tick < 6 else "initialization" if tick < 9 else "operational",
                "error": 25 <= tick < 28, "control_enabled": not 42 <= tick < 47,
                "diagnostics_level": self.diagnostics_level}

    def tick(self, tick):
        """Step the machine; return the status when it changed (the lazy pattern's trigger)."""
        self.sm_state = PART.step(self.sm_state, self.context(tick))
        status = PART.box_of(self.sm_state)
        changed = status != self.status
        self.status = status
        return changed


def run(pattern):
    """Publish times (ticks) of `status` under one pattern, and the heartbeat times that carry it too."""
    part, published, history = Part(), [], []
    for tick in range(TICKS):
        changed = part.tick(tick)
        history.append((part.sm_state, part.status))
        if pattern == "on demand" and tick in ASKS:
            published.append(tick)
        elif pattern == "on a set tick" and tick % HEARTBEAT == 0:
            published.append(tick)
        elif pattern == "lazy" and (changed or tick in ASKS):
            published.append(tick)
    heartbeats = list(range(HEARTBEAT, TICKS, HEARTBEAT)) if pattern == "lazy" else []
    return published, heartbeats, history


def first_heard(published, heartbeats, after):
    """The first tick at or after `after` on which a listener sees a status message."""
    return next((tick for tick in sorted(published + heartbeats) if tick >= after), None)


def lag(published, heartbeats, changes):
    """Ticks between each real status change and the first message at or after it."""
    heard = [first_heard(published, heartbeats, tick) for tick in changes]
    return [None if tick is None else tick - change for tick, change in zip(heard, changes)]


patterns = ["on demand", "on a set tick", "lazy"]
results = {pattern: run(pattern) for pattern in patterns}
history = results["lazy"][2]
changes = [t for t in range(TICKS) if t == 0 or history[t][1] != history[t - 1][1]]
print("status changes at ticks:", changes)
for pattern in patterns:
    published, heartbeats, _ = results[pattern]
    worst = max(x for x in lag(published, heartbeats, changes) if x is not None)
    joined = first_heard(published, heartbeats, LATE_JOINER)
    print(f"{pattern:>14}: {len(published):2d} status messages, worst delay {worst * PERIOD:.1f} s, "
          f"late joiner (tick {LATE_JOINER}) hears at tick {joined}")

COLOURS = {"initialization": "#fde8b0", "operational": "#bfe5c0", "maintenance": "#c9d6f2", "offline": "#f4c1c1"}
states = sorted(PART.states, key=lambda state: (list(COLOURS).index(PART.box_of(state)), state))  # grouped by box
figure, axes = plt.subplots(4, 1, figsize=(12.8, 8), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1, 1]})
timeline = axes[0]
for tick, (sm_state, status) in enumerate(history):
    timeline.axvspan(tick, tick + 1, color=COLOURS[status], lw=0)
timeline.step(range(TICKS + 1), [states.index(sm_state) for sm_state, _ in history] + [states.index(history[-1][0])], where="post",
              color="#333", lw=2.5)
timeline.set_yticks(range(len(states)), states, fontsize=11)
timeline.set_title("the part's sm_state (background colour = its status box)", fontsize=15, loc="left")
for index, pattern in enumerate(patterns, start=1):
    published, heartbeats, _ = results[pattern]
    axis = axes[index]
    axis.vlines(changes, 0, 1, color="#bbb", lw=1, ls=":")
    axis.scatter([t + 0.5 for t in heartbeats], [0.5] * len(heartbeats), facecolors="none", edgecolors="#444", s=110)
    axis.scatter([t + 0.5 for t in published], [0.5] * len(published), color="#1f6fb2", s=110, zorder=3)
    axis.set_yticks([])
    axis.set_ylim(0, 1)
    axis.set_ylabel(f"{pattern}\n{len(published)} msgs", rotation=0, ha="right", va="center", fontsize=12)
for axis in axes:
    axis.axvline(LATE_JOINER, color="#c0392b", lw=2)
axes[1].text(LATE_JOINER + 0.6, 0.5, "a consumer joins here", color="#c0392b", fontsize=12, va="center")
axes[-1].set_xlabel("tick (10 per second); dotted lines: the status really changed", fontsize=12)
axes[-1].set_xlim(0, TICKS)
plt.tight_layout()
plt.show()
