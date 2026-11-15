"""Staging ledger stand-in (packet, "Spikes and staging stand-ins").

A separate PostgreSQL database outside the application database, with a
second database as the copy. Minimum contract it honours:
(1) append-only: the application's credential may only call the append
    function and read; UPDATE, DELETE and TRUNCATE are refused by triggers
    and by grants;
(2) gap-free sequence numbers in strictly increasing order, assigned by the
    store under a lock on a single counter row;
(3) an append returns only after the entry is committed, so a confirmed
    entry survives a restart;
(4) entries can be read in sequence order from any sequence number;
(5) each entry holds an entry id, action, the internal ids it acts on, time
    and an optional payload without identity;
(6) the second database is filled from the first, and a sequence check over
    it detects a missing number;
(7) a test can make it unreachable (make_unreachable()).
"""
import json

import psycopg
from django.conf import settings

from apps.core import clock
from apps.ledger.adapter import Entry, Ledger, LedgerUnavailable, new_entry_id

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ledger_counter (id int PRIMARY KEY CHECK (id = 1), last_seq bigint NOT NULL);
INSERT INTO ledger_counter VALUES (1, 0) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS ledger_entry (
    seq bigint PRIMARY KEY,
    entry_id uuid NOT NULL UNIQUE,
    action text NOT NULL,
    ids jsonb NOT NULL,
    at timestamptz NOT NULL,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE OR REPLACE FUNCTION ledger_refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'ledger entries are append-only'; END $$;
DROP TRIGGER IF EXISTS ledger_no_update ON ledger_entry;
CREATE TRIGGER ledger_no_update BEFORE UPDATE OR DELETE ON ledger_entry FOR EACH ROW EXECUTE FUNCTION ledger_refuse_change();
DROP TRIGGER IF EXISTS ledger_no_truncate ON ledger_entry;
CREATE TRIGGER ledger_no_truncate BEFORE TRUNCATE ON ledger_entry FOR EACH STATEMENT EXECUTE FUNCTION ledger_refuse_change();
CREATE OR REPLACE FUNCTION ledger_append(p_entry_id uuid, p_action text, p_ids jsonb, p_at timestamptz, p_payload jsonb)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE next_seq bigint;
BEGIN
    UPDATE ledger_counter SET last_seq = last_seq + 1 WHERE id = 1 RETURNING last_seq INTO next_seq;
    INSERT INTO ledger_entry (seq, entry_id, action, ids, at, payload) VALUES (next_seq, p_entry_id, p_action, p_ids, p_at, p_payload);
    RETURN next_seq;
END $$;
CREATE OR REPLACE FUNCTION ledger_copy_insert(p_seq bigint, p_entry_id uuid, p_action text, p_ids jsonb, p_at timestamptz, p_payload jsonb)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER AS $$
BEGIN
    UPDATE ledger_counter SET last_seq = p_seq WHERE id = 1 AND last_seq < p_seq;
    INSERT INTO ledger_entry (seq, entry_id, action, ids, at, payload) VALUES (p_seq, p_entry_id, p_action, p_ids, p_at, p_payload);
END $$;
REVOKE ALL ON ledger_entry, ledger_counter FROM PUBLIC;
REVOKE ALL ON FUNCTION ledger_append(uuid, text, jsonb, timestamptz, jsonb) FROM PUBLIC;
REVOKE ALL ON FUNCTION ledger_copy_insert(bigint, uuid, text, jsonb, timestamptz, jsonb) FROM PUBLIC;
GRANT SELECT ON ledger_entry TO {app};
GRANT EXECUTE ON FUNCTION ledger_append(uuid, text, jsonb, timestamptz, jsonb) TO {app};
GRANT EXECUTE ON FUNCTION ledger_copy_insert(bigint, uuid, text, jsonb, timestamptz, jsonb) TO {app};
"""

_unreachable = False


def make_unreachable(flag=True):
    """(7) Cut the stand-in off: every connection attempt fails."""
    global _unreachable
    _unreachable = flag


def _conn(store="primary", owner=False):
    cfg = settings.LEDGER
    if _unreachable:
        raise LedgerUnavailable("ledger store unreachable")
    dbname = cfg["PRIMARY_DB"] if store == "primary" else cfg["COPY_DB"]
    user = cfg["OWNER_USER"] if owner else cfg["APP_USER"]
    password = cfg["OWNER_PASSWORD"] if owner else cfg["APP_PASSWORD"]
    try:
        return psycopg.connect(host=cfg["HOST"], port=cfg["PORT"], dbname=dbname, user=user, password=password,
                               autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as exc:
        raise LedgerUnavailable(str(exc)) from exc


def install(store="primary"):
    """Create the schema in a store (run once per store with the owner
    credential, by `manage.py ledger_install`)."""
    with _conn(store, owner=True) as c:
        c.execute(SCHEMA_SQL.replace("{app}", settings.LEDGER["APP_USER"]))


def _row_to_entry(row):
    seq, entry_id, action, ids, at, payload = row
    return Entry(seq, str(entry_id), action, ids, at, payload)


class StandInLedger(Ledger):
    def append(self, action, ids, payload=None):
        entry_id = new_entry_id()
        at = clock.now()
        try:
            with _conn() as c:
                seq = c.execute(
                    "SELECT ledger_append(%s, %s, %s::jsonb, %s, %s::jsonb)",
                    (entry_id, action, json.dumps(ids), at, json.dumps(payload or {})),
                ).fetchone()[0]
        except psycopg.Error as exc:
            raise LedgerUnavailable(str(exc)) from exc
        return Entry(seq, entry_id, action, ids, at, payload or {})

    def read_from(self, seq=1, store="primary"):
        with _conn(store) as c:
            rows = c.execute(
                "SELECT seq, entry_id, action, ids, at, payload FROM ledger_entry WHERE seq >= %s ORDER BY seq", (seq,)
            ).fetchall()
        return [_row_to_entry(r) for r in rows]

    def last_seq(self, store="primary"):
        with _conn(store) as c:
            return c.execute("SELECT coalesce(max(seq), 0) FROM ledger_entry").fetchone()[0]

    def copy_new_entries(self):
        last_copied = self.last_seq("copy")
        new = self.read_from(last_copied + 1, "primary")
        with _conn("copy") as c:
            for e in new:
                c.execute(
                    "SELECT ledger_copy_insert(%s, %s, %s, %s::jsonb, %s, %s::jsonb)",
                    (e.seq, e.entry_id, e.action, json.dumps(e.ids), e.at, json.dumps(e.payload)),
                )
        return len(new)

    def sequence_check(self):
        """Gaps inside each store, entries the copy lacks up to its latest
        copied number, and mismatched entry ids between the two stores."""
        problems = []
        stores = {store: {e.seq: e.entry_id for e in self.read_from(1, store)} for store in ("primary", "copy")}
        for store, entries in stores.items():
            seqs = sorted(entries)
            if seqs:
                missing = sorted(set(range(seqs[0], seqs[-1] + 1)) - set(seqs))
                if missing:
                    problems.append({"store": store, "missing": missing})
        copy_max = max(stores["copy"], default=0)
        lacking = sorted(seq for seq in stores["primary"] if seq <= copy_max and seq not in stores["copy"])
        inner = next((p for p in problems if p["store"] == "copy"), None)
        extra = [seq for seq in lacking if not inner or seq not in inner["missing"]]
        if extra:
            if inner:
                inner["missing"] = sorted(set(inner["missing"]) | set(extra))
            else:
                problems.append({"store": "copy", "missing": extra})
        for seq, entry_id in stores["copy"].items():
            if seq in stores["primary"] and stores["primary"][seq] != entry_id:
                problems.append({"store": "copy", "mismatch": seq})
        return problems


def reset_for_tests():
    """Drop and recreate both stores' tables (test settings only)."""
    if settings.ENVIRONMENT != "test":
        raise RuntimeError("reset_for_tests is for the test environment only")
    for store in ("primary", "copy"):
        with _conn(store, owner=True) as c:
            c.execute("DROP TABLE IF EXISTS ledger_entry, ledger_counter CASCADE")
        install(store)


def inject_gap_in_copy(seq):
    """Test helper for TASK-006 AC5: remove one entry from the copy store as
    the owner, bypassing the append-only trigger, to simulate a lost entry."""
    if settings.ENVIRONMENT not in ("test", "staging"):
        raise RuntimeError("gap injection is for test and staging drills only")
    with _conn("copy", owner=True) as c:
        c.execute("ALTER TABLE ledger_entry DISABLE TRIGGER ledger_no_update")
        c.execute("DELETE FROM ledger_entry WHERE seq = %s", (seq,))
        c.execute("ALTER TABLE ledger_entry ENABLE TRIGGER ledger_no_update")
