"""Test session configuration.

Container-agnostic conftest — imports only modules available in the
current container (capture / memory / web).  Each conftest fixture
gracefully skips modules that are not present by catching ImportError.
"""
from __future__ import annotations

import os
import shutil
import tempfile

import pytest


def _try_import(name: str):
    """Attempt an import, return the module or None."""
    try:
        return __import__(name, fromlist=[""])
    except ImportError:
        return None


@pytest.fixture(autouse=True, scope="session")
def _set_data_dir():
    tmpdir = tempfile.mkdtemp(prefix="see-screen-test-")
    os.environ["DATA_DIR"] = tmpdir
    # Eager-import web config so module-level settings singleton is initialized
    # with the session DATA_DIR before any test monkeypatches the env.
    _web_config = _try_import("web.src.config")
    yield tmpdir
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture(autouse=True)
def _reset_db_singletons():
    """Reset per-test any module-level DB connection singletons.

    Gracefully handles containers that only have a subset of modules
    (capture / memory / web). Imports that fail are silently skipped.
    """
    memory_main = _try_import("memory.src.main")
    web_db = _try_import("web.src.db")
    harness_mod = _try_import("shared.harness.harness")

    # Reset singleton connections
    if web_db is not None:
        web_db._conn = None
    if harness_mod is not None:
        harness_mod._llm_harness = None

    yield

    if web_db is not None:
        web_db._conn = None
    if harness_mod is not None:
        harness_mod._llm_harness = None
    if memory_main is not None and hasattr(memory_main, "_stop_workers"):
        memory_main._stop_workers()
        import time as _time
        _time.sleep(0.05)
        try:
            while True:
                memory_main._analysis_queue.get_nowait()
        except memory_main.queue.Empty:
            pass
        if hasattr(memory_main, "_analysis_event_processed"):
            memory_main._analysis_event_processed.clear()
