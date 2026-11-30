"""Shared bootstrap for the setup-study scripts (macOS, Linux and Windows).

Every script calls ensure() first. Started with any Python 3.10+, it makes sure
a private venv exists with markitdown, pdfminer, pypdfium2 and Pillow, and
re-runs the script inside it. So the scripts are always invoked the same way:

    python <skill_dir>/scripts/<script>.py ...      (Windows: py <...>)
"""
import os
import shutil
import subprocess
import sys

PACKAGES = ["markitdown[pdf,pptx,docx]>=0.1", "pdfminer.six", "pypdfium2", "pillow"]
MODULES = ["markitdown", "pdfminer", "pypdfium2", "PIL"]


def venv_dir():
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "setup-study", "venv")
    # Same place as earlier versions, so an existing venv is reused.
    return os.path.expanduser("~/.local/share/markitdown-venv")


def venv_python():
    d = venv_dir()
    if os.name == "nt":
        return os.path.join(d, "Scripts", "python.exe")
    return os.path.join(d, "bin", "python")


def _in_venv():
    try:
        return os.path.samefile(sys.prefix, venv_dir())
    except OSError:
        return False


def _missing():
    import importlib.util
    return [m for m in MODULES if importlib.util.find_spec(m) is None]


def _base_python():
    """An interpreter that can build the venv. markitdown needs onnxruntime
    (via magika), which lags behind the newest Python, so prefer 3.12-3.14."""
    if (3, 10) <= sys.version_info[:2] <= (3, 14):
        return [sys.executable]
    for v in ("3.14", "3.13", "3.12"):
        if os.name == "nt" and shutil.which("py"):
            cmd = ["py", f"-{v}"]
        elif shutil.which(f"python{v}"):
            cmd = [f"python{v}"]
        else:
            continue
        if subprocess.run(cmd + ["-c", "pass"], capture_output=True).returncode == 0:
            return cmd
    sys.exit("setup-study needs Python 3.12-3.14 (3.15 has no onnxruntime yet). Install one and rerun.")


def ensure():
    if _in_venv():
        missing = _missing()
        if missing:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q"] + PACKAGES, check=True)
        return
    py = venv_python()
    if not os.path.exists(py):
        print(f"setup-study: creating venv in {venv_dir()} (first run only)", file=sys.stderr)
        subprocess.run(_base_python() + ["-m", "venv", venv_dir()], check=True)
        subprocess.run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], check=False)
        subprocess.run([py, "-m", "pip", "install", "-q"] + PACKAGES, check=True)
    # Re-run this same script inside the venv (subprocess, not exec: exec is
    # unreliable on Windows) and exit with its status.
    r = subprocess.run([py] + sys.argv)
    sys.exit(r.returncode)
