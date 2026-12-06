"""Otomatik güncellemelerin durum kaydı (``ayarlar/otomatik_durum.json``; kalıcıdır)."""

from __future__ import annotations

import json
import os


def _path(data_dir: str) -> str:
    return os.path.join(data_dir, "ayarlar", "otomatik_durum.json")


def load(data_dir: str) -> dict:
    try:
        with open(_path(data_dir), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save(data_dir: str, key: str, value: dict) -> None:
    d = load(data_dir)
    d[key] = value
    os.makedirs(os.path.dirname(_path(data_dir)), exist_ok=True)
    with open(_path(data_dir), "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)
