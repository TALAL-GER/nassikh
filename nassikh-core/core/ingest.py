import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

SUPPORTED_EXTENSIONS = {".txt", ".md", ".html", ".htm", ".docx"}
_BLOCK_TAGS = {"address", "article", "blockquote", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "p", "pre", "section", "tr"}
_SKIP_TAGS = {"script", "style", "head", "noscript", "template"}
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _tidy_extracted(text):
    lines = []
    blank = False
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = " ".join(raw_line.split())
        if line:
            lines.append(line)
            blank = False
        elif lines and not blank:
            lines.append("")
            blank = True
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def _newline(self):
        if self.parts and not self.parts[-1].endswith("\n"):
            self.parts.append("\n")

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag in _BLOCK_TAGS or tag == "br":
            self._newline()
        if tag == "li":
            self.parts.append("• ")
        elif tag in {"td", "th"}:
            self.parts.append("| ")

    def handle_startendtag(self, tag, attrs):
        if tag.lower() == "br" and not self.skip_depth:
            self._newline()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            if self.skip_depth:
                self.skip_depth -= 1
            return
        if not self.skip_depth and (tag in _BLOCK_TAGS or tag in {"td", "th"}):
            self._newline()

    def handle_data(self, data):
        if not self.skip_depth and data:
            self.parts.append(data)


def from_txt(path):
    for enc in ("utf-8", "utf-8-sig", "windows-1256"):
        try:
            return Path(path).read_text(encoding=enc).strip()
        except UnicodeDecodeError:
            pass
    return Path(path).read_text(encoding="utf-8", errors="replace").strip()


def _paragraph_text(paragraph):
    pieces = []
    for node in paragraph.iter():
        if node.tag == f"{_W}t" and node.text:
            pieces.append(node.text)
        elif node.tag == f"{_W}tab":
            pieces.append("\t")
        elif node.tag == f"{_W}br":
            pieces.append("\n")
    return "".join(pieces)


def from_docx(path):
    with zipfile.ZipFile(path) as docx:
        root = ET.fromstring(docx.read("word/document.xml"))
    body = root.find(f"{_W}body")
    if body is None:
        return ""
    blocks = []
    for element in body:
        if element.tag == f"{_W}p":
            text = _paragraph_text(element)
            if text.strip():
                blocks.append(text)
        elif element.tag == f"{_W}tbl":
            rows = []
            for row in element.findall(f"{_W}tr"):
                cells = []
                for cell in row.findall(f"{_W}tc"):
                    cell_text = " ".join(
                        " ".join(_paragraph_text(paragraph).split())
                        for paragraph in cell.findall(f"{_W}p")
                    ).strip()
                    cells.append(cell_text)
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    return _tidy_extracted("\n\n".join(blocks))


def from_html(path):
    parser = _HTMLText()
    parser.feed(Path(path).read_text(encoding="utf-8", errors="replace"))
    parser.close()
    return _tidy_extracted("".join(parser.parts))


def from_any(path):
    p = Path(path)
    if not p.exists() or p.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return ""
    try:
        if p.suffix.lower() in {".txt", ".md"}:
            return from_txt(p)
        if p.suffix.lower() == ".docx":
            return from_docx(p)
        return from_html(p)
    except (OSError, KeyError, ET.ParseError, zipfile.BadZipFile):
        return ""
