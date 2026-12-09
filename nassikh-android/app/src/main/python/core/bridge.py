import sys
import platform

def ping() -> str:
    return f"Python {sys.version.split()[0]} على {platform.machine()}"

def echo(text: str) -> str:
    return f"استُقبل: {text}"
