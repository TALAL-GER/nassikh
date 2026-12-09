# core/extractor.py
from __future__ import annotations
import shutil
import subprocess
import tempfile
from pathlib import Path

from .pdf_text import extract_text as pdf_extract_pure


def extract_text_from_pdf(pdf_path: Path) -> list[str] | None:
    # Optional: pdfplumber (if installed) handles custom font encodings better
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            pages = []
            for page in pdf.pages:
                text = page.extract_text(x_tolerance=1.5)
                if text:
                    pages.append(text)
        if pages and sum(len(p) for p in pages) >= 100:
            return pages
    except Exception:
        pass
    pages = pdf_extract_pure(pdf_path)
    if pages and sum(len(p) for p in pages) >= 100:
        return pages
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
                capture_output=True, text=True, timeout=600,
                encoding="utf-8", errors="replace",
            )
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.split("\f")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
    return ocr_image_or_scanned_pdf(pdf_path)


def ocr_image_or_scanned_pdf(path: Path, lang: str = "ara") -> list[str] | None:
    try:
        from nuqta import OCR
        ocr = OCR("nuqta-0.8b")
        result = ocr.read(str(path), mode="markdown")
        pages = getattr(result, "pages", None)
        if pages:
            return [p.text for p in pages]
        return [result.text]
    except Exception:
        return _ocr_with_tesseract(path, lang)


def _ocr_with_tesseract(path: Path, lang: str) -> list[str] | None:
    if not shutil.which("tesseract"):
        print("⚠ tesseract غير مثبت — OCR غير متاح.")
        return None
    ext = path.suffix.lower()
    if ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}:
        try:
            r = subprocess.run(
                ["tesseract", str(path), "-", "-l", lang, "--psm", "3"],
                capture_output=True, text=True, timeout=300,
                encoding="utf-8", errors="replace",
            )
            return [r.stdout] if r.returncode == 0 and r.stdout.strip() else None
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None
    if ext == ".pdf":
        if not shutil.which("pdftoppm"):
            print("⚠ pdftoppm غير مثبت (poppler-utils) — لا يمكن OCR للـPDF.")
            return None
        with tempfile.TemporaryDirectory(prefix="nassikh_ocr_") as td:
            try:
                r = subprocess.run(
                    ["pdftoppm", "-r", "300", "-png", str(path), str(Path(td) / "p")],
                    capture_output=True, timeout=1800,
                )
            except (subprocess.TimeoutExpired, FileNotFoundError):
                return None
            if r.returncode != 0:
                return None
            pages: list[str] = []
            for img in sorted(Path(td).glob("p-*.png")):
                try:
                    t = subprocess.run(
                        ["tesseract", str(img), "-", "-l", lang, "--psm", "3"],
                        capture_output=True, text=True, timeout=300,
                        encoding="utf-8", errors="replace",
                    )
                    pages.append(t.stdout if t.returncode == 0 else "")
                except subprocess.TimeoutExpired:
                    pages.append("")
            return pages if any(p.strip() for p in pages) else None
    return None
