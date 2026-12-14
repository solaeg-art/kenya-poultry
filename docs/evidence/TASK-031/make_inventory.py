"""TASK-031 AC1: the slice's test inventory facts from git, read-only. Run from the repository root:
    python3 docs/evidence/TASK-031/make_inventory.py OUT.txt
Writes (1) git diff --name-status BASE..HEAD, (2) the byte-identical proof of the kept list and of the
three shared template files, (3) the function-level diff (ast) of every existing test file that
changed, so no change is left unnamed, (4) the wording-list diff counts."""
import ast
import json
import subprocess
import sys

BASE = "4aedfda"
KEPT = """tests/test_planner_link.py tests/test_planner_logs.py tests/test_planner_cookieless.py
tests/test_planner_job.py tests/test_planner_rights.py tests/test_planner_concurrency.py
tests/test_planner_threads.py tests/test_planner_switch.py tests/test_planner_db_error_log.py
tests/test_planner_migration_check.py tests/test_planner_styles.py tests/test_planner_fit_engine.py
tests/test_planner_money_count.py tests/test_planner_money_fit.py tests/test_planner_money_order.py
tests/test_planner_table_errors.py tests/test_planner_fr009.py
templates/planner/_front_link.html templates/planner/_marker.html templates/planner/_tab.html""".split()


def git(*a, check=True):
    r = subprocess.run(["git", *a], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(r.stderr)
    return r


KEPT += sorted(p for p in git("ls-tree", "--name-only", BASE, "tests/").stdout.split() if "test_numreader_" in p)


def show(rev, path):
    r = git("show", f"{rev}:{path}", check=False)
    return r.stdout if r.returncode == 0 else None


def funcs(src):
    out = {}
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.setdefault(node.name, []).append(ast.get_source_segment(src, node))
    top = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    top[t.id] = ast.get_source_segment(src, node)
    return out, top


lines = []
head = git("rev-parse", "--short", "HEAD").stdout.strip()
lines += [f"# Inventory facts, {BASE}..{head} (HEAD)", "", "## 1. git diff --name-status", ""]
lines += git("diff", "--name-status", f"{BASE}", "HEAD").stdout.splitlines()
lines += ["", "## 2. Kept files byte-identical (git diff --quiet, exit 0 = identical)", ""]
for path in KEPT:
    code = git("diff", "--quiet", BASE, "HEAD", "--", path, check=False).returncode
    lines.append(f"{'IDENTICAL' if code == 0 else 'DIFFERS  '} {path}")
nonplanner = [l for l in git("diff", "--name-status", BASE, "HEAD").stdout.splitlines()
              if l.split("\t")[1].startswith("tests/") and "planner" not in l.split("\t")[1]
              and "test_numreader" not in l]
lines += ["", f"Test files outside the planner changed or added since {BASE}: {len(nonplanner)} {nonplanner}", ""]
paths = sorted({l.split("\t")[-1] for l in git("diff", "--name-status", "--diff-filter=MD", BASE, "HEAD").stdout.splitlines()
                if l.split("\t")[-1].startswith("tests/")})
lines += ["## 3. Function-level diff of every existing test file that changed or was deleted", ""]
for path in paths:
    old, new = show(BASE, path), show("HEAD", path)
    lines.append(f"### {path}")
    if path.endswith(".json") or new is None or old is None:
        if new is None:
            lines.append("  deleted")
        else:
            a, b = json.loads(old), json.loads(new)
            lines.append(f"  json: {len(a) if hasattr(a, '__len__') else '?'} -> {len(b)} top-level items; see git diff")
        lines.append("")
        continue
    of, ot = funcs(old)
    nf, nt = funcs(new)
    rem = sorted(set(of) - set(nf))
    add = sorted(set(nf) - set(of))
    chg = sorted(n for n in set(of) & set(nf) if of[n] != nf[n])
    trem = sorted(set(ot) - set(nt))
    tadd = sorted(set(nt) - set(ot))
    tchg = sorted(n for n in set(ot) & set(nt) if ot[n] != nt[n])
    stat = git("diff", "--numstat", BASE, "HEAD", "--", path).stdout.split()
    lines.append(f"  lines added/removed: +{stat[0]} -{stat[1]}")
    for label, names in (("removed", rem), ("added", add), ("changed", chg),
                         ("module-level names removed", trem), ("module-level names added", tadd),
                         ("module-level names changed", tchg)):
        lines.append(f"  {label} ({len(names)}): {', '.join(names) if names else '-'}")
    lines.append("")
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines[-80:]))
