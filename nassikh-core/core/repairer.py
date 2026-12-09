import shutil
import subprocess
from pathlib import Path

def repair_pdf(pdf_path: Path) -> Path:
    for tool in ("mutool", "qpdf"):
        if not shutil.which(tool):
            continue
        out = pdf_path.with_suffix(pdf_path.suffix + ".repaired.pdf")
        if tool == "mutool":
            cmd = ["mutool", "clean", "-gggg", str(pdf_path), str(out)]
        else:
            cmd = ["qpdf", str(pdf_path), str(out)]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=300)
            if r.returncode == 0 and out.exists() and out.stat().st_size > 0:
                return out
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        if out.exists():
            out.unlink()
    return pdf_path
