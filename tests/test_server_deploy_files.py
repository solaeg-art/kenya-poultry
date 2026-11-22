"""Files for a hosted test copy on one rented server (deploy/server): the
secrets setup.sh writes never reach git or the app image, the database roles
match the ones the build uses, the scripts are valid bash, setup refuses to
run twice, and the stack runs the hosted staging settings. Static checks
only; the stack itself was run end to end with Docker when it was written.
Made-up data only."""
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "deploy" / "server"


def test_secrets_files_are_kept_out_of_git_and_out_of_the_image():
    dockerignore = (ROOT / ".dockerignore").read_text().split()
    assert "deploy/server/.env" in dockerignore and "deploy/server/app.env" in dockerignore
    for name in (".env", "app.env"):
        path = f"deploy/server/{name}"
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0, path


def test_database_roles_match_the_build_plus_web_and_worker():
    created = set(re.findall(r"CREATE ROLE (\w+)", (SERVER / "initdb" / "01-roles.sh").read_text()))
    in_build = set(re.findall(r"CREATE ROLE (\w+)", (ROOT / ".github" / "workflows" / "check.yml").read_text()))
    assert created == in_build | {"nakuru_web", "nakuru_worker"}
    sql = (SERVER / "initdb" / "01-roles.sh").read_text()
    assert "CREATE ROLE nakuru_web LOGIN PASSWORD :'web_pw' IN ROLE nakuru_app;" in sql
    assert "CREATE ROLE nakuru_worker LOGIN PASSWORD :'worker_pw' IN ROLE nakuru_app, nakuru_retention;" in sql
    assert "PASSWORD '" not in sql  # no password written into the file


def test_scripts_are_valid_bash():
    for name in ("setup.sh", "update.sh", "initdb/01-roles.sh"):
        proc = subprocess.run(["bash", "-n", str(SERVER / name)], capture_output=True, text=True)
        assert proc.returncode == 0, (name, proc.stderr)


def test_setup_refuses_to_run_twice(tmp_path):
    copy = tmp_path / "server"
    copy.mkdir()
    (copy / "setup.sh").write_text((SERVER / "setup.sh").read_text())
    (copy / ".env").write_text("# existing\n")
    proc = subprocess.run(["bash", str(copy / "setup.sh")], capture_output=True, text=True,
                          env={**os.environ, "SKIP_SYSTEM": "1"})
    assert proc.returncode == 1 and "already set up" in proc.stdout
    assert (copy / ".env").read_text() == "# existing\n"


def test_stack_runs_hosted_staging_with_its_own_processes():
    text = (SERVER / "compose.yaml").read_text()
    services = re.findall(r"^  (\w+):$", text.split("\nservices:\n", 1)[1].split("\nvolumes:\n", 1)[0], re.M)
    assert services == ["db", "web", "worker", "caddy"]
    assert "image: postgres:16" in text
    assert text.count("ports:") == 1 and '- "80:80"' in text and '- "443:443"' in text  # only Caddy faces the internet
    assert re.search(r"web:\n    <<: \*app\n    environment:\n      NAKURU_PROCESS: web\n", text)
    assert re.search(r"worker:\n    <<: \*app\n    environment:\n      NAKURU_PROCESS: worker\n"
                     r'    command: \["python", "manage.py", "worker"\]', text)
    setup = (SERVER / "setup.sh").read_text()
    assert "DJANGO_SETTINGS_MODULE=config.settings.hosted_staging" in setup
    assert "NAKURU_DB_HOST=db" in setup
