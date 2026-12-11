"""A state machine as an SCXML file + inputs in -> the next state out, on a stock statechart engine.

The state-machine tool, the sibling of robot_bt: it loads, steps, checks and draws W3C SCXML machines. It holds no
robot's machines: each component ships its own SCXML file (robot_components' part status is the first).
"""

from robot_state_machine.machine import IMPURE_TAGS, UNSUPPORTED_TAGS, Machine, Transition, load_machine

__all__ = ["IMPURE_TAGS", "Machine", "Transition", "UNSUPPORTED_TAGS", "load_machine"]
