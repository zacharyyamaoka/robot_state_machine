"""Zach, 2026-12-11 (vibetracks feedback fb-b6010c17): "I really like how we're taking the view of just using pure data,
just like we did for the behavior tree ... using a stock description, very mature. We definitely do not have to
reinvent the wheel here on the state machine at all."

Held here: a machine is a W3C SCXML document (pure data, no code), and every step's answer comes from the stock
python-statemachine engine, never from code of ours.
"""

import pytest
from statemachine import StateChart

from robot_state_machine import IMPURE_TAGS, load_machine

DOC = """<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="M" initial="a">
  <datamodel><data id="go" expr="False"/></datamodel>
  <state id="a"><transition event="tick" cond="go" target="b"/></state>
  <state id="b"><transition event="tick" cond="not go" target="a"/></state>
</scxml>"""


def test_the_description_is_standard_scxml_and_the_engine_is_stock():
    machine = load_machine(DOC)
    assert issubclass(machine._chart, StateChart), "the stock engine's class, loaded from the SCXML text"


def test_every_answer_comes_from_the_stock_engine(monkeypatch):
    machine = load_machine(DOC)
    calls = []
    original = StateChart.send

    def counted(self, *args, **kwargs):
        calls.append(args)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(StateChart, "send", counted)
    assert machine.step("a", {"go": True}) == "b"
    assert calls, "a new (state, inputs) was answered by the engine, not by our code"


def test_a_machine_is_pure_data_code_in_it_is_refused():
    for tag in ("script", "assign", "send"):
        assert tag in IMPURE_TAGS
    with pytest.raises(ValueError, match="<script>"):
        load_machine(DOC.replace('<state id="b">', '<state id="b"><onentry/>').replace("<onentry/>", "")
                     .replace('target="b"/>', 'target="b"><script>x = 1</script></transition>'))


def test_a_step_is_a_pure_function():
    machine = load_machine(DOC)
    answers = {machine.step("a", {"go": True}) for _ in range(3)}
    assert answers == {"b"} and machine.inputs["go"] is False, "same in, same out; the machine itself unchanged"
