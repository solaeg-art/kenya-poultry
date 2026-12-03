"""The light-marks renderer (DEC-010).

komy writes plain text with a small set of fixed marks. This renderer turns
that text into HTML for the back-office preview now and for the reader
pages in packet TASK-004: one function, plain text in, safe HTML out.
Everything that is not a mark is escaped plain text, so nothing in the
text can inject an element into the page.

The agreed marks:
- a heading: a line starting with "# " (or "## " for a smaller heading)
- a bullet list item: a line starting with "- "; consecutive bullet lines
  form one list
- a link: [label](address) inside any line, where the address starts with
  http:// or https:// (upper or lower case); every other address, in any
  spelling, stays plain text
- every other non-empty line is one paragraph; empty lines are ignored

Every link carries rel="noopener noreferrer". An address only becomes a
link when, after removing leading whitespace and control characters and
reading the scheme case-insensitively, it is http or https and no space or
control character remains inside it — so javascript:, data: and friends
cannot slip past in any case, and no control character reaches the href.
"""
import html
import re

_LINK = re.compile(r"\[([^\]]*)\]\(([^()]*)\)")
_SCHEMES = ("http://", "https://")
_REL = "noopener noreferrer"
_CONTROLS = "".join(chr(c) for c in range(0x21))  # everything below the space


def _safe_address(address):
    """The cleaned address when it may become a link, otherwise None."""
    cleaned = address.strip().lstrip(_CONTROLS)
    if not cleaned.lower().startswith(_SCHEMES):
        return None
    if any(ord(ch) < 0x21 for ch in cleaned):
        return None
    return cleaned


def _inline(text):
    """Escape a line's text, turning [label](address) marks into links."""
    parts = []
    pos = 0
    for match in _LINK.finditer(text):
        parts.append(html.escape(text[pos:match.start()]))
        label, address = match.group(1), match.group(2)
        safe = _safe_address(address)
        if safe is None:
            parts.append(html.escape(match.group(0)))
        else:
            parts.append(f'<a href="{html.escape(safe, quote=True)}" rel="{_REL}">{html.escape(label)}</a>')
        pos = match.end()
    parts.append(html.escape(text[pos:]))
    return "".join(parts)


def render_text(text):
    """Plain text with the light marks in, safe HTML out."""
    blocks = []
    bullets = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- "):
            bullets.append(f"<li>{_inline(stripped[2:])}</li>")
            continue
        if bullets:
            blocks.append("<ul>" + "".join(bullets) + "</ul>")
            bullets = []
        if stripped.startswith("## "):
            blocks.append(f"<h3>{_inline(stripped[3:])}</h3>")
        elif stripped.startswith("# "):
            blocks.append(f"<h2>{_inline(stripped[2:])}</h2>")
        else:
            blocks.append(f"<p>{_inline(stripped)}</p>")
    if bullets:
        blocks.append("<ul>" + "".join(bullets) + "</ul>")
    return "\n".join(blocks)
