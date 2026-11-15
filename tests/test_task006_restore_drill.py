"""TASK-006 AC5 (VER-101): the timed restore drill on a staging copy runs
end to end and every check passes. It runs as a separate process on
throwaway *_drill databases with the staging settings."""
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings

ROOT = Path(settings.BASE_DIR)


def test_ac5_restore_drill_passes(tmp_path):
    record = tmp_path / "restore-drill.md"
    env = {
        **os.environ,
        "NAKURU_PROCESS": "owner",
        "NAKURU_DB_NAME": "nakuru_drill",
        "NAKURU_LEDGER_DB": "nakuru_drill_ledger",
        "NAKURU_LEDGER_COPY_DB": "nakuru_drill_ledger_copy",
        "NAKURU_EMAIL_DIR": str(tmp_path / "mail"),
        "DJANGO_SETTINGS_MODULE": "config.settings.staging",
    }
    proc = subprocess.run([sys.executable, "manage.py", "restore_drill", "--record", str(record)], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=900)
    assert proc.returncode == 0, proc.stdout[-4000:] + proc.stderr[-4000:]
    text = record.read_text(encoding="utf-8")
    assert "Overall: pass" in text and "| FAIL |" not in text
