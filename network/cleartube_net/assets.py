"""Locate the shared page scripts in extension/src (repo checkout or frozen exe)."""
from __future__ import annotations

import functools
import sys
from pathlib import Path


def extension_src() -> Path:
    candidates = []
    if hasattr(sys, "_MEIPASS"):  # PyInstaller bundle
        candidates.append(Path(sys._MEIPASS) / "extension" / "src")
    here = Path(__file__).resolve().parent
    candidates += [here / "extension" / "src", here.parent.parent / "extension" / "src"]
    for c in candidates:
        if (c / "inject.js").is_file():
            return c
    raise FileNotFoundError("ClearTube page scripts not found (expected extension/src)")


@functools.cache
def page_assets() -> tuple[str, tuple[str, ...]]:
    """(css, scripts) injected into YouTube pages, in load order."""
    src = extension_src()
    read = lambda name: (src / name).read_text(encoding="utf-8")
    # "</" can't appear inside an inline <script>; none of our files need it.
    scripts = tuple(read(n).replace("</", "<\\/") for n in ("inject.js", "content.js"))
    return read("content.css"), scripts
