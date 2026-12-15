"""《马克思主义基本原理》客观题刷题小程序启动入口。"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# 支持直接运行 `python quiz_app/main.py` 时正确解析 `quiz_app` 包路径
APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from quiz_app.app import QuizApp
from quiz_app.engine import QuizEngine
from quiz_app.storage import DEFAULT_PROGRESS_PATH, ProgressStorage


def get_default_questions_path() -> Path:
    """获取默认题库 JSON 路径，兼容源码运行与 PyInstaller 单文件打包模式。"""
    if getattr(sys, "frozen", False):
        bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        return bundle_dir / "quiz_app" / "data" / "questions.json"
    return APP_DIR / "data" / "questions.json"


def ensure_questions(
    pdf_path: str | Path | None = None,
    questions_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """确保 JSON 题库存在（源码模式下缺失时自动解析 PDF 生成）并返回题目列表。"""
    q_file = Path(questions_path) if questions_path is not None else get_default_questions_path()
    if q_file.exists():
        data = json.loads(q_file.read_text(encoding="utf-8"))
        if isinstance(data, list) and len(data) == 286:
            return data

    # 仅在题库缺失或损坏时延迟导入 pymupdf 解析器，避免打包 exe 强依赖 pymupdf
    from quiz_app.parse_pdf import DEFAULT_PDF_PATH, parse_pdf

    src_pdf = Path(pdf_path) if pdf_path is not None else DEFAULT_PDF_PATH
    return parse_pdf(pdf_path=src_pdf, output_path=q_file)


def main() -> None:
    """加载题库与本地进度，启动 Tkinter 桌面刷题窗口。"""
    questions = ensure_questions()
    storage = ProgressStorage(DEFAULT_PROGRESS_PATH)
    engine = QuizEngine(questions, storage)
    app = QuizApp(engine)
    app.run()


if __name__ == "__main__":
    main()
