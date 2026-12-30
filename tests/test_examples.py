"""Smoke tests for shared_contracts: validate every example JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from screenplan_contracts import (
    ContractValidationError,
    get_artifacts_spec,
    validate_event_status,
    validate_script_action_log,
    validate_agent_tool_manifest,
    validate_script_action_result,
    validate_script_props,
    validate_script_status,
    validate_script_versions,
    validate_ui_graph,
    validate_ui_graph_run,
)

# CONTRACTS_DIR: another checkout of screenplan-contracts, such as a worktree
# whose schemas package is on PYTHONPATH.
EXAMPLES = Path(
    os.environ.get("CONTRACTS_DIR") or Path(__file__).resolve().parents[2] / "screenplan-contracts"
) / "examples"


def _load(name: str):
    return json.loads((EXAMPLES / name).read_text("utf-8"))


def test_script_status_example():
    out = validate_script_status(_load("script-status.example.json"))
    assert out.script_id


def test_event_status_example():
    out = validate_event_status(_load("event-status.example.json"))
    assert out.type == "sequence"


def test_script_action_log_example():
    out = validate_script_action_log(_load("script-action-log.example.json"))
    assert out.target_system.root == "python"  # ActionTarget: a slot, host, none, blank or a v22 driver type
    assert out.pre_file is not None
    assert out.post_file is None  # `{}` collapses to None


def test_artifacts_spec_loads():
    spec = get_artifacts_spec()
    assert spec.version == 1
    assert "detectObject" in spec.actions
    assert spec.actions["scriptReference"].attributes is not None


def test_negative_script_status():
    with pytest.raises(ContractValidationError):
        validate_script_status({"script_id": "x"})


def test_script_action_result_example():
    out = validate_script_action_result(_load("script-action-result.example.json"))
    assert out.root.action == "detectObject"
    assert out.root.fields.matches[0].score == 0.909


def test_script_action_result_rejects_unknown_fields():
    data = _load("script-action-result.example.json")
    data["fields"]["typo_field"] = 1
    with pytest.raises(ContractValidationError):
        validate_script_action_result(data)


def test_script_action_result_for_an_action_without_fields():
    out = validate_script_action_result({
        "format": "screenplan.action-result", "version": 1,
        "action": "sleepStatement", "action_group": 3, "script_counter": 4, "fields": {},
    })
    assert out.root.action == "sleepStatement"



def test_script_props_example_with_agent_tool():
    out = validate_script_props(_load("script-props.example.json"))
    assert out.agent_tool.name == "open_app"
    assert out.agent_tool.effects.value == "changes-device"
    assert out.agent_tool.inputs["name"].model_dump()["type"] == "string"
    assert out.agent_tool.timeout_seconds == 120


def test_agent_tool_defaults():
    out = validate_agent_tool_manifest({"description": "Reads the clock.", "effects": "reads-device"})
    assert out.name is None
    assert out.inputs == {} and out.outputs == {}
    assert out.repeatable is False
    assert out.timeout_seconds == 600


@pytest.mark.parametrize("manifest", [
    {"effects": "reads-device"},
    {"description": "", "effects": "reads-device"},
    {"description": "x"},
    {"description": "x", "effects": "writes-disk"},
    {"description": "x", "effects": "reads-device", "name": "OpenApp"},
    {"description": "x", "effects": "reads-device", "name": "a" * 65},
    {"description": "x", "effects": "reads-device", "inputs": {"name": "string"}},
    {"description": "x", "effects": "reads-device", "timeoutSeconds": 0},
    {"description": "x", "effects": "reads-device", "timeoutSeconds": 7201},
    {"description": "x", "effects": "reads-device", "secrets": ["password"]},
], ids=[
    "no description", "empty description", "no effects", "unknown effects", "name with capitals",
    "name too long", "input schema not an object", "timeout 0", "timeout above 7200", "unknown key",
])
def test_agent_tool_rejects(manifest):
    with pytest.raises(ContractValidationError):
        validate_agent_tool_manifest(manifest)
    props = _load("script-props.example.json")
    props["agentTool"] = manifest
    with pytest.raises(ContractValidationError):
        validate_script_props(props)


def test_action_log_with_needs_approval_status():
    data = _load("script-action-log.example.json")
    data["status"] = "NEEDS_APPROVAL"
    out = validate_script_action_log(data)
    assert out.status.value == "NEEDS_APPROVAL"
    data["status"] = "NEEDS_SOMETHING"
    with pytest.raises(ContractValidationError):
        validate_script_action_log(data)


def test_script_action_result_v2_capture():
    out = validate_script_action_result(_load("script-action-result-v2.example.json"))
    assert out.root.version == 2
    assert out.root.capture.taken_by.value == "action"
    assert out.root.fields.input_at.root.root.endswith("Z")


def test_script_action_result_v2_rejects_a_bad_capture():
    data = _load("script-action-result-v2.example.json")
    data["capture"]["taken_by"] = "someone"
    with pytest.raises(ContractValidationError):
        validate_script_action_result(data)
    data = _load("script-action-result-v2.example.json")
    data["capture"]["captured_at"] = "2026-11-01 17:00:04"
    with pytest.raises(ContractValidationError):
        validate_script_action_result(data)


def test_keyboard_result_masked():
    out = validate_script_action_result(_load("script-action-result-keyboard.example.json"))
    assert out.root.fields.masked is True
    assert out.root.fields.keys is None


def test_keyboard_result_version_1_is_still_empty():
    validate_script_action_result({
        "format": "screenplan.action-result", "version": 1,
        "action": "keyboardAction", "action_group": 3, "script_counter": 4, "fields": {},
    })


def test_script_versions_example():
    out = validate_script_versions(_load("script-versions.example.json"))
    assert out.device.sim is False


def test_script_versions_without_a_device():
    data = _load("script-versions.example.json")
    del data["device"]
    validate_script_versions(data)
    data["device"] = None
    validate_script_versions(data)


def test_ui_graph_examples():
    assert validate_ui_graph_run(_load("ui-graph-run.example.json")).events[1].input.kind.value == "click"
    assert validate_ui_graph(_load("ui-graph.example.json")).app.key == "examplegame"


# ---- device slots (interface version 23) ----

def test_device_slot_models():
    from screenplan_contracts import ActionTarget, DeviceSlotEntry, SlotName, ScriptProps
    for t in ["device0", "phone1", "host", "none", "", "python", "adb"]:
        ActionTarget.model_validate(t)
    for bad in ["phone", "tv0", "Phone0"]:
        with pytest.raises(Exception):
            ActionTarget.model_validate(bad)
    assert DeviceSlotEntry.model_validate({"slot": "phone0", "description": "d"}).slot.root == "phone0"
    with pytest.raises(Exception):
        SlotName.model_validate("host")
    props = ScriptProps.model_validate({
        "targetSystem": "desktop0", "width": 1, "height": 1, "scriptMode": "prod",
        "deploymentToLibrary": False, "devices": [{"slot": "desktop0"}, {"slot": "phone0"}],
    })
    assert [d.slot.root for d in props.devices] == ["desktop0", "phone0"]


def test_device_slot_schema_validation():
    validate_script_props({"targetSystem": "desktop0", "width": 1, "height": 1, "scriptMode": "prod",
                           "deploymentToLibrary": False, "devices": [{"slot": "tablet0"}]})
    with pytest.raises(ContractValidationError):
        validate_script_props({"targetSystem": "desktop0", "width": 1, "height": 1, "scriptMode": "prod",
                               "deploymentToLibrary": False, "devices": [{"slot": "host"}]})


def test_run_result_examples():
    from screenplan_contracts import validate_run_result
    for name in ("run-result.example.json", "run-result-failed.example.json"):
        assert validate_run_result(_load(name))["version"] == 1


def test_run_result_rejects_an_unknown_status():
    from screenplan_contracts import validate_run_result
    bad = dict(_load("run-result.example.json"), status="maybe")
    with pytest.raises(ContractValidationError):
        validate_run_result(bad)


def test_plugin_list_example():
    from screenplan_contracts import validate_plugin_list
    listing = validate_plugin_list(_load("plugin-list.example.json"))
    allowed = [p for p in listing["plugins"] if p["allowed"]]
    assert allowed[0]["schema"]["required"] == ["url"]


def test_plugin_action_result_example():
    out = validate_script_action_result(_load("script-action-result-plugin.example.json"))
    assert out.root.action == "pluginAction"
    assert out.root.fields.plugin == "httpRequest"
    assert out.root.fields.status.value == "success"


def test_plugin_action_result_rejects_an_unknown_status():
    data = _load("script-action-result-plugin.example.json")
    data["fields"]["status"] = "ok"
    with pytest.raises(ContractValidationError):
        validate_script_action_result(data)


def _action(action_data):
    return {
        "actionName": "pluginAction", "actionGroup": 3, "actionVersion": 1, "actionVersionCode": "",
        "actionLabel": "", "actionRowRowIndex": 0, "actionRowActionIndex": 0, "visualizerRowIndex": 0,
        "visualizerActionIndex": 0, "childGroups": [], "parentGroups": [], "actionData": action_data,
    }


def test_plugin_action():
    from screenplan_contracts import validate_script_action
    out = validate_script_action(_action({
        "targetSystem": "none", "plugin": "httpRequest", "params": {"url": "https://example.com"},
        "outputVarName": "response"}))
    assert out.action_name.value == "pluginAction"
    with pytest.raises(ContractValidationError):
        validate_script_action(_action({"targetSystem": "none", "plugin": "not a name"}))


def test_run_result_plugin_unavailable():
    from screenplan_contracts import validate_run_result
    data = _load("run-result-failed.example.json")
    data = dict(data, status="error", exitCode=2,
                error={"code": "PLUGIN_UNAVAILABLE", "message": "plugin 'httpRequest' is not installed", "action": None})
    validate_run_result(data)
