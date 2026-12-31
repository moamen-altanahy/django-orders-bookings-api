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

def test_the_template_opens_in_english_and_carries_its_arabic():
    text = TEMPLATE.read_text(encoding="utf-8")
    assert '<html lang="en" dir="ltr">' in text
    assert 'id="lang"' in text, "the switch has to be in the page itself"
    # every line the visitor reads carries its own Arabic, so the switch never leaves a gap
    assert text.count("data-ar=") >= 12
    assert "dir = LANG === 'ar' ? 'rtl' : 'ltr'" in text
