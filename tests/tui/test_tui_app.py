# tests/tui/test_tui_app.py

import pytest
from unittest.mock import patch, AsyncMock  # <-- CHANGE: Import AsyncMock

from textual.widgets import TabbedContent, ProgressBar, Log, Static

from apps.tui.app import TrainingApp
from apps.tui.ui.messages import MetricUpdate, MetricUpdatePayload
from apps.tui.tabs.live_session_tab import LiveSessionTab
from apps.tui.tabs.workspace_tab import WorkspaceTab
from apps.tui.widgets.kpi_panel import KPIWidget
from apps.tui.widgets.metrics_plot import MetricsPlot

pytestmark = pytest.mark.asyncio

async def test_app_smoke_screen():
    app = TrainingApp()
    async with app.run_test() as pilot:
        assert isinstance(app, TrainingApp)
        assert app.is_running
        await pilot.pause()

async def test_game_selection_flow():
    app = TrainingApp()
    async with app.run_test() as pilot:
        await app.start_game_ui("snake")
        await pilot.pause()
        tabs = app.query_one(TabbedContent)
        assert tabs.active == "run_setup_tab"
        with pytest.raises(Exception):
            app.query_one("#game_selection_tab")

async def test_metric_update_message_handling():
    app = TrainingApp()
    async with app.run_test() as pilot:
        await app.start_game_ui("snake")
        await pilot.pause()

        monitor_tab = app.query_one(LiveSessionTab)
        monitor_tab.set_active(True, is_marl=False)
        await pilot.pause()

        sample_metrics = {
            "episode_current": 50, "episode_total": 2000,
            "score": 18.0, "avg_score_100": 14.75,
            "max_score_run": 25.0, "avg_loss_100": 0.1234, "epsilon": 0.55,
            "eta_str": "1h 23m 45s",
            "steps_current": 120, "formatted_log_line": "fake log line",
            "termination_reason": "collision", "avg_steps_100": 110.5,
            "max_steps_run": 200
        }
        payload = MetricUpdatePayload(**sample_metrics)
        app.post_message(MetricUpdate(payload=payload))
        await pilot.pause()

        avg_score_kpi = app.query_one("#kpi-avg-score", KPIWidget)
        max_score_kpi = app.query_one("#kpi-best-score-run", KPIWidget)

        assert "14.75" in avg_score_kpi.query_one(".kpi-value").render().plain
        assert "25" in max_score_kpi.query_one(".kpi-value").render().plain

        progress_bar = app.query_one(ProgressBar)
        assert progress_bar.progress == 50
        assert progress_bar.total == 2000
        metrics_plot = app.query_one(MetricsPlot)
        assert metrics_plot._x_axis_data[-1] == 50

async def test_workspace_action_flow():
    app = TrainingApp()
    async with app.run_test() as pilot:
        await app.start_game_ui("snake")
        await pilot.pause()

        app.query_one(TabbedContent).active = "workspace_tab"
        await pilot.pause()

        # --- FIX: Use AsyncMock for mocking async methods ---
        with patch("tui_app.services.workspace_service.WorkspaceService._run_workspace_action_worker", new_callable=AsyncMock) as mock_service_method:
            await pilot.click("#sync_runs_btn")
            await pilot.pause()
            # Assert that the async mock was called.
            mock_service_method.assert_called_once()
        # --- END FIX ---
