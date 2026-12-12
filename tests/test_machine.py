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


NESTED = """
<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" datamodel="python" name="Lamp" initial="lamp">
  <datamodel><data id="power" expr="True"/><data id="on" expr="False"/><data id="volts" expr="12.0"/></datamodel>
  <state id="lamp" initial="working">
    <transition event="tick" cond="not power" target="dark"/>
    <transition event="tick" cond="volts &lt; 10.5" target="brownout"/>
    <transition event="tick" cond="In('broken') and power" target="lit"/>
    <transition event="tick" cond="on" target="lit"/>
    <transition event="tick" target="unlit"/>
    <state id="working" initial="unlit"><state id="unlit"/><state id="lit"/></state>
    <state id="broken" initial="dark"><state id="dark"/><state id="brownout"/></state>
  </state>
</scxml>"""


def test_nested_states_their_boxes_and_ancestors():
    lamp = load_machine(NESTED)
    assert lamp.states == ("unlit", "lit", "dark", "brownout")
    assert lamp.initial == "unlit"
    assert lamp.ancestors("lit") == ("lamp", "working")
    assert lamp.box_of("brownout") == "broken", "the box below the single top state"
    assert lamp.step("unlit", {"on": True}) == "lit"
    assert lamp.step("lit", {"power": False}) == "dark"


def test_explain_names_the_row_the_engine_takes():
    lamp = load_machine(NESTED)
    row = lamp.explain("dark", {"power": True})
    assert row.order == 3 and row.target == "lit", "In('broken') fires from inside the broken box"
    assert lamp.explain("unlit", {"volts": 9.0}).order == 2
    assert lamp.explain("unlit", {}).order == 5


def test_edges_are_the_engine_on_every_input_combination():
    lamp = load_machine(NESTED)
    assert 9.0 < 10.5 < 12.0 and any(v < 10.5 for v in lamp.domain()["volts"]), "the domain straddles each constant"
    edges = lamp.edges()
    assert ("unlit", "lit") in edges and ("lit", "dark") in edges and ("brownout", "lit") in edges
    assert ("unlit", "unlit") not in edges, "staying put is not a move"
    assert [row.order for row in edges[("unlit", "brownout")]] == [2]


@pytest.mark.parametrize("style", ["rules", "moves", "boxes"])
def test_every_drawing_is_valid_dot(style):
    import shutil
    import subprocess

    text = load_machine(NESTED).to_dot(style)
    assert text.startswith("digraph")
    if shutil.which("dot"):
        subprocess.run(["dot", "-Tsvg"], input=text, text=True, capture_output=True, check=True)


def test_rules_drawing_starts_an_in_row_at_its_box():
    text = load_machine(NESTED).to_dot("rules")
    assert '"any::lamp" -> "lit" [label="#3' not in text
    assert 'ltail="cluster_broken"' in text


def test_an_eventless_row_is_refused():
    """A row with no event fires on its own after any event (SCXML), which explain/edges/drawings would not show."""
    with pytest.raises(ValueError, match="no event"):
        load_machine('<scxml xmlns="http://www.w3.org/2005/07/scxml" version="1.0" initial="a">'
                     '<state id="a"><transition event="go" target="c"/><transition target="b"/></state>'
                     '<state id="b"/><state id="c"/></scxml>')


def test_the_memo_is_bounded():
    from robot_state_machine.machine import MEMO_SIZE

    door = load_machine(DOOR)
    for i in range(MEMO_SIZE + 50):
        door.step("closed", {"force": float(i)}, event="push")
    assert len(door._memo) <= MEMO_SIZE


def test_enter_is_public_and_step_starts_from_a_box():
    lamp = load_machine(NESTED)
    assert lamp.enter("broken") == "dark" and lamp.enter("lit") == "lit"
    assert lamp.step("broken", {"on": True}) == "lit", "a box name starts from the box's first state"


def test_mermaid_nests_boxes():
    text = load_machine(NESTED).to_mermaid()
    assert "state lamp {" in text and "state working {" in text and "state broken {" in text
    assert text.count("        unlit") == 0 or text.count("unlit\n") >= 1
    lines = text.splitlines()
    assert lines.index("    state lamp {") < next(i for i, l in enumerate(lines) if l.strip() == "state working {")


def test_a_drawing_can_hold_an_input_fixed():
    """WHY: robot_components' lifecycle input would multiply the moves graph 5x; a drawing pins it instead."""
    lamp = load_machine(NESTED)
    assert ("unlit", "brownout") in lamp.edges()
    assert lamp.domain(fixed={"volts": 12.0})["volts"] == (12.0,)
    pinned = lamp.edges(fixed={"volts": 12.0})
    assert ("unlit", "brownout") not in pinned and ("unlit", "lit") in pinned
    assert all(len(v) == 1 for k, v in lamp.domain(fixed={"volts": 12.0}).items() if k == "volts")
    assert lamp.to_dot("moves", fixed={"volts": 12.0}) != lamp.to_dot("moves")
    with pytest.raises(KeyError):
        lamp.domain(fixed={"nope": 1})
