# conftest.py — يضمن أن جذر المشروع على sys.path دائمًا
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
