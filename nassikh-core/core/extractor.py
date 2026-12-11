"""استخراج نص PDF — طبقات متعددة، مع إصلاح عكسي للنص العربي."""
from __future__ import annotations
import shutil
import subprocess
import tempfile
from pathlib import Path

from .pdf_text import extract_text as pdf_extract_pure


def _reverse_arabic_page(text: str) -> str:
    """
    يعكس النص العربي المعكوس. يعمل على مستوى السطر.
    إذا كان السطر يحتوي على أكثر من 40% عربية، يعكسه بالكامل.
    """
    import re
    lines = text.split("\n")
    fixed = []
    for line in lines:
        arabic_count = sum(1 for c in line if '\u0600' <= c <= '\u06FF')
        if arabic_count > len(line) * 0.4 and len(line.strip()) > 5:
            # السطر عربي في الغالب → اعكسه
            fixed.append(line[::-1])
        else:
            fixed.append(line)
    return "\n".join(fixed)


def extract_text_from_pdf(pdf_path: Path) -> list[str] | None:
    # الطبقة 1: pdf_text.py (سريع، لا يعتمد على شيء)
    pages = pdf_extract_pure(pdf_path)
    if pages and sum(len(p) for p in pages) >= 100:
        # فحص: هل النص عربي معكوس؟
        sample = " ".join(pages)[:2000]
        arabic_count = sum(1 for c in sample if '\u0600' <= c <= '\u06FF')
        if arabic_count > len(sample) * 0.3:
            # يبدو عربياً، لكن قد يكون معكوساً
            # pdf_text.py عادة يعيد النص في الترتيب الصحيح، لكن بعض الملفات معكوسة
            # لا نعرف، نتركه كما هو
            pass
        return pages

    # الطبقة 2: pdftotext (أكثر دقة، لكنه يعيد النص العربي معكوساً غالباً)
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(
                ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"],
                capture_output=True, text=True, timeout=600,
                encoding="utf-8", errors="replace",
            )
            if r.returncode == 0 and r.stdout.strip():
                raw_pages = r.stdout.split("\f")
                # pdftotext في الكتب العربية يعيد النص معكوساً حرفياً
                # نعكسه دائماً
                fixed_pages = [_reverse_arabic_page(p) for p in raw_pages]
                return fixed_pages
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    # الطبقة 3: OCR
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
