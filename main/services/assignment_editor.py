import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from django.utils.html import strip_tags


ALLOWED_TAGS = {
    "a", "blockquote", "br", "caption", "code", "col", "colgroup", "em",
    "figcaption", "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
    "img", "li", "mark", "ol", "p", "pre", "s", "span", "strong", "sub",
    "sup", "table", "tbody", "td", "th", "thead", "tr", "u", "ul",
}
VOID_TAGS = {"br", "col", "hr", "img"}
DANGEROUS_TAGS = {"iframe", "object", "script", "style", "svg"}
ALLOWED_PROTOCOLS = {"http", "https", "mailto"}
MAX_EDITOR_LENGTH = 250000
SAFE_COLOR_NAMES = {
    "aqua", "black", "blue", "fuchsia", "gray", "green", "lime", "maroon",
    "navy", "olive", "orange", "purple", "red", "silver", "teal",
    "transparent", "white", "yellow",
}


def _safe_css_color(value):
    value = value.strip().lower()
    if value in SAFE_COLOR_NAMES:
        return value
    if re.fullmatch(r"#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})", value):
        return value
    match = re.fullmatch(
        r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})"
        r"(?:\s*,\s*(0|1|0?\.\d+))?\s*\)",
        value,
    )
    if not match or any(int(channel) > 255 for channel in match.groups()[:3]):
        hsl_match = re.fullmatch(
            r"hsla?\(\s*(\d{1,3})\s*,\s*(\d{1,3}(?:\.\d{1,2})?)%"
            r"\s*,\s*(\d{1,3}(?:\.\d{1,2})?)%"
            r"(?:\s*,\s*(0|1|0?\.\d+))?\s*\)",
            value,
        )
        if (
            not hsl_match
            or int(hsl_match.group(1)) > 360
            or float(hsl_match.group(2)) > 100
            or float(hsl_match.group(3)) > 100
            or (
                hsl_match.group(4) is not None
                and float(hsl_match.group(4)) > 1
            )
        ):
            return None
        return value
    if match.group(4) is not None and float(match.group(4)) > 1:
        return None
    return value


def _sanitize_inline_style(tag, style):
    if len(style) > 2000:
        return ""

    safe_values = {}
    for declaration in style.split(";"):
        if ":" not in declaration:
            continue
        property_name, value = declaration.split(":", 1)
        property_name = property_name.strip().lower()
        value = value.strip()
        if property_name in {"color", "background-color"}:
            safe_value = _safe_css_color(value)
        elif property_name == "font-family":
            safe_value = (
                value
                if re.fullmatch(r"[A-Za-z0-9 _,'\"-]{1,100}", value)
                else None
            )
        elif property_name == "font-size":
            match = re.fullmatch(
                r"(\d{1,2}(?:\.\d{1,2})?)(px|pt|em|rem|%)",
                value.lower(),
            )
            safe_value = (
                value.lower()
                if match and float(match.group(1)) <= 96
                else None
            )
        elif property_name == "font-weight":
            safe_value = (
                value.lower()
                if value.lower() in {"normal", "bold"}
                or value in {"100", "200", "300", "400", "500", "600", "700", "800", "900"}
                else None
            )
        elif property_name == "font-style":
            safe_value = (
                value.lower()
                if value.lower() in {"normal", "italic", "oblique"}
                else None
            )
        elif property_name == "list-style-type" and tag in {"ol", "ul", "li"}:
            safe_value = (
                value.lower()
                if value.lower() in {
                    "circle", "decimal", "decimal-leading-zero", "disc",
                    "lower-alpha", "lower-greek", "lower-latin",
                    "lower-roman", "none", "square", "upper-alpha",
                    "upper-latin", "upper-roman",
                }
                else None
            )
        elif property_name == "text-decoration":
            safe_value = (
                value.lower()
                if value.lower() in {
                    "none", "underline", "line-through", "overline"
                }
                else None
            )
        elif property_name == "text-align" and tag in {
            "caption", "h1", "h2", "h3", "h4", "h5", "h6",
            "p", "li", "td", "th"
        }:
            safe_value = (
                value.lower()
                if value.lower() in {"left", "right", "center", "justify"}
                else None
            )
        elif property_name == "vertical-align" and tag in {"td", "th", "span"}:
            safe_value = (
                value.lower()
                if value.lower() in {"baseline", "sub", "super", "top", "middle", "bottom"}
                else None
            )
        elif property_name in {"margin-left", "margin-right", "text-indent"} and tag in {"p", "li"}:
            match = re.fullmatch(r"(\d{1,3}(?:\.\d{1,2})?)(px|pt|em)", value.lower())
            safe_value = (
                value.lower()
                if match and float(match.group(1)) <= 300
                else None
            )
        elif property_name == "width" and tag == "figure":
            match = re.fullmatch(r"(\d{1,3}(?:\.\d{1,2})?)(px|%)", value.lower())
            safe_value = (
                value.lower()
                if match and (
                    (match.group(2) == "%" and float(match.group(1)) <= 100)
                    or (match.group(2) == "px" and float(match.group(1)) <= 2000)
                )
                else None
            )
        elif property_name in {"width", "height"} and tag in {
            "col", "table", "td", "th"
        }:
            match = re.fullmatch(r"(\d{1,4}(?:\.\d{1,2})?)(px|%)", value.lower())
            safe_value = (
                value.lower()
                if match and (
                    (match.group(2) == "%" and float(match.group(1)) <= 100)
                    or (match.group(2) == "px" and float(match.group(1)) <= 2000)
                )
                else None
            )
        elif property_name == "border-style" and tag in {
            "table", "td", "th"
        }:
            safe_value = (
                value.lower()
                if value.lower() in {
                    "dashed", "dotted", "double", "groove", "hidden",
                    "inset", "none", "outset", "ridge", "solid",
                }
                else None
            )
        elif property_name == "border-width" and tag in {
            "table", "td", "th"
        }:
            match = re.fullmatch(r"(\d{1,2})(px)?", value.lower())
            safe_value = (
                value.lower()
                if match and int(match.group(1)) <= 10
                else None
            )
        elif property_name == "border-color" and tag in {
            "table", "td", "th"
        }:
            safe_value = _safe_css_color(value)
        else:
            safe_value = None

        if safe_value:
            safe_values[property_name] = safe_value

    return "; ".join(
        "{}: {}".format(name, value)
        for name, value in safe_values.items()
    )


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
                try:
                    scheme = urlsplit(value).scheme.lower()
                except ValueError:
                    continue
                if scheme and scheme not in ALLOWED_PROTOCOLS:
                    continue
                if value.startswith("//"):
                    continue
                safe_attrs.append(("href", value))
            elif tag == "img" and name == "src":
                value = value.strip()
                if any(
                    ord(character) < 32 or ord(character) == 127
                    for character in value
                ):
                    continue
                try:
                    scheme = urlsplit(value).scheme.lower()
                except ValueError:
                    continue
                if scheme and scheme not in {"http", "https"}:
                    continue
                if value.startswith("//"):
                    continue
                safe_attrs.append(("src", value))
            elif tag == "img" and name in {"alt", "title"}:
                safe_attrs.append((name, value))
            elif tag == "img" and name in {"width", "height"}:
                if value.isdigit() and 1 <= int(value) <= 10000:
                    safe_attrs.append((name, value))
            elif tag == "a" and name == "title":
                safe_attrs.append(("title", value))
            elif tag == "code" and name == "class":
                if re.fullmatch(r"language-[A-Za-z0-9_+-]{1,32}", value):
                    safe_attrs.append(("class", value))
            elif tag == "figure" and name == "class":
                classes = value.split()
                allowed_classes = {
                    "image",
                    "image-style-block",
                    "image-style-side",
                    "image-style-align-left",
                    "image-style-align-right",
                    "image-style-break-text",
                    "image-style-wrap-text",
                    "table",
                }
                if classes and all(
                    class_name in allowed_classes for class_name in classes
                ):
                    safe_attrs.append(("class", " ".join(classes)))
            elif tag == "mark" and name == "class":
                classes = value.split()
                allowed_classes = {
                    "marker-blue",
                    "marker-green",
                    "marker-pink",
                    "marker-yellow",
                    "pen-green",
                    "pen-red",
                }
                if classes and all(
                    class_name in allowed_classes for class_name in classes
                ):
                    safe_attrs.append(("class", " ".join(classes)))
            elif name == "style" and tag in {
                "caption", "col", "figure", "h1", "h2", "h3", "h4",
                "h5", "h6", "li", "ol", "p", "span", "table", "td",
                "th", "ul"
            }:
                safe_style = _sanitize_inline_style(tag, value)
                if safe_style:
                    safe_attrs.append(("style", safe_style))
            elif tag in {"td", "th"} and name in {"colspan", "rowspan"}:
                if value.isdigit() and 1 <= int(value) <= 100:
                    safe_attrs.append((name, value))

        attrs_html = "".join(
            ' {}="{}"'.format(name, html.escape(value, quote=True))
            for name, value in safe_attrs
        )
        if tag == "img" and not any(
            name == "src" for name, _ in safe_attrs
        ):
            return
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
            "Vazifa matni 250 000 belgidan oshmasligi kerak."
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
    has_image = re.search(r"<img\b[^>]*\bsrc=", description) is not None
    if not html.unescape(strip_tags(description)).strip() and not has_image:
        raise AssignmentEditorError("Vazifa shartini ham kiriting.")

    return title, description


def build_assignment_editor_content(title, description):
    safe_title = html.escape(title or "")
    safe_description = sanitize_assignment_html(description or "")
    return "<h2>{}</h2>{}".format(safe_title, safe_description)


def assignment_html_to_text(value):
    content = sanitize_assignment_html(value)
    return html.unescape(strip_tags(content))
