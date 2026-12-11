import zipfile
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from html.parser import HTMLParser

class HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.skip_tags = {"script", "style", "head"}
        self.current_skip = None
    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags: self.current_skip = tag
    def handle_endtag(self, tag):
        if self.current_skip == tag: self.current_skip = None
    def handle_data(self, data):
        if not self.current_skip and data.strip():
            self.text_parts.append(data.strip())

def from_text(text: str) -> str:
    if not text: return ""
    return text.strip()

def from_txt(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists(): return ""
    for enc in ("utf-8", "utf-8-sig", "windows-1256", "latin-1"):
        try: return p.read_text(encoding=enc).strip()
        except UnicodeDecodeError: continue
    return ""

def from_docx(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists() or p.suffix.lower() != ".docx": return ""
    try:
        with zipfile.ZipFile(p) as docx:
            if "word/document.xml" not in docx.namelist(): return ""
            xml_content = docx.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            texts = [node.text for node in tree.iter() if node.tag.endswith("}t") and node.text]
            return " ".join(texts).strip()
    except Exception as e:
        print(f"خطأ في قراءة Word: {e}")
        return ""

def from_html(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists(): return ""
    try:
        html_content = p.read_text(encoding="utf-8", errors="replace")
        extractor = HTMLTextExtractor()
        extractor.feed(html_content)
        return " ".join(extractor.text_parts)
    except Exception: return ""

def from_any(file_path: str) -> str:
    p = Path(file_path)
    if not p.exists(): return ""
    ext = p.suffix.lower()
    if ext == ".txt": return from_txt(file_path)
    elif ext == ".docx": return from_docx(file_path)
    elif ext in (".html", ".htm"): return from_html(file_path)
    return ""
