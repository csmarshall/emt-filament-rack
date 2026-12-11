"""The built site holds everything the page asks for."""
import json

from tools import build_site


def test_site_is_complete(tmp_path) -> None:
    build_site.build(tmp_path)
    parts = json.loads((tmp_path / "models" / "parts.json").read_text())
    assert all((tmp_path / part["stl"]).is_file() for part in parts.values())
    for name in ("rack/web.py", "rack/model.py", "rack/place.py", "rack/report.py", "index.html", "app.js", "style.css",
                 "DISCLAIMER.md", "LICENSE.md"):
        assert (tmp_path / name).is_file(), name
    page = (tmp_path / "index.html").read_text()
    assert "matttheamateur" in page and "CC BY-SA 4.0" in page and 'href="DISCLAIMER.md"' in page
