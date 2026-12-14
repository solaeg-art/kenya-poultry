"""TASK-031: build the combined SLICE-010 reading table from the final-head wording files.
Run from the repository root: python3 docs/evidence/TASK-031/make_reading_table.py OUT.md
Read-only on the repository (git show and the two wording files); made-up wording only."""
import json
import subprocess
import sys

BASE = "4aedfda"
FILES = ("apps/planner/wording.json", "apps/planner/step2_wording.json")


def git(*args):
    return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()


def entries(path, rev=None):
    raw = git("show", f"{rev}:{path}") if rev else open(path, encoding="utf-8").read()
    return json.loads(raw)["entries"]


# the task that first added each key = the first commit (oldest first) after Base-sha that holds it
TASK_OF_COMMIT = {"0825615": "TASK-025", "b178037": "TASK-025", "2b19c8b": "TASK-025", "402c9c7": "TASK-026",
                  "1676412": "TASK-027", "f89bf1d": "TASK-027", "38728d4": "TASK-028", "d1bd67c": "TASK-028",
                  "5326843": "TASK-029", "2c18fd5": "TASK-030"}
ORDER = ["TASK-025", "TASK-026", "TASK-027", "TASK-028", "TASK-029", "TASK-030"]
commits = git("log", "--reverse", "--format=%h", f"{BASE}..HEAD", "--", *FILES).split()
unknown = [c for c in commits if c not in TASK_OF_COMMIT]
if unknown:
    sys.exit(f"commits not mapped to a task: {unknown}")
first = {}
for c in commits:
    for path in FILES:
        try:
            keys = entries(path, c)
        except subprocess.CalledProcessError:
            continue
        for k in keys:
            first.setdefault((path, k), TASK_OF_COMMIT[c])

rows, removed, changed = [], [], []
for path in FILES:
    cur = entries(path)
    try:
        old = entries(path, BASE)
    except subprocess.CalledProcessError:
        old = {}
    removed += [k for k in old if k not in cur]
    changed += [k for k in old if k in cur and old[k] != cur[k]]
    for k, v in cur.items():
        if k not in old:
            rows.append((first[(path, k)], path, k, v["en"], v["sw"]))
counts = {t: sum(1 for r in rows if r[0] == t) for t in ORDER}
total = len(rows)
cell = lambda s: s.replace("|", "\\|").replace("\n", " ")  # noqa: E731

out = ["# SLICE-010 reading table (every new English and Swahili line, TASK-025 to TASK-030)", "",
       f"Generated from the final-head wording files ({', '.join(FILES)}) against Base-sha {BASE}, so it shows",
       "what ships, not an older copy. Every Swahili value is made up and unchecked until komy (or a Swahili",
       "speaker komy trusts) has read it. Slots like {n} are filled by the planner from its tables.",
       "The last two columns are for komy: mark each line natural and the same, or wrong, with the date.", "",
       "## Completeness check", "",
       f"- New lines in the final-head files not in Base-sha: **{total}** "
       f"(`wording.json` {sum(1 for r in rows if r[1] == FILES[0])}, `step2_wording.json` "
       f"{sum(1 for r in rows if r[1] == FILES[1])}).",
       "- By task: " + ", ".join(f"{t} {counts[t]}" for t in ORDER) + f" (sum {sum(counts.values())}).",
       f"- Removed since Base-sha: {', '.join('`' + k + '`' for k in removed) or 'none'} (replaced by the two "
       "`choice_none_*` lines of TASK-026). Changed in place: " + (", ".join(changed) or "none (0)") + ".",
       "- Every new key appears below exactly once, with both languages non-empty: "
       + ("yes" if len({(r[1], r[2]) for r in rows}) == total and all(r[3].strip() and r[4].strip() for r in rows)
          else "NO"),
       "- TASK-025's lines are marked read: komy read them on 2026-12-13 (T-045 AC7); they are listed so the "
       "table is whole.", ""]
n = 0
for t in ORDER:
    mark = " (already read by komy on 2026-12-13)" if t == "TASK-025" else ""
    out += [f"## {t}: {counts[t]} lines{mark}", "", "| # | Key | English | Swahili | Natural and the same? | Date |",
            "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        if r[0] == t:
            n += 1
            tick = "read 2026-12-13" if t == "TASK-025" else ""
            out.append(f"| {n} | `{r[2]}` | {cell(r[3])} | {cell(r[4])} | {tick} | {'2026-12-13' if tick else ''} |")
    out.append("")
assert n == total
out += ["## For the one SLICE-010 sitting: inspections still open (komy's own record)", "",
        "- TASK-026 to TASK-030 AC7: this table, the one Swahili reading (TASK-025's 18 lines already read).",
        "- TASK-028 AC2: the product owner reads the roadmap samples. TASK-028 AC4: komy reads the extra-answer roadmap summary.",
        "- TASK-029 AC4: komy inspects a printed drawing in each language (mixed and far-too-small fixtures). "
        "TASK-029 AC5 (the removed and changed test inventory) is folded into TASK-031 AC1: komy, as architect, inspects the inventory in `docs/evidence/TASK-031-evidence.md`.",
        "- TASK-031 AC7: komy, as data-owner, inspects the settings by name (no AI key value anywhere) and that the fixtures are made up.",
        "", "## For the sitting: komy's end-list items (from the standing-approval file)", "",
        "- TASK-026: \"up to about KES N more\" stays without month or flag.",
        "- TASK-027: the materials table is new, made up and unchecked (item rules shown for later inspection); \"first birds\" is its own line outside the setup total; no timber posts (post spacing is forbidden, BR-003); equipment stays a cost line.",
        "- TASK-028: the comparison table is new and made up; house rent ships with no source (the page says no reliable figure was found); land lease is made up.",
        "  - The shipped roadmap line `roadmap.roadmap_few_home_chickens.a` says \"what his day is like\" (English). komy to say whether to make it neutral (\"what their day is like\") in a later task. The wording is not changed here.",
        "- TASK-029: with no published eave height the drawing dashes the roof, mesh walls, gable and everything at or above the eave line, shows no eave size and marks it not to scale; the wide 9 m \"no eave height\" test drawing looks flat and open at one end (check when inspecting the printed drawings).",
        "- TASK-030: the delete button also shows on the \"Open for help\" view; if deleting fails the farmer sees the busy message and the plan is never reported deleted; \"What we keep\" says it keeps \"your answers, with the budget you typed, and your plan and its drawing\" without listing each answer or the budget figure (komy to say whether that is enough); the privacy contact line stays the unapproved placeholder (SLICE-015 and SLICE-016 settle it).",
        "- Anything the lead decided under standing approval point 3 is on that file's end list.", ""]
open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
print(total, counts, removed, changed)
