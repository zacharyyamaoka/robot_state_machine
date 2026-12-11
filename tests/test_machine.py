"""robot_state_machine's promises: load an SCXML file, refuse an impure one, step it purely, check it, draw it."""

from pathlib import Path

import pytest

from robot_state_machine import IMPURE_TAGS, load_machine

HERE = Path(__file__).parent
DOOR = HERE / "machines" / "door.scxml"


def test_loads_states_inputs_and_rows_in_document_order():
    door = load_machine(DOOR)
    assert door.name == "Door"
    assert door.initial == "closed"
    assert door.states == ("closed", "open")
    assert dict(door.inputs) == {"locked": False, "force": 0.0}
    assert [(t.source, t.event, t.target, t.order) for t in door.transitions] == [
        ("closed", "push", "open", 1), ("open", "close", "closed", 2)]


def test_step_is_the_engines_answer():
    door = load_machine(DOOR)
    assert door.step("closed", {"force": 9.0}, event="push") == "open"
    assert door.step("closed", {"force": 9.0, "locked": True}, event="push") == "closed"
    assert door.step("closed", {"force": 1.0}, event="push") == "closed"
    assert door.step("open", event="close") == "closed"
    assert door.step(None, event="close") == "closed", "None starts from the initial state"


def test_an_event_with_no_row_changes_nothing():
    assert load_machine(DOOR).step("open", event="kick") == "open"


def test_step_is_pure_and_memoized():
    door = load_machine(DOOR)
    first = door.step("closed", {"force": 9.0}, event="push")
    assert len(door._memo) == 1
    object.__setattr__(door, "_chart", None)  # the engine is gone: a repeat must come from the memo
    assert door.step("closed", {"force": 9.0}, event="push") == first


def test_unhashable_inputs_still_step():
    door = load_machine(DOOR)
    assert door.step("closed", {"force": 9.0, "locked": []}, event="push") == "open"  # [] is falsy
    assert door._memo == {}


def test_an_unknown_input_or_state_raises():
    door = load_machine(DOOR)
    with pytest.raises(KeyError, match="lokced"):
        door.step("closed", {"lokced": True}, event="push")
    with pytest.raises(ValueError, match="ajar"):
        door.step("ajar", event="push")


@pytest.mark.parametrize("tag", ["assign", "send", "script", "log", "raise", "onentry"])
def test_executable_content_is_refused(tmp_path, tag):
    assert tag in IMPURE_TAGS
    body = {"assign": '<assign location="locked" expr="True"/>', "send": '<send event="x"/>',
            "script": "<script>pass</script>", "log": '<log expr="1"/>', "raise": '<raise event="x"/>',
            "onentry": "<onentry/>"}[tag]
    path = tmp_path / "bad.scxml"
    where = body if tag == "onentry" else f'<transition event="go" target="b">{body}</transition>'
    path.write_text(f'<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" initial="a">'
                    f'<state id="a">{where}</state><state id="b"/></scxml>')
    with pytest.raises(ValueError, match=f"<{tag}>"):
        load_machine(path)


def test_parallel_is_refused(tmp_path):
    path = tmp_path / "p.scxml"
    path.write_text('<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" initial="p">'
                    '<parallel id="p"><state id="a"/><state id="b"/></parallel></scxml>')
    with pytest.raises(ValueError, match="<parallel>"):
        load_machine(path)


def test_check_names_an_unreachable_state_and_an_undeclared_input(tmp_path):
    path = tmp_path / "m.scxml"
    path.write_text('<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" initial="a">'
                    '<datamodel><data id="x" expr="0"/></datamodel>'
                    '<state id="a"><transition event="t" cond="y > 1" target="a"/></state>'
                    '<state id="lonely"/></scxml>')
    problems = load_machine(path).check()
    assert any("'lonely'" in p for p in problems)
    assert any("'y'" in p for p in problems)
    assert load_machine(DOOR).check() == []


def test_mermaid_draws_every_row():
    text = load_machine(DOOR).to_mermaid()
    assert text.startswith("stateDiagram-v2")
    assert "closed --> open: #1 not locked and force > 5.0" in text
    assert "open --> closed: #2 otherwise" in text
