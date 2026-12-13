"""Small presentation-safety helpers for untrusted document and user text."""
from __future__ import annotations

from html import escape


def escape_html_text(value: object) -> str:
    """Escape untrusted text before embedding it in an HTML-enabled Streamlit block."""
    return escape(str(value), quote=True)
