"""CHANGELOG.md dosyasını bist/changelog.py'den üretir: python tools/make_changelog.py"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from bist import changelog  # noqa: E402

out = pathlib.Path(__file__).parents[1] / "CHANGELOG.md"
out.write_text(changelog.to_markdown(), encoding="utf-8")
print(out)
