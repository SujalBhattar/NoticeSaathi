"""Check the local NoticeSaathi environment before a demo."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


def report(label: str, ok: bool, detail: str) -> bool:
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {label}: {detail}")
    return ok


def check_ollama() -> bool:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
    try:
        request = urllib.request.Request(f"{base_url}/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=4) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [item.get("name", "") for item in payload.get("models", [])]
        found = model in models
        detail = f"{model} is available at {base_url}" if found else (
            f"{model} not found at {base_url}; available models: {', '.join(models) or 'none'}"
        )
        return report("Ollama model", found, detail)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return report(
            "Ollama model",
            False,
            f"Cannot reach {base_url} ({exc}). Start Ollama and run: ollama pull {model}",
        )


def check_database() -> bool:
    from utils import database

    original_path = database.DB_PATH
    try:
        with tempfile.TemporaryDirectory() as folder:
            database.DB_PATH = Path(folder) / "doctor.db"
            database.init_db()
            notice_id = database.save_notice(
                "doctor-smoke-test",
                "Doctor smoke test",
                "[Page 1] Demo notice",
                1,
            )
            task_id = database.add_task(notice_id, "Complete the demo check")
            tasks = database.list_tasks(notice_id)
            passed = len(tasks) == 1 and tasks[0]["id"] == task_id
            return report("SQLite", passed, "temporary notice/task write and read succeeded")
    except Exception as exc:
        return report("SQLite", False, str(exc))
    finally:
        database.DB_PATH = original_path


def check_optional_ocr() -> bool:
    """Report OCR readiness without making optional OCR a demo prerequisite."""
    try:
        import fitz  # noqa: F401
        import pytesseract
        from PIL import Image  # noqa: F401
    except ImportError:
        return report(
            "Optional OCR",
            True,
            "not installed; text-based PDFs still work. See requirements-ocr.txt to enable scanned PDFs",
        )
    try:
        version = str(pytesseract.get_tesseract_version())
        return report("Optional OCR", True, f"Tesseract {version} is ready")
    except Exception:
        return report(
            "Optional OCR",
            True,
            "Python packages found, but Tesseract is missing or not on PATH; scanned PDFs need the Tesseract application",
        )


def main() -> int:
    checks = []
    checks.append(report("Python", sys.version_info >= (3, 10), sys.version.split()[0]))
    try:
        import streamlit
        import pypdf
        import dotenv

        checks.append(report("Dependencies", True, f"Streamlit {streamlit.__version__}, pypdf {pypdf.__version__}, python-dotenv available"))
    except ImportError as exc:
        checks.append(report("Dependencies", False, f"{exc}. Install with: python -m pip install -r requirements.txt"))

    try:
        checks.append(check_database())
    except ImportError as exc:
        checks.append(report("SQLite", False, str(exc)))

    checks.append(check_optional_ocr())
    checks.append(check_ollama())
    print("\nLocal demo readiness: " + ("READY" if all(checks) else "NOT READY"))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
