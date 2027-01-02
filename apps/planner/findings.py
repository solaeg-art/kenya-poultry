"""komy's findings after a harm report, the "figure since corrected" notice and
the finding step (TASK-064, FR-014, ADR-012 (3b), ADR-007 (3a), design flows 9
and 13).

A finding is its own platform record: no table value found wrong, or table
versions found wrong. It ends no pause, and a version once named stays found
wrong. A shown plan whose recorded versions include a named one carries the
notice, and a step 1 one cannot be confirmed.

The finding step withdraws a Confirm kept during a harm pause when the plan's
step 1 used a named version and step 2 is not made: the ledger marks the kept
set-asides "held until resume" and "withdrawn", then the plan row clears the
confirm choice. It can be run any number of times; it runs when a finding is
recorded and in the planner's hourly job. Nothing here names a plan or a farmer
in a record, a page or a log line.
"""
import csv
import logging

from django.db import Error as DatabaseFailure
from django.db import ProgrammingError, transaction

from apps.core import clock
from apps.planner import comparison, harm, materials, money_tables, fit_tables, tables
from apps.planner.models import HarmFinding

log = logging.getLogger(__name__)

# PostgreSQL's "undefined table".
_NO_TABLE = "42P01"


def _key(version):
    return version.get("table"), version.get("version"), version.get("fingerprint")


def named():
    """The (table, version, fingerprint) of every version any finding named.

    A platform database still at an older migration has no findings table, so
    none was recorded there (TASK-023's upgrade run): only that one error is
    read so."""
    try:
        with transaction.atomic(using="default"):     # a failed read leaves the caller's transaction usable
            rows = list(HarmFinding.objects.values_list("versions", flat=True))
    except ProgrammingError as error:
        if getattr(error.__cause__, "sqlstate", None) != _NO_TABLE:
            raise
        return set()
    return {_key(version) for versions in rows for version in versions}


def noticed(tables_used):
    """Does a plan with these recorded versions carry the notice?"""
    wrong = named()
    return bool(wrong) and any(_key(version) in wrong for version in tables_used or [])


def table_dirs():
    """The directories of every table file the planner loads."""
    return [module.TABLE_DIR for module in (fit_tables, money_tables, materials, comparison)]


def _table_paths():
    for directory in table_dirs():
        for path in sorted(directory.glob("*.csv")):
            if not path.name.endswith((".sources.csv", ".approval.csv")):
                yield path


def loaded_files():
    """(path, parsed table) of every table file the planner loads. A file that
    cannot be read or parsed raises, so no resume step ever passes over it."""
    for path in _table_paths():
        yield path, tables.parse(path.read_bytes())


def _version_line(path):
    """The version a file's version line gives, or None if that cannot be read."""
    try:
        text = path.read_bytes().decode("utf-8", errors="replace")
        lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        meta, values = list(csv.reader(lines[:2]))
        version = values[1] if meta == ["table", "version", "checked"] else ""
    except Exception:  # noqa: BLE001 - any file that does not read so has no known version
        return None
    return None if "\ufffd" in version else version or None


def readable_files():
    """For komy's page and a press: (`loaded_files` of the files that can be
    read and parsed, [(table name by the file's name, version or None)] of those
    that cannot). Never what a resume step works from."""
    readable, unreadable = [], []
    for path in _table_paths():
        try:
            readable.append((path, tables.parse(path.read_bytes())))
        except Exception:  # noqa: BLE001 - whatever stops the read or the parse
            unreadable.append((path.stem, _version_line(path)))
    return readable, unreadable


def _loaded_versions():
    """The versions of every table file that can be read: what the finding
    form offers and a finding may name. No resume step reads this."""
    return [(table.name, table.version, table.fingerprint) for _, table in readable_files()[0]]


def known_versions():
    """What a finding may name: the versions loaded now or recorded on plans, as
    (table, version, fingerprint), sorted. A planner database that cannot be
    read leaves the loaded ones."""
    # plans reads claude_money, which reads this module
    from apps.planner import plans

    found = set(_loaded_versions())
    try:
        found.update(_key(version) for version in plans.recorded_versions())
    except DatabaseFailure:
        log.warning("the versions recorded on plans could not be read")
    return sorted(found)


def record(versions):
    """Record a finding: `versions` is the list of (table, version, fingerprint)
    found wrong, empty for "no table value found wrong". Written under the money
    month-row lock, so a Confirm, an admission and a finding never pass each
    other; only while a harm pause is open or resuming. Then the finding step
    runs; if it cannot finish, the hourly job takes it up again."""
    from apps.planner import claude_money

    if set(versions) - set(known_versions()):
        raise ValueError("Unknown table version. Nothing is recorded.")
    with transaction.atomic(using="default"):
        claude_money._lock_month(clock.now())
        if not harm.paused():
            raise ValueError("A finding can be recorded only while a harm pause is open. Nothing is recorded.")
        HarmFinding.objects.create(
            at=clock.now(),
            versions=[{"table": t, "version": v, "fingerprint": f} for t, v, f in sorted(set(versions))])
    try:
        run_step()
    except Exception:  # noqa: BLE001 - the finding is recorded; the hourly job retries the step
        log.exception("the finding step could not finish")


def rows_if_table(queryset):
    """The rows, or none for a platform database still at an older migration
    that has no such table yet: only that one error is read so."""
    try:
        with transaction.atomic(using="default"):     # a failed read leaves the caller's transaction usable
            return list(queryset)
    except ProgrammingError as error:
        if getattr(error.__cause__, "sqlstate", None) != _NO_TABLE:
            raise
        return []


def history():
    """Every finding, newest first: (time, [(table, version, fingerprint)])."""
    return [(row.at, [_key(version) for version in row.versions])
            for row in rows_if_table(HarmFinding.objects.order_by("-id"))]


def _in_scope(states):
    """The plan rows the finding step still has to handle among `states`."""
    from apps.planner import claude_money, plans

    wrong = named()
    if not wrong:
        return []
    refs = claude_money.kept_in_pause_refs()
    if not refs:
        return []
    return [pk for pk, used in plans.withdrawal_candidates(refs, states)
            if any(_key(version) in wrong for version in used or [])]


def run_step():
    """Withdraw every kept Confirm in scope. Returns how many this run did."""
    from apps.planner import plans
    from apps.planner.models import Plan

    return sum(plans.withdraw_confirm(pk) for pk in _in_scope([Plan.STATE_PRELIMINARY]))


def finished():
    """Has the finding step handled every plan in scope? A plan whose step 2
    attempt is running is not handled; an unreadable planner database means not
    finished."""
    from apps.planner.models import Plan

    try:
        return not _in_scope([Plan.STATE_PRELIMINARY, Plan.STATE_CONFIRMING])
    except DatabaseFailure:
        return False
