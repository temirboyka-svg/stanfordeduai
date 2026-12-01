import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.utils.html import strip_tags


ALLOWED_TAGS = {
    "a", "blockquote", "br", "code", "em", "figure", "h2", "h3", "h4",
    "hr", "li", "ol", "p", "pre", "s", "strong", "sub", "sup", "table",
    "tbody", "td", "th", "thead", "tr", "u", "ul",
}
VOID_TAGS = {"br", "hr"}
DANGEROUS_TAGS = {"iframe", "object", "script", "style", "svg"}
ALLOWED_PROTOCOLS = {"http", "https", "mailto"}
MAX_EDITOR_LENGTH = 50000


class AssignmentEditorError(ValueError):
    pass


class _AssignmentHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.open_tags = []
        self.suppressed_tags = []

    def handle_starttag(self, tag, attrs):
        if self.suppressed_tags:
            if tag in DANGEROUS_TAGS:
                self.suppressed_tags.append(tag)
            return
        if tag in DANGEROUS_TAGS:
            self.suppressed_tags.append(tag)
            return
        if tag not in ALLOWED_TAGS:
            return

        safe_attrs = []
        for name, value in attrs:
            if value is None:
                continue
            if tag == "a" and name == "href":
                value = value.strip()
                if any(
                    ord(character) < 32 or ord(character) == 127
                    for character in value
                ):
                    continue
                scheme = urlsplit(value).scheme.lower()
                if scheme and scheme not in ALLOWED_PROTOCOLS:
                    continue
                if value.startswith("//"):
                    continue
                safe_attrs.append(("href", value))
            elif tag == "a" and name == "title":
                safe_attrs.append(("title", value))
            elif tag == "code" and name == "class":
                if re.fullmatch(r"language-[A-Za-z0-9_+-]{1,32}", value):
                    safe_attrs.append(("class", value))
            elif tag == "figure" and name == "class" and value == "table":
                safe_attrs.append(("class", value))
            elif tag in {"td", "th"} and name in {"colspan", "rowspan"}:
                if value.isdigit() and 1 <= int(value) <= 100:
                    safe_attrs.append((name, value))

        attrs_html = "".join(
            ' {}="{}"'.format(name, html.escape(value, quote=True))
            for name, value in safe_attrs
        )
        self.parts.append("<{}{}>".format(tag, attrs_html))
        if tag not in VOID_TAGS:
            self.open_tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.suppressed_tags:
            if tag in self.suppressed_tags:
                index = (
                    len(self.suppressed_tags)
                    - 1
                    - self.suppressed_tags[::-1].index(tag)
                )
                del self.suppressed_tags[index:]
            return
        if tag not in self.open_tags:
            return
        while self.open_tags:
            open_tag = self.open_tags.pop()
            self.parts.append("</{}>".format(open_tag))
            if open_tag == tag:
                break

    def handle_data(self, data):
        if not self.suppressed_tags:
            self.parts.append(html.escape(data, quote=False))

    def finish(self):
        while self.open_tags:
            self.parts.append("</{}>".format(self.open_tags.pop()))
        return "".join(self.parts)


def sanitize_assignment_html(value):
    if not isinstance(value, str):
        return ""
    parser = _AssignmentHTMLSanitizer()
    parser.feed(value[:MAX_EDITOR_LENGTH])
    parser.close()
    return parser.finish()


def split_assignment_editor_content(value):
    if not isinstance(value, str) or not value.strip():
        raise AssignmentEditorError("Vazifa nomi va shartini kiriting.")
    if len(value) > MAX_EDITOR_LENGTH:
        raise AssignmentEditorError(
            "Vazifa matni 50 000 belgidan oshmasligi kerak."
        )

    content = sanitize_assignment_html(value)
    title_match = re.search(
        r"<h[1-6]\b[^>]*>.*?</h[1-6]\s*>",
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if title_match is None:
        title_match = re.search(
            r"<p\b[^>]*>.*?</p\s*>",
            content,
            flags=re.IGNORECASE | re.DOTALL,
        )
    if title_match is None:
        raise AssignmentEditorError(
            "Birinchi sarlavha yoki paragraf vazifa nomi bo‘lishi kerak."
        )

    title = html.unescape(strip_tags(title_match.group(0)))
    title = re.sub(r"\s+", " ", title).strip()
    if not title:
        raise AssignmentEditorError("Vazifa nomini kiriting.")
    if len(title) > 255:
        raise AssignmentEditorError(
            "Vazifa nomi 255 belgidan oshmasligi kerak."
        )

    description = (
        content[:title_match.start()] + content[title_match.end():]
    ).strip()
    if not html.unescape(strip_tags(description)).strip():
        raise AssignmentEditorError("Vazifa shartini ham kiriting.")

    return title, description


def build_assignment_editor_content(title, description):
    safe_title = html.escape(title or "")
    safe_description = sanitize_assignment_html(description or "")
    return "<h2>{}</h2>{}".format(safe_title, safe_description)


def assignment_html_to_text(value):
    content = sanitize_assignment_html(value)
    return html.unescape(strip_tags(content))
