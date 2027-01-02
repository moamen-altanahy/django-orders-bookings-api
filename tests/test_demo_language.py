"""The demo page opens in English, and Arabic is one click away inside the page itself.

The owner's rule: every app opens in the language companies judge it in, the Arabic button sits in
the app, and Arabic mode gives the whole page back. This page used to carry both languages in one
line, which is neither.
"""
import os
import re
from pathlib import Path

import pytest

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:3000").rstrip("/")
ARABIC = re.compile(r"[\u0600-\u06FF]")
TEMPLATE = Path(__file__).resolve().parents[1] / "config" / "templates" / "demo.html"
SCRIPT_SOURCE = Path(__file__).resolve().parents[1] / "ui" / "src" / "demo.ts"
SCRIPT_BUILT = Path(__file__).resolve().parents[1] / "ui" / "dist" / "demo.js"

def test_the_template_opens_in_english_and_carries_its_arabic():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert '<html lang="en" dir="ltr">' in text
    assert 'id="lang"' in text, "the switch has to be in the page itself"
    # every line the visitor reads carries its own Arabic, so the switch never leaves a gap
    assert text.count("data-ar=") >= 12
    # the client script is TypeScript now, compiled and inlined by the view; the page must inject
    # the compiled file, and the file it injects must be the one that carries the language switch
    assert "<script>{{ demo_js|safe }}</script>" in text, "the page must inline the compiled script"
    built = SCRIPT_BUILT.read_text(encoding="utf-8")
    assert 'LANG === "ar" ? "rtl" : "ltr"' in built
    assert '? "ar" : "en"' in built, "the page still has to open in English by default"
    assert SCRIPT_SOURCE.exists() and SCRIPT_BUILT.exists()
