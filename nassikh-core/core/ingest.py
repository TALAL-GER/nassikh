import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

SUPPORTED_EXTENSIONS = {".txt", ".md", ".html", ".htm", ".docx"}

class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"script","style","head"}: self.skip += 1
    def handle_endtag(self, tag):
        if tag.lower() in {"script","style","head"} and self.skip: self.skip -= 1
    def handle_data(self, data):
        if not self.skip and data.strip(): self.parts.append(data.strip())

def from_txt(path):
    for enc in ("utf-8", "utf-8-sig", "windows-1256"):
        try: return Path(path).read_text(encoding=enc).strip()
        except UnicodeDecodeError: pass
    return Path(path).read_text(encoding="utf-8", errors="replace").strip()

def from_docx(path):
    with zipfile.ZipFile(path) as docx:
        root = ET.fromstring(docx.read("word/document.xml"))
        return " ".join(n.text for n in root.iter() if n.tag.endswith("}t") and n.text).strip()

def from_html(path):
    parser = _HTMLText()
    parser.feed(Path(path).read_text(encoding="utf-8", errors="replace"))
    return " ".join(parser.parts).strip()

def from_any(path):
    p = Path(path)
    if not p.exists() or p.suffix.lower() not in SUPPORTED_EXTENSIONS: return ""
    if p.suffix.lower() in {".txt", ".md"}: return from_txt(p)
    if p.suffix.lower() == ".docx": return from_docx(p)
    return from_html(p)
