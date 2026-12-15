"""解析《马克思主义基本原理》客观题 PDF 为结构化 JSON 题库。"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pymupdf

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PDF_PATH = ROOT_DIR / "马原客观题汇总（2025.10修订)(2).pdf"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "data" / "questions.json"

LETTERS = ("A", "B", "C", "D", "E")

# 页码行：如 "1 / 60"、"39/60"
_PAGE_FOOTER_RE = re.compile(r"^\d+\s*/\s*60$")

# 题型标签（含全角/半角方括号）
_TAG_FULL_RE = re.compile(r"[\[［]\s*(单|多)\s*选\s*题\s*[\]］]")
_TAG_PREFIX_RE = re.compile(r"[\[［]\s*(?:单|多|单选|多选|单选题|多选题)?\s*$")
_TAG_SUFFIX_RE = re.compile(r"^\s*(?:单选题|多选题|选题|题)?\s*[\]］]")
_TAG_SPLIT_LOOKAHEAD_RE = re.compile(r"(?=[\[［]\s*(?:单|多)\s*选\s*题\s*[\]］])")

# 题干中的答案括号：仅包含 A-E 字母及常见分隔符（空白、逗号、顿号）
_ANSWER_PAREN_RE = re.compile(
    r"[（(]\s*([A-Ea-e](?:[\s,，、]*[A-Ea-e])*)\s*[）)]"
)

# 触及右边界触发末选项跨行合并的阈值
RIGHT_MARGIN_THRESHOLD = 504.5


def _join_cjk_lines(parts: list[str]) -> str:
    """智能拼接多行文本：中文字符间直接相连，英文/数字边界保留单空格。"""
    cleaned = [p.strip() for p in parts if p and p.strip()]
    if not cleaned:
        return ""
    result = cleaned[0]
    for nxt in cleaned[1:]:
        if re.search(r"[A-Za-z0-9]$", result) and re.match(r"^[A-Za-z0-9]", nxt):
            result = f"{result} {nxt}"
        else:
            result = f"{result}{nxt}"
    return result


def _extract_raw_lines(pdf_path: Path) -> list[dict[str, Any]]:
    """逐页提取文本行及其水平边界 bbox[0], bbox[2]，过滤空行与页码行。"""
    doc = pymupdf.open(str(pdf_path))
    raw_lines: list[dict[str, Any]] = []
    try:
        for page_idx, page in enumerate(doc):
            page_num = page_idx + 1
            page_dict = page.get_text("dict")
            blocks = [
                b
                for b in page_dict.get("blocks", [])
                if b.get("type") == 0 and "lines" in b
            ]
            blocks.sort(key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1)))
            for block in blocks:
                lines = sorted(
                    block["lines"],
                    key=lambda ln: (round(ln["bbox"][1], 1), round(ln["bbox"][0], 1)),
                )
                for line in lines:
                    spans = line.get("spans", [])
                    text = "".join(s.get("text", "") for s in spans).strip()
                    if not text:
                        continue
                    if _PAGE_FOOTER_RE.match(text):
                        continue
                    raw_lines.append(
                        {
                            "page": page_num,
                            "text": text,
                            "x0": float(line["bbox"][0]),
                            "x2": float(line["bbox"][2]),
                        }
                    )
    finally:
        doc.close()
    return raw_lines


def _normalize_lines(raw_lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """合并跨行折断的 [单选题]/[多选题] 标签并统一括号格式。"""
    merged: list[dict[str, Any]] = []
    i = 0
    n = len(raw_lines)
    while i < n:
        cur = dict(raw_lines[i])
        while i + 1 < n and _TAG_PREFIX_RE.search(cur["text"]):
            nxt = raw_lines[i + 1]
            if _TAG_SUFFIX_RE.match(nxt["text"]):
                cur["text"] = f"{cur['text'].rstrip()}{nxt['text'].lstrip()}"
                cur["x2"] = nxt["x2"]
                i += 1
            else:
                break
        # 统一全角标签括号为半角 [单选题] / [多选题]
        cur["text"] = _TAG_FULL_RE.sub(lambda m: f"[{m.group(1)}选题]", cur["text"])
        merged.append(cur)
        i += 1
    return merged


def _extract_options_from_line(
    text: str, start_idx: int
) -> list[tuple[str, str]]:
    """从单行文本中按顺序提取从 LETTERS[start_idx] 开始的一个或多个选项。"""
    if start_idx >= len(LETTERS):
        return []

    first_letter = LETTERS[start_idx]
    first_pat = re.compile(
        rf"^\s*{first_letter}\s*[\.\．、\)）]\s*"
    )
    first_match = first_pat.match(text)
    if not first_match:
        return []

    extracted: list[tuple[str, str]] = []
    cur_letter_idx = start_idx
    cursor = first_match.end()

    while cur_letter_idx < len(LETTERS):
        cur_letter = LETTERS[cur_letter_idx]
        next_idx = cur_letter_idx + 1
        if next_idx < len(LETTERS):
            next_letter = LETTERS[next_idx]
            next_pat = re.compile(
                rf"(?:\s+|(?<=[\u4e00-\u9fff）。”；，、])){next_letter}\s*[\.\．、\)）]\s*"
            )
            next_match = next_pat.search(text, pos=cursor)
        else:
            next_match = None

        if next_match:
            val = text[cursor : next_match.start()].strip()
            extracted.append((cur_letter, val))
            cursor = next_match.end()
            cur_letter_idx = next_idx
        else:
            val = text[cursor:].strip()
            extracted.append((cur_letter, val))
            break

    return extracted


def _finalize_question(q_draft: dict[str, Any], qid: int) -> dict[str, Any]:
    """整理单道题目的题干、题型、选项与标准答案。"""
    raw_stem = _join_cjk_lines(q_draft["stem_lines"])
    explicit_type = q_draft.get("explicit_type")
    if explicit_type is None:
        if "[单选题]" in raw_stem:
            explicit_type = "single"
        elif "[多选题]" in raw_stem:
            explicit_type = "multiple"

    # 剥离题首可选序号与任意位置的 [单选题]/[多选题] 标签
    raw_stem = re.sub(r"^\d+\s*[\.\、\s]*", "", raw_stem)
    raw_stem = _TAG_FULL_RE.sub("", raw_stem).strip()

    extracted_letters: list[str] = []
    matches = list(_ANSWER_PAREN_RE.finditer(raw_stem))
    if matches:
        last_match = matches[-1]
        for ch in re.findall(r"[A-Ea-e]", last_match.group(1).upper()):
            if ch not in extracted_letters:
                extracted_letters.append(ch)
        display_stem = (
            raw_stem[: last_match.start()] + "（    ）" + raw_stem[last_match.end() :]
        ).strip()
    else:
        display_stem = raw_stem.strip()
    answer = sorted(extracted_letters)

    if explicit_type in ("single", "multiple"):
        q_type = explicit_type
    else:
        # 缺失标签时按答案字母数量推断（>1 为 multiple，否则 single）
        q_type = "multiple" if len(answer) > 1 else "single"

    options: dict[str, str] = {}
    for key in LETTERS:
        if key in q_draft["options_parts"]:
            options[key] = _join_cjk_lines(q_draft["options_parts"][key])

    return {
        "id": qid,
        "type": q_type,
        "stem": display_stem,
        "options": options,
        "answer": answer,
        "source_page": q_draft["source_page"],
    }


def _new_question_draft(line: dict[str, Any]) -> dict[str, Any]:
    text = line["text"]
    explicit_type: str | None = None
    if "[单选题]" in text:
        explicit_type = "single"
    elif "[多选题]" in text:
        explicit_type = "multiple"
    return {
        "explicit_type": explicit_type,
        "stem_lines": [text],
        "options_parts": {},
        "option_order": [],
        "last_opt_x2": 0.0,
        "source_page": line["page"],
    }


def parse_pdf(
    pdf_path: str | Path = DEFAULT_PDF_PATH,
    output_path: str | Path = DEFAULT_OUTPUT_PATH,
) -> list[dict[str, Any]]:
    """解析 PDF 题库并写入 JSON 文件，同时执行严格数据完整性校验。"""
    pdf_file = Path(pdf_path)
    out_file = Path(output_path)

    raw_lines = _extract_raw_lines(pdf_file)
    lines = _normalize_lines(raw_lines)

    drafts: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in lines:
        text = line["text"]
        has_tag = ("[单选题]" in text) or ("[多选题]" in text)

        if current is None:
            current = _new_question_draft(line)
            continue

        num_opts = len(current["option_order"])

        # 尚未开始解析选项：尝试匹配 A. 开头，否则继续拼接题干
        if num_opts == 0:
            opts = _extract_options_from_line(text, 0)
            if opts:
                for k, v in opts:
                    current["options_parts"][k] = [v]
                    current["option_order"].append(k)
                current["last_opt_x2"] = line["x2"]
            else:
                current["stem_lines"].append(text)
                if current["explicit_type"] is None:
                    if "[单选题]" in text:
                        current["explicit_type"] = "single"
                    elif "[多选题]" in text:
                        current["explicit_type"] = "multiple"
            continue

        # 已有部分选项（如 A..C），优先检查是否为后续选项（B/C/D/E）
        opts = _extract_options_from_line(text, num_opts)
        if opts:
            for k, v in opts:
                current["options_parts"][k] = [v]
                current["option_order"].append(k)
            current["last_opt_x2"] = line["x2"]
            continue

        # 已有至少 4 个选项（ABCD 或 ABCDE）：判断是否为末选项右边界折行续接，还是新题干
        if num_opts >= 4:
            is_right_margin_wrap = (
                current["last_opt_x2"] >= RIGHT_MARGIN_THRESHOLD
                and not has_tag
                and not _ANSWER_PAREN_RE.search(text)
            )
            if is_right_margin_wrap:
                last_key = current["option_order"][-1]
                current["options_parts"][last_key].append(text)
                current["last_opt_x2"] = line["x2"]
            else:
                drafts.append(current)
                current = _new_question_draft(line)
        else:
            # 尚不足 4 个选项时的普通选项内折行
            last_key = current["option_order"][-1]
            current["options_parts"][last_key].append(text)
            current["last_opt_x2"] = line["x2"]

    if current is not None:
        drafts.append(current)

    questions = [_finalize_question(d, idx + 1) for idx, d in enumerate(drafts)]

    # 严格断言校验
    assert len(questions) == 286, f"题目总数应为 286，实际解析为 {len(questions)}"
    single_count = sum(1 for q in questions if q["type"] == "single")
    multiple_count = sum(1 for q in questions if q["type"] == "multiple")
    assert single_count == 106, f"单选题应为 106 道，实际为 {single_count}"
    assert multiple_count == 180, f"多选题应为 180 道，实际为 {multiple_count}"

    for q in questions:
        assert isinstance(q["stem"], str) and q["stem"].strip(), (
            f"第 {q['id']} 题题干为空"
        )
        keys = list(q["options"].keys())
        assert keys in (["A", "B", "C", "D"], ["A", "B", "C", "D", "E"]), (
            f"第 {q['id']} 题选项键异常: {keys}"
        )
        assert all(
            isinstance(v, str) and v.strip() for v in q["options"].values()
        ), f"第 {q['id']} 题存在空选项: {q['options']}"
        assert len(q["answer"]) >= 1, f"第 {q['id']} 题答案为空"
        assert all(a in q["options"] for a in q["answer"]), (
            f"第 {q['id']} 题答案 {q['answer']} 超出选项范围 {keys}"
        )
        if q["type"] == "single":
            assert len(q["answer"]) == 1, (
                f"第 {q['id']} 题为单选题但答案有多个: {q['answer']}"
            )
        else:
            assert len(q["answer"]) >= 2, (
                f"第 {q['id']} 题为多选题但答案不足 2 个: {q['answer']}"
            )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(
        json.dumps(questions, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return questions


if __name__ == "__main__":
    in_pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PDF_PATH
    out_json = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUTPUT_PATH
    parsed = parse_pdf(in_pdf, out_json)
    s_cnt = sum(1 for q in parsed if q["type"] == "single")
    m_cnt = sum(1 for q in parsed if q["type"] == "multiple")
    print(f"解析完成：共 {len(parsed)} 题（单选 {s_cnt} 题，多选 {m_cnt} 题）-> {out_json}")
