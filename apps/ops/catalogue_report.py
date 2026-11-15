"""Text catalogue completeness report (TASK-008 AC5, VER-030)."""
from apps.core import buildchecks
from apps.sms import catalogue, segments


def render():
    problems = (buildchecks.catalogue_completeness_violations() + buildchecks.role_line_violations()
                + buildchecks.segment_violations() + buildchecks.tb5_violations())
    lines = [
        "# Text catalogue completeness report",
        "",
        f"Catalogue version: {catalogue.CATALOGUE_VERSION}",
        "",
        "For the product-owner's approval before launch (LP-7). The Swahili texts and keywords are the builder's "
        "drafts until approved. Segment counts use worst-case sample values; the limit is 3 segments per farmer SMS "
        "including the role line.",
        "",
        "## Reply keywords",
        "",
        "| Action | English | Swahili (draft) |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {name} | {forms['en']} | {forms['sw']} |" for name, forms in catalogue.KEYWORDS.items()]
    lines += ["", "## Role statement (every order screen)", "", f"- English: {catalogue.ROLE_STATEMENT['en']}",
              f"- Swahili: {catalogue.ROLE_STATEMENT['sw']}", "", "## Role line (every order SMS)", "",
              f"- English: {catalogue.ROLE_LINE['en']}", f"- Swahili: {catalogue.ROLE_LINE['sw']}", "",
              "## Templates", ""]
    for template_id, t in catalogue.TEMPLATES.items():
        audience = "farmer" if t["farmer"] else "party or komy"
        lines.append(f"### {template_id} ({audience}{', order SMS' if t['order'] else ''})")
        lines.append("")
        for lang, label in (("en", "English"), ("sw", "Swahili")):
            values = {**catalogue.keyword_values(lang), "role_line": catalogue.ROLE_LINE[lang], **catalogue.SAMPLE}
            body = t[lang].format(**values) if t[lang] else ""
            lines.append(f"- {label} ({segments.count(body) if body else 0} segments): {t[lang] or 'MISSING'}")
        lines.append("")
    lines += ["## Result", ""]
    lines += [f"- PROBLEM: {p}" for p in problems] or ["- Complete: every farmer-facing template has English and "
                                                       "Swahili text, every keyword has a Swahili form, every order "
                                                       "template carries the role line, and every farmer SMS fits in "
                                                       "3 segments."]
    lines += ["", "Approval (to be recorded by komy as product-owner through the lead, LP-7):", "",
              "- [ ] Approved as written", "- [ ] Changes requested"]
    return "\n".join(lines) + "\n", problems
