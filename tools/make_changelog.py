"""CHANGELOG.md dosyasını bist/changelog.py'den üretir ve README'deki sürüm satırını günceller:
python tools/make_changelog.py"""
import pathlib
import re
import sys

root = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(root))
from bist import changelog  # noqa: E402

out = root / "CHANGELOG.md"
out.write_text(changelog.to_markdown(), encoding="utf-8")
readme = root / "README.md"
t = readme.read_text(encoding="utf-8")
t2 = re.sub(r"\*\*Sürüm [0-9.]+\*\*", f"**Sürüm {changelog.current_version()}**", t, count=1)
if t2 != t:
    readme.write_text(t2, encoding="utf-8")
print(out)
