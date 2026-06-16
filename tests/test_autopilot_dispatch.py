"""Autopilot one-gate dispatch + guardrails. Isolated db + mocked training_manager:
no live LLM, no :61115, no real runs (s14, ROADMAP 0.6). Sync via asyncio.run so the
lane needs no pytest-asyncio plugin (s2 scar: plugin-absent -> async tests inert)."""
import asyncio
from unittest.mock import MagicMock
import pytest
import apps.rldeck.api.services.autopilot_manager as apm
import src.utils.metadata_manager as mmmod
from apps.rldeck.api.services.autopilot_manager import AutopilotManager


@pytest.fixture
def manager(store):
    tm = MagicMock()
    tm.get_status.return_value = {
        "status": "stopped", "pid": None, "active_run": None, "preset_name": None,
    }
    tm.is_running.return_value = False
    m = AutopilotManager(tm)
    m._guardrails["require_confirmation_for_delete"] = True  # deterministic, ignore ui_config
    return m


def test_gate_routes_known_read_tool(manager):
    out = asyncio.run(manager.execute_tool("context_manifest", {}))
    assert "items" in out and isinstance(out["items"], list)


def test_gate_rejects_unknown_tool(manager):
    out = asyncio.run(manager.execute_tool("does_not_exist", {}))
    assert out == {"error": "Unknown tool: does_not_exist"}


def test_tool_rejects_missing_required_args(manager):
    out = asyncio.run(manager.execute_tool("update_live_hyperparameter", {}))
    assert "error" in out


def test_delete_run_pauses_for_confirmation(manager):
    out = asyncio.run(manager.execute_tool("delete_run", {"run_id": "r1"}))
    assert out.get("requires_confirmation") is True
    assert out.get("action") == "delete_run"
    assert manager.get_pending_confirmation() is not None  # staged, nothing executed


def test_confirmed_delete_calls_delete_training_run(manager, monkeypatch):
    """Regression guard for the mm.delete_run -> delete_training_run fix: the
    confirmed path must call the method that EXISTS on MetadataManager."""
    calls = []

    class FakeMM:
        def delete_training_run(self, run_id):
            calls.append(run_id)

    monkeypatch.setattr(mmmod, "MetadataManager", FakeMM)
    monkeypatch.setattr(apm, "_find_output_dir", lambda rid: None)  # no fs touch
    asyncio.run(manager.execute_tool("delete_run", {"run_id": "r1"}))   # stage pending
    out = asyncio.run(manager.execute_confirmed_action("delete_run", confirmed=True))
    assert out.get("ok") is True and out.get("deleted") == "r1"
    assert calls == ["r1"]
