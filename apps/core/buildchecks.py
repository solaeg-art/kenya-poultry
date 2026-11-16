"""Build checks. Each returns a list of violations; the test suite fails the
build when any list is non-empty (VER-102, VER-016, VER-030, VER-015,
VER-020).
"""
import re
from pathlib import Path

from django.apps import apps as django_apps
from django.conf import settings
from django.contrib import admin

from apps.core.guard import GuardedManager

APPS_DIR = Path(settings.BASE_DIR) / "apps"


def protected_models():
    """Models holding farmer data: those whose default manager is guarded."""
    return [m for m in django_apps.get_models() if isinstance(m._default_manager, GuardedManager)]


def _surface_files(root=APPS_DIR):
    """Code that serves users or runs as a job: views, URL modules, admin
    modules, job modules and management commands. These must reach farmer
    data only through the policy module or service functions."""
    root = Path(root)
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if "/migrations/" in rel:
            continue
        name = path.name
        if (
            name in ("views.py", "admin.py", "jobs.py", "urls.py")
            or "/views/" in rel
            or "/management/commands/" in rel
            or rel.startswith("web/")
        ):
            yield path


def unscoped_reads(root=APPS_DIR):
    """Direct manager or raw-SQL access to farmer-data models from views,
    admin pages and jobs (TASK-001 AC4)."""
    names = {m.__name__ for m in protected_models()}
    tables = {m._meta.db_table for m in protected_models()}
    manager_re = re.compile(r"\b(" + "|".join(sorted(names)) + r")\.(objects|_default_manager|_base_manager)\b")
    violations = []
    for path in _surface_files(root):
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if manager_re.search(line):
                violations.append(f"{path}:{lineno}: direct read of farmer data outside the policy module")
            for table in tables:
                if re.search(rf"\b{table}\b", line):
                    violations.append(f"{path}:{lineno}: raw SQL on {table} outside the policy module")
    return violations


def admin_violations(site=None):
    """Models registered in the built-in admin outside the allow-list."""
    site = site or admin.site
    registered = {m._meta.label_lower for m in site._registry}
    return sorted(registered - set(settings.ADMIN_ALLOWLIST))


def log_column_violations():
    from apps.core.models import AccessLog, EventLog

    bad = []
    for model in (EventLog, AccessLog):
        for field in model._meta.get_fields():
            if re.search(r"name|phone|msisdn|number|body|text", field.name) and field.name not in ("record_id",):
                bad.append(f"{model.__name__}.{field.name}")
    return bad


# ------------------------------------------------------------ catalogue


def role_line_violations(templates=None):
    """Every order SMS template carries the short role line in both
    languages (FR-016, TASK-004 AC5)."""
    from apps.sms import catalogue

    templates = templates if templates is not None else catalogue.TEMPLATES
    bad = []
    for template_id, t in templates.items():
        if t.get("order"):
            for lang in ("en", "sw"):
                body = t.get(lang, "")
                if "{role_line}" not in body and catalogue.ROLE_LINE[lang] not in body:
                    bad.append(f"{template_id} ({lang}) lacks the role line")
    return bad


def segment_violations(templates=None, limit=3):
    """Every farmer SMS, with its role line, within 3 segments in both
    languages, using worst-case sample values (TASK-002 AC6)."""
    from apps.sms import catalogue, segments

    templates = templates if templates is not None else catalogue.TEMPLATES
    bad = []
    for template_id, t in templates.items():
        if not t.get("farmer"):
            continue
        for lang in ("en", "sw"):
            values = {**catalogue.keyword_values(lang), "role_line": catalogue.ROLE_LINE[lang], **catalogue.SAMPLE}
            body = t[lang].format(**values)
            n = segments.count(body)
            if n > limit:
                bad.append(f"{template_id} ({lang}) needs {n} segments")
    return bad


def catalogue_completeness_violations(templates=None, keywords=None):
    """Every farmer-facing template has English and Swahili text, and every
    reply keyword has a Swahili form (TASK-008 AC5, VER-030)."""
    from apps.sms import catalogue

    templates = templates if templates is not None else catalogue.TEMPLATES
    keywords = keywords if keywords is not None else catalogue.KEYWORDS
    bad = []
    for template_id, t in templates.items():
        if t.get("farmer"):
            for lang in ("en", "sw"):
                if not (t.get(lang) or "").strip():
                    bad.append(f"{template_id} lacks its {lang} version")
    for name, forms in keywords.items():
        for lang in ("en", "sw"):
            if not (forms.get(lang) or "").strip():
                bad.append(f"keyword {name} lacks its {lang} form")
    return bad


def tb5_violations(templates=None):
    """No SMS template carries flock size or repayment data (TB5)."""
    from apps.sms import catalogue

    templates = templates if templates is not None else catalogue.TEMPLATES
    bad = []
    for template_id, t in templates.items():
        for lang in ("en", "sw"):
            if re.search(r"\{(flock|flock_size|birds|repayment|segment)\}", t.get(lang, "")):
                bad.append(f"{template_id} ({lang}) carries farm or repayment data")
    return bad


# -------------------------------------------------- no fees, no money paths

FEE_RE = re.compile(r"\b(fee|fees|commission|subscription|platform_charge|service_charge|levy)\b", re.I)
MONEY_PATH_RE = re.compile(
    r"\b(mpesa|m-pesa|daraja|stk_push|stripe|paypal|flutterwave|pesapal|payment_gateway|disburse|payout|"
    r"wallet|escrow|credit_bureau|whatsapp)\b",
    re.I,
)
# Wording that names the rule itself, not a fee.
FEE_ALLOWED = re.compile(r"no (fee|fees|commission|subscription)|fee, commission or subscription", re.I)


def _code_and_templates():
    for path in APPS_DIR.rglob("*.py"):
        if "/migrations/" in path.as_posix() or path.name == "buildchecks.py":
            continue
        yield path
    for path in (Path(settings.BASE_DIR) / "templates").rglob("*.html"):
        yield path


def fee_violations():
    """No order, price, party record, screen or template shows, calculates or
    stores any komy fee, commission or subscription (FR-015, VER-015)."""
    bad = []
    for model in django_apps.get_models():
        if model._meta.app_label in ("core", "parties", "farmers", "sms", "orders", "privacy", "ops"):
            for field in model._meta.get_fields():
                if FEE_RE.search(field.name.replace("_", " ")):
                    bad.append(f"field {model.__name__}.{field.name}")
    from apps.sms import catalogue

    for template_id, t in catalogue.TEMPLATES.items():
        for lang in ("en", "sw"):
            if FEE_RE.search(t.get(lang, "")):
                bad.append(f"template {template_id} ({lang})")
    for path in _code_and_templates():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#") or stripped.startswith('"""') or FEE_ALLOWED.search(line):
                continue
            if FEE_RE.search(line) and not re.search(r"(FEE_RE|FEE_ALLOWED|r\"\\b\(fee)", line):
                bad.append(f"{path}:{lineno}")
    return bad


def money_path_violations():
    """No payment, credit-bureau or messaging-app integration exists, and no
    model holds funds (CON-003, DEC-002, VER-020)."""
    bad = []
    for path in _code_and_templates():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if MONEY_PATH_RE.search(line) and "MONEY_PATH_RE" not in line and "no payment" not in line.lower():
                bad.append(f"{path}:{lineno}")
    req = Path(settings.BASE_DIR) / "requirements.txt"
    if req.exists() and MONEY_PATH_RE.search(req.read_text()):
        bad.append("requirements.txt names a payment or messaging-app library")
    for model in django_apps.get_models():
        for field in model._meta.get_fields():
            if re.search(r"balance|wallet|funds|payout|disbursement", field.name):
                bad.append(f"field {model.__name__}.{field.name}")
    return bad


def screen_text_violations(texts=None):
    """Bilingual screen texts (role statement, role line, chick collection
    note): each needs non-empty English and Swahili (NFR-006, VER-030)."""
    from apps.sms import catalogue

    texts = texts if texts is not None else {
        "ROLE_STATEMENT": catalogue.ROLE_STATEMENT,
        "ROLE_LINE": catalogue.ROLE_LINE,
        "CHICK_COLLECTION_NOTE": catalogue.CHICK_COLLECTION_NOTE,
    }
    return [f"{name} lacks {lang}" for name, text in texts.items() for lang in ("en", "sw")
            if not (text.get(lang) or "").strip()]


def every_template_language_violations(templates=None):
    """Every SMS template, farmer-facing or party-facing, has English and
    Swahili text (SLICE-002 TASK-004 AC4, NFR-006). The farmer-facing check
    above stays as it was."""
    from apps.sms import catalogue

    templates = templates if templates is not None else catalogue.TEMPLATES
    return [f"{template_id} lacks its {lang} version" for template_id, t in templates.items()
            for lang in ("en", "sw") if not (t.get(lang) or "").strip()]
