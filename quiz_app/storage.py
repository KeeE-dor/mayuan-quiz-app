"""刷题进度与错题本原子持久化存储模块。"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

def _default_progress_path() -> Path:
    """开发模式存放在 quiz_app/data/progress.json；打包 exe 后存放在 exe 同级目录以防临时目录丢失进度。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "progress.json"
    return Path(__file__).resolve().parent / "data" / "progress.json"


DEFAULT_PROGRESS_PATH = _default_progress_path()


def default_progress() -> dict[str, Any]:
    """返回干净的默认刷题进度状态。"""
    return {
        "last_mode": "sequential",
        "theme": "light",
        "sequential": {
            "current_index": 0,
            "answered": {},
        },
        "random_replace": {
            "current_qid": None,
            "total_answered": 0,
            "total_correct": 0,
        },
        "random_no_replace": {
            "remaining_ids": [],
            "current_qid": None,
            "answered": {},
            "round": 1,
        },
        "wrong_book": {
            "wrong_ids": [],
            "wrong_counts": {},
            "current_index": 0,
            "auto_remove_on_correct": True,
        },
    }


def _merge_with_defaults(raw: Any) -> dict[str, Any]:
    """将读取到的 JSON 与默认结构合并，确保缺失字段不引发 KeyError。"""
    base = default_progress()
    if not isinstance(raw, dict):
        return base

    if isinstance(raw.get("last_mode"), str):
        base["last_mode"] = raw["last_mode"]
    if raw.get("theme") in ("light", "dark"):
        base["theme"] = raw["theme"]

    for section in ("sequential", "random_replace", "random_no_replace", "wrong_book"):
        if isinstance(raw.get(section), dict):
            for k, default_val in base[section].items():
                if k in raw[section] and isinstance(
                    raw[section][k], type(default_val)
                ) or (default_val is None and k in raw[section]):
                    base[section][k] = copy.deepcopy(raw[section][k])
    return base


class ProgressStorage:
    """基于临时文件 + os.replace() 原子写入的 JSON 进度管理器。"""

    def __init__(self, path: str | Path = DEFAULT_PROGRESS_PATH) -> None:
        self.path = Path(path)
        self.last_saved_at: str | None = None

    def load(self) -> dict[str, Any]:
        """读取进度文件；文件不存在或损坏时返回干净默认状态。"""
        if not self.path.exists():
            return default_progress()
        try:
            text = self.path.read_text(encoding="utf-8")
            data = json.loads(text)
            return _merge_with_defaults(data)
        except Exception:
            return default_progress()

    def save(self, state: dict[str, Any]) -> None:
        """通过同目录临时文件 + os.replace 原子落盘。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state, ensure_ascii=False, indent=2)
        tmp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self.path.parent),
                prefix=".progress_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = tmp_file.name
                tmp_file.write(payload)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, str(self.path))
            self.last_saved_at = datetime.now().strftime("%H:%M:%S")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
