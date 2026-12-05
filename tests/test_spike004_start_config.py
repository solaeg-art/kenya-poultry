"""T-013 spike tests: the spike-only start configuration is selected only by
the switch and is never picked up by gunicorn by itself (readiness-002), and
it selects a worker that is the normal threaded worker with the waiting
address in front."""
from pathlib import Path

import pytest
from gunicorn.config import get_default_config_file
from gunicorn.workers.gthread import ThreadWorker

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "spike004" / "gunicorn_spike.py"

SWITCH_WITH_SECRET = (
    "--threads 8 --timeout 120 --config spike004/gunicorn_spike.py "
    "--env SPIKE004_SECRET=" + "ab" * 16
)


def load_config_file():
    namespace = {}
    exec(compile(CONFIG.read_text(), str(CONFIG), "exec"), namespace)
    return namespace


def test_gunicorn_does_not_pick_the_spike_configuration_up_by_itself():
    # gunicorn auto-loads only a file named gunicorn.conf.py from its working
    # folder; the spike configuration has another name in another folder, and
    # nothing with that name sits at the repository root.
    assert CONFIG.name != "gunicorn.conf.py"
    assert CONFIG.parent.name == "spike004"
    assert get_default_config_file() is None


def test_the_switch_selects_the_spike_worker(monkeypatch):
    monkeypatch.setenv("GUNICORN_CMD_ARGS", SWITCH_WITH_SECRET)
    namespace = load_config_file()
    assert namespace["worker_class"] == "spike004.worker.Spike004ThreadWorker"
    from spike004.worker import Spike004ThreadWorker

    assert issubclass(Spike004ThreadWorker, ThreadWorker)


def test_the_switch_must_carry_a_secret_of_at_least_128_bits(monkeypatch):
    monkeypatch.setenv(
        "GUNICORN_CMD_ARGS",
        "--threads 8 --timeout 120 --config spike004/gunicorn_spike.py",
    )
    with pytest.raises(RuntimeError):
        load_config_file()
    monkeypatch.setenv(
        "GUNICORN_CMD_ARGS",
        "--threads 8 --timeout 120 --config spike004/gunicorn_spike.py "
        "--env SPIKE004_SECRET=too-short",
    )
    with pytest.raises(RuntimeError):
        load_config_file()
