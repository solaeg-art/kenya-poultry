"""T-028 (I-002 TASK-012): database rights on the planner database.

The app role (nakuru_app, the group of the web and worker logins) must hold
read, add, change and delete on the planner tables, no more than it holds on
the platform database. The build connects as the schema owner, so these
tests act with the web role's rights through SET ROLE nakuru_app and never
use an owner right for a planner step. Made-up data only (CON-004).
"""
import datetime as dt
import re

import pytest
from django.db import connections
from django.test import Client

from apps.core import clock, jobs
from apps.planner import plans, standin
from apps.planner.models import Plan
from tests.planner_plan_fixtures import case_by_name

pytestmark = pytest.mark.django_db(databases=["default", "audit", "planner"])

VALUES = case_by_name("fr002_example")
THIRTY_DAYS = dt.timedelta(days=30)
MINUTE = dt.timedelta(minutes=1)
RIGHTS = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"]
FOUR = {"SELECT", "INSERT", "UPDATE", "DELETE"}
# The letters PostgreSQL uses in an access list.
LETTERS = {"r": "SELECT", "a": "INSERT", "w": "UPDATE", "d": "DELETE",
           "D": "TRUNCATE", "x": "REFERENCES", "t": "TRIGGER"}


def rows(sql, params=(), alias="planner"):
    with connections[alias].cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def held(role, table, alias="planner"):
    """The rights the role holds on the table (inherited rights included)."""
    return {right for right in RIGHTS
            if rows("SELECT has_table_privilege(%s, %s, %s)", [role, table, right], alias)[0][0]}


def tables(alias="planner"):
    """Every ordinary table and sequence of the public schema."""
    return [name for (name,) in rows(
        "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'f', 'S') "
        "ORDER BY c.relname", alias=alias)]


def listing(alias="planner"):
    """{table: {grantee: set of rights}} from the access lists, PUBLIC as
    'PUBLIC'; a table without an access list is listed with no grantee."""
    found = {name: {} for name in tables(alias)}
    for name, grantee, right, grantable in rows(
        "SELECT c.relname, a.grantee, a.privilege_type, a.is_grantable "
        "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace, "
        "LATERAL aclexplode(c.relacl) a WHERE n.nspname = 'public'", alias=alias,
    ):
        assert not grantable, f"{name}: a grant option is held"
        who = "PUBLIC" if grantee == 0 else rows("SELECT %s::oid::regrole::text", [grantee], alias)[0][0]
        found.setdefault(name, {}).setdefault(who, set()).add(right)
    return found


def owner_of(table, alias="planner"):
    return rows("SELECT tableowner FROM pg_tables WHERE schemaname = 'public' AND tablename = %s",
                [table], alias)[0][0]


# ------------------------------------------------ AC1: as the web role

@pytest.fixture
def as_app_role(settings, monkeypatch):
    """Every step below runs with nakuru_app's rights only (SET ROLE on the
    owner's connection, as in the other build tests). Rolled back with the
    test's transaction."""
    monkeypatch.delenv("NAKURU_PLANNER_PUBLIC", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_DELAY", raising=False)
    monkeypatch.delenv("NAKURU_PLANNER_STANDIN_MODE", raising=False)
    settings.PLANNER_PUBLIC = True
    standin.reset()
    for alias in ("default", "planner"):
        connections[alias].cursor().execute("SET ROLE nakuru_app")
    yield
    for alias in ("default", "planner"):
        connections[alias].cursor().execute("RESET ROLE")
    standin.reset()


def _token():
    page = Client().get("/planner/en/").content.decode()
    return re.search(r'name="form_token" value="([0-9a-f]{64})"', page).group(1)


def _make_plan():
    token = _token()
    response = Client().post("/planner/en/submit/", {**VALUES, "form_token": token})
    assert response.status_code == 200
    return token


def _row(token):
    return rows("SELECT state, last_visit FROM planner_plan WHERE token_hash = %s",
                [plans.token_hash(token)])


def test_the_planner_works_and_deletes_after_30_days_with_the_app_roles_rights_only(as_app_role):
    # No owner right in use: the planner connection acts as nakuru_app, which
    # does not own the plan table.
    user = rows("SELECT current_user")[0][0]
    assert user == "nakuru_app" and owner_of("planner_plan") != user

    old, young = _make_plan(), _make_plan()          # create (insert)
    assert plans.lookup(old) is not None             # read back
    assert _row(old)[0][0] == "preliminary"
    first_visit = _row(old)[0][1]

    clock.advance(days=1)
    page = Client().post("/planner/en/open/", {"form_token": old})   # "Open my plan"
    assert page.status_code == 200
    assert _row(old)[0][1] > first_visit             # the last visit moved (update)

    # young is opened 20 days later; then the clock stands 30 days and a
    # minute after old's last visit, and 10 days after young's.
    clock.advance(days=20)
    Client().post("/planner/en/open/", {"form_token": young})
    clock.advance(days=10, minutes=1)
    assert jobs.run_now("planner_sweep") == {"deleted": 1, "cleared": 0}
    assert plans.lookup(old) is None                 # past 30 days: deleted
    assert plans.lookup(young) is not None           # inside 30 days: stays
    assert rows("SELECT count(*) FROM planner_plan")[0][0] == 1
    assert rows("SELECT current_user")[0][0] == "nakuru_app"


# ----------------------------------------- AC2: the rights, as a listing

def test_the_app_role_holds_exactly_the_four_rights_on_the_planner_plan_table():
    assert held("nakuru_app", "planner_plan") == FOUR
    assert listing()["planner_plan"].get("nakuru_app") == FOUR


def test_every_planner_table_is_listed_and_no_right_goes_beyond_the_app_roles_four():
    owner = owner_of("planner_plan")
    found = listing()
    assert "planner_plan" in found and "django_migrations" in found
    for table, grants in found.items():
        for who, rights in grants.items():
            # An access list holds the owner's own entry once rights are granted.
            if who == owner:
                continue
            assert who == "nakuru_app", f"{table}: {who} holds {sorted(rights)}"
            assert rights <= FOUR, f"{table}: nakuru_app holds {sorted(rights)}"
        assert "PUBLIC" not in grants, f"{table}: PUBLIC holds rights"


def test_the_migration_record_table_gets_no_right_for_the_app_role_by_deliberate_statement():
    assert held("nakuru_app", "django_migrations") == set()
    assert "nakuru_app" not in listing()["django_migrations"]


def test_the_retention_role_and_the_logins_hold_nothing_more_than_the_app_role():
    for table in tables():
        assert held("nakuru_retention", table) == set(), table
    existing = {name for (name,) in rows("SELECT rolname FROM pg_roles")}
    for login in ("nakuru_web", "nakuru_worker"):
        if login in existing:
            assert held(login, "planner_plan") == FOUR
            assert held(login, "django_migrations") == set()


def test_the_owners_default_rights_give_tables_made_later_the_same_four_rights():
    default = {}
    for kind, grantee, right in rows(
        "SELECT d.defaclobjtype, a.grantee, a.privilege_type FROM pg_default_acl d, "
        "LATERAL aclexplode(d.defaclacl) a WHERE d.defaclrole = current_user::regrole "
        "AND d.defaclnamespace = 'public'::regnamespace"
    ):
        who = "PUBLIC" if grantee == 0 else rows("SELECT %s::oid::regrole::text", [grantee])[0][0]
        default.setdefault((kind, who), set()).add(right)
    assert default[("r", "nakuru_app")] == FOUR
    assert not [key for key in default if key[1] not in ("nakuru_app", rows("SELECT current_user")[0][0])]
    # A throwaway table (rolled back with the test's transaction).
    with connections["planner"].cursor() as cursor:
        cursor.execute("CREATE TABLE planner_rights_probe (id integer PRIMARY KEY)")
    assert held("nakuru_app", "planner_rights_probe") == FOUR
    assert held("nakuru_retention", "planner_rights_probe") == set()
    assert "PUBLIC" not in listing()["planner_rights_probe"]


def test_no_planner_right_is_broader_than_the_app_roles_rights_on_the_platform_database():
    platform = set()
    for table in tables("default"):
        platform |= held("nakuru_app", table, "default")
    assert FOUR <= platform
    for table in tables():
        assert held("nakuru_app", table) <= platform, table
    # the platform default for tables made later is the same four rights
    platform_default = {LETTERS[letter] for (acl,) in rows(
        "SELECT d.defaclacl::text FROM pg_default_acl d WHERE d.defaclobjtype = 'r' "
        "AND d.defaclnamespace = 'public'::regnamespace", alias="default")
        for letter in re.search(r"nakuru_app=([a-zA-Z]+)/", acl).group(1)}
    assert platform_default == FOUR
