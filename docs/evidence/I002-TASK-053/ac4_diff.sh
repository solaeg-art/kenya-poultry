#!/bin/sh
# I-002 TASK-053 AC4: the slice-wide diff against the packet's Base-sha. Run from the repository root with
# new files marked (`git add -N .`, then `git reset`), so that they appear in the lists.
B=e9ba68db22d30f3dc37f810c0cd66e1b08e8ebfc
run() { echo; echo "\$ $*"; "$@"; }
echo "Base-sha $B; head $(git rev-parse HEAD) plus this task's uncommitted files"
run git diff --numstat $B -- apps/core/jobs.py config/settings/base.py apps/ops/inventory.py
echo; echo "Changed paths outside apps/planner/, templates/planner/, tests/ and docs/evidence/:"
git diff --name-status $B -- . ':!apps/planner' ':!templates/planner' ':!tests' ':!docs/evidence'
run git diff --name-status $B -- deploy .github requirements.txt pyproject.toml Dockerfile docs/runbooks
run git diff --name-status $B -- apps/planner/check.py apps/planner/lists apps/planner/client.py apps/planner/money_count.py templates/planner/_front_link.html templates/planner/_marker.html templates/planner/_tab.html
run git diff --numstat $B -- apps/planner/wording.json
run git diff --name-status $B -- apps/planner/migrations
echo; echo "Evidence files present at Base-sha that were changed or removed:"
git diff --diff-filter=MDRT --name-status $B -- docs/evidence
echo; echo "Existing test files changed or removed (added, removed lines):"
git diff --diff-filter=MDRT --numstat $B -- tests
run git diff --diff-filter=MDRT -U0 $B -- tests
