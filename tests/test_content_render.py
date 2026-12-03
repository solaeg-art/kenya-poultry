"""T-002 AC3: the light-marks renderer (DEC-010). The renderer's output
later reaches readers' browsers, so these tests are the safety net. All
text below is synthetic (CON-004). Pure functions: no database."""
from apps.content.render import render_text

# The AC3 fixture: a script tag, an image tag with an onerror attribute, a
# form with an input, link marks to javascript: and data: addresses, link
# marks to http://example.org/ and https://example.org/, plus a heading, a
# bullet list and two paragraphs.
HOSTILE_TEXT = (
    "<script>alert('x')</script>\n"
    "<img src=x onerror=alert(1)>\n"
    "<form><input type=text name=q></form>\n"
    "A [tricky](javascript:alert(1)) mark.\n"
    "A [tricky](data:text/html,hello) mark.\n"
    "See [our site](http://example.org/) and [the guide](https://example.org/).\n"
    "# Heading one\n"
    "- first bullet\n"
    "- second bullet\n"
    "First paragraph.\n"
    "Second paragraph.\n"
)


def test_hostile_text_shows_tags_as_escaped_text_with_no_elements():
    out = render_text(HOSTILE_TEXT)
    lowered = out.lower()
    for element in ("<script", "<img", "<form", "<input"):
        assert element not in lowered
    assert "&lt;script&gt;" in out
    assert "&lt;img src=x onerror=alert(1)&gt;" in out
    assert "&lt;form&gt;&lt;input type=text name=q&gt;&lt;/form&gt;" in out


def test_hostile_text_javascript_and_data_marks_are_not_links():
    out = render_text(HOSTILE_TEXT)
    lowered = out.lower()
    assert 'href="javascript' not in lowered and 'href="data' not in lowered
    assert "[tricky](javascript:alert(1))" in out
    assert "[tricky](data:text/html,hello)" in out


def test_hostile_text_http_and_https_links_carry_both_rel_values():
    out = render_text(HOSTILE_TEXT)
    assert '<a href="http://example.org/" rel="noopener noreferrer">our site</a>' in out
    assert '<a href="https://example.org/" rel="noopener noreferrer">the guide</a>' in out
    assert out.count('rel="noopener noreferrer"') == 2


def test_hostile_text_heading_list_and_paragraphs_render_as_the_marks():
    out = render_text(HOSTILE_TEXT)
    assert "<h2>Heading one</h2>" in out
    assert "<ul><li>first bullet</li><li>second bullet</li></ul>" in out
    assert "<p>First paragraph.</p>" in out and "<p>Second paragraph.</p>" in out


def test_upper_case_javascript_scheme_is_not_a_link():
    out = render_text("A [x](JAVASCRIPT:alert(1)) mark.")
    assert "<a " not in out and "[x](JAVASCRIPT:alert(1))" in out


def test_upper_case_http_scheme_is_a_link_with_both_rel_values():
    out = render_text("A [x](HTTPS://EXAMPLE.ORG/Page) mark.")
    assert '<a href="HTTPS://EXAMPLE.ORG/Page" rel="noopener noreferrer">x</a>' in out


def test_leading_space_or_control_characters_do_not_hide_the_scheme():
    # Parenthesis-free addresses, so the link mark itself matches and the
    # rule (not the regex) decides (review F-2).
    for prefix in (" ", "\t", "\n", "\r", "\x00", "\x0b", "\x1c"):
        out = render_text(f"A [x]({prefix}javascript:alert) mark.")
        assert "<a " not in out, repr(prefix)


def test_leading_control_character_is_stripped_from_a_valid_http_href():
    # The rule strips leading whitespace and control characters before the
    # scheme check, and the stripped string is what goes into the href.
    out = render_text("A [x](\x00http://example.org/) mark.")
    assert '<a href="http://example.org/" rel="noopener noreferrer">x</a>' in out
    assert "\x00" not in out


def test_control_character_or_space_inside_the_address_is_not_a_link():
    for address in ("http://example.org/\x00path", "http://exam ple.org/", "ht\ttp://example.org/"):
        out = render_text(f"A [x]({address}) mark.")
        assert "<a " not in out, repr(address)


def test_other_schemes_are_not_links():
    for address in ("ftp://example.org/", "mailto:someone@example.org", "//example.org/", "/relative"):
        out = render_text(f"A [x]({address}) mark.")
        assert "<a " not in out, repr(address)


def test_attribute_like_text_in_a_link_label_is_escaped():
    out = render_text('A [x" onmouseover="alert(1)](http://example.org/) mark.')
    assert '<a href="http://example.org/" rel="noopener noreferrer">' in out
    assert 'onmouseover="' not in out  # the quotes are escaped, so no attribute
    assert "onmouseover=&quot;alert(1)" in out


def test_markup_in_a_link_label_is_escaped():
    out = render_text("A [<script>alert(1)</script>](http://example.org/) mark.")
    assert "<script" not in out.lower()
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out


def test_plain_text_without_marks_is_one_escaped_paragraph():
    assert render_text("Tom & Jerry <3") == "<p>Tom &amp; Jerry &lt;3</p>"


def test_marks_render_as_agreed():
    out = render_text("# Big\n## Small\n- one\n- two\nAfter the list.")
    assert "<h2>Big</h2>" in out and "<h3>Small</h3>" in out
    assert "<ul><li>one</li><li>two</li></ul>" in out
    assert "<p>After the list.</p>" in out


def test_empty_text_renders_nothing():
    assert render_text("") == "" and render_text(None) == ""
