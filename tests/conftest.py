"""Shared fixtures. The isolated-store fixture is the spine of the suite:
state-mutating tests NEVER touch the live autopilot_store.db (s14 ghost scar)."""
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Throwaway autopilot store. store_db.db_path() reads RLDECK_PROJECT_ROOT
    at call time, so pointing it here gives each test a fresh schema; connect()
    runs _migrate on first open."""
    monkeypatch.setenv("RLDECK_PROJECT_ROOT", str(tmp_path))
    (tmp_path / "data" / "db").mkdir(parents=True, exist_ok=True)
    from apps.rldeck.api.services.autopilot.store import store_db
    store_db.connect().close()  # force schema build against the isolated path
    return tmp_path
