"""纯 Python 刷题核心状态机（不依赖 Tkinter）。"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

from quiz_app.storage import ProgressStorage

MODES = ("sequential", "random_replace", "random_no_replace", "wrong_book")


@dataclass
class GradeResult:
    """单次判题结果。"""

    qid: int
    is_correct: bool
    selected: list[str]
    correct_answer: list[str]
    wrong_count: int
    removed_from_wrong_book: bool = False


class QuizEngine:
    """管理 4 种刷题模式、判题、错题本及自动持久化的状态机。"""

    def __init__(
        self,
        questions: list[dict[str, Any]],
        storage: ProgressStorage,
        rng: random.Random | None = None,
    ) -> None:
        if not questions:
            raise ValueError("题库不能为空")
        self.questions: list[dict[str, Any]] = list(questions)
        self.question_map: dict[int, dict[str, Any]] = {
            int(q["id"]): q for q in self.questions
        }
        self.all_ids: list[int] = [int(q["id"]) for q in self.questions]
        self.storage = storage
        self.rng = rng or random.Random()
        self.state: dict[str, Any] = self.storage.load()
        self._wb_just_removed: bool = False

        saved_mode = self.state.get("last_mode", "sequential")
        self.mode: str = saved_mode if saved_mode in MODES else "sequential"
        self.state["last_mode"] = self.mode

        self._sanitize_state()
        self._ensure_mode_ready(self.mode)

    def _sanitize_state(self) -> None:
        """校准加载状态中的索引与题目 ID 合法性。"""
        total = len(self.questions)

        seq = self.state["sequential"]
        seq_idx = int(seq.get("current_index", 0))
        seq["current_index"] = max(0, min(seq_idx, total - 1))

        rr = self.state["random_replace"]
        if rr.get("current_qid") not in self.question_map:
            rr["current_qid"] = None

        rnr = self.state["random_no_replace"]
        rnr["remaining_ids"] = [
            int(qid)
            for qid in rnr.get("remaining_ids", [])
            if int(qid) in self.question_map
        ]
        if rnr.get("current_qid") not in self.question_map:
            rnr["current_qid"] = None

        wb = self.state["wrong_book"]
        cleaned_wrong: list[int] = []
        for qid in wb.get("wrong_ids", []):
            int_id = int(qid)
            if int_id in self.question_map and int_id not in cleaned_wrong:
                cleaned_wrong.append(int_id)
        wb["wrong_ids"] = cleaned_wrong
        if cleaned_wrong:
            wb["current_index"] = max(
                0, min(int(wb.get("current_index", 0)), len(cleaned_wrong) - 1)
            )
        else:
            wb["current_index"] = 0

    def _ensure_mode_ready(self, mode: str) -> None:
        """确保目标模式处于可展示状态（如首次进入不放回模式时洗牌并抽首题）。"""
        if mode == "random_replace":
            rr = self.state["random_replace"]
            if rr["current_qid"] is None:
                rr["current_qid"] = self.rng.choice(self.all_ids)
        elif mode == "random_no_replace":
            rnr = self.state["random_no_replace"]
            if (
                rnr["current_qid"] is None
                and not rnr["remaining_ids"]
                and not rnr["answered"]
            ):
                pool = list(self.all_ids)
                self.rng.shuffle(pool)
                rnr["current_qid"] = pool.pop()
                rnr["remaining_ids"] = pool
        elif mode == "wrong_book":
            wb = self.state["wrong_book"]
            if wb["wrong_ids"]:
                wb["current_index"] = max(
                    0, min(wb["current_index"], len(wb["wrong_ids"]) - 1)
                )
            else:
                wb["current_index"] = 0

    def save(self) -> None:
        """保存当前完整进度。"""
        self.state["last_mode"] = self.mode
        self.storage.save(self.state)

    def set_mode(self, mode: str) -> None:
        """切换刷题模式并保存进度，保留各模式独立进度。"""
        if mode not in MODES:
            raise ValueError(f"不支持的模式: {mode}")
        self.mode = mode
        self.state["last_mode"] = mode
        self._wb_just_removed = False
        self._ensure_mode_ready(mode)
        self.save()

    def get_current_question(self) -> dict[str, Any] | None:
        """返回当前模式下的当前题目；无可用题目时返回 None。"""
        if self.mode == "sequential":
            idx = self.state["sequential"]["current_index"]
            return self.questions[idx]

        if self.mode == "random_replace":
            qid = self.state["random_replace"]["current_qid"]
            return self.question_map.get(qid) if qid is not None else None

        if self.mode == "random_no_replace":
            qid = self.state["random_no_replace"]["current_qid"]
            return self.question_map.get(qid) if qid is not None else None

        if self.mode == "wrong_book":
            wb = self.state["wrong_book"]
            wrong_ids = wb["wrong_ids"]
            if not wrong_ids:
                return None
            idx = max(0, min(wb["current_index"], len(wrong_ids) - 1))
            wb["current_index"] = idx
            return self.question_map.get(wrong_ids[idx])

        return None

    def get_wrong_count(self, qid: int) -> int:
        """查询指定题目的累计答错次数。"""
        return int(self.state["wrong_book"]["wrong_counts"].get(str(qid), 0))

    def submit_answer(self, selected_keys: list[str] | set[str] | tuple[str, ...]) -> GradeResult:
        """提交当前题目答案，进行判题、错题本更新并持久化保存。"""
        question = self.get_current_question()
        if question is None:
            raise ValueError("当前没有可作答的题目")

        qid = int(question["id"])
        qid_str = str(qid)
        selected = sorted(
            {str(k).strip().upper() for k in selected_keys if str(k).strip()}
        )
        correct_answer = sorted(str(k).strip().upper() for k in question["answer"])
        is_correct = selected == correct_answer

        # 记录当前模式作答情况
        if self.mode == "sequential":
            self.state["sequential"]["answered"][qid_str] = {
                "selected": selected,
                "is_correct": is_correct,
            }
        elif self.mode == "random_replace":
            rr = self.state["random_replace"]
            rr["total_answered"] = int(rr.get("total_answered", 0)) + 1
            if is_correct:
                rr["total_correct"] = int(rr.get("total_correct", 0)) + 1
        elif self.mode == "random_no_replace":
            self.state["random_no_replace"]["answered"][qid_str] = {
                "selected": selected,
                "is_correct": is_correct,
            }

        wb = self.state["wrong_book"]
        removed = False

        if not is_correct:
            if qid not in wb["wrong_ids"]:
                wb["wrong_ids"].append(qid)
            wb["wrong_counts"][qid_str] = int(wb["wrong_counts"].get(qid_str, 0)) + 1
            self._wb_just_removed = False
        else:
            if self.mode == "wrong_book" and wb.get("auto_remove_on_correct", True):
                if qid in wb["wrong_ids"]:
                    wb["wrong_ids"].remove(qid)
                    removed = True
                    if wb["wrong_ids"]:
                        wb["current_index"] = min(
                            wb["current_index"], len(wb["wrong_ids"]) - 1
                        )
                        self._wb_just_removed = True
                    else:
                        wb["current_index"] = 0
                        self._wb_just_removed = False

        wrong_count = int(wb["wrong_counts"].get(qid_str, 0))
        self.save()

        return GradeResult(
            qid=qid,
            is_correct=is_correct,
            selected=selected,
            correct_answer=correct_answer,
            wrong_count=wrong_count,
            removed_from_wrong_book=removed,
        )

    def next_question(self) -> dict[str, Any] | None:
        """切换到下一题并持久化保存。"""
        if self.mode == "sequential":
            seq = self.state["sequential"]
            if seq["current_index"] < len(self.questions) - 1:
                seq["current_index"] += 1
            self.save()
            return self.get_current_question()

        if self.mode == "random_replace":
            rr = self.state["random_replace"]
            cur = rr.get("current_qid")
            if len(self.all_ids) > 1 and cur in self.all_ids:
                candidates = [x for x in self.all_ids if x != cur]
                rr["current_qid"] = self.rng.choice(candidates)
            else:
                rr["current_qid"] = self.rng.choice(self.all_ids)
            self.save()
            return self.get_current_question()

        if self.mode == "random_no_replace":
            rnr = self.state["random_no_replace"]
            if rnr["remaining_ids"]:
                rnr["current_qid"] = rnr["remaining_ids"].pop()
            else:
                rnr["current_qid"] = None
            self.save()
            return self.get_current_question()

        if self.mode == "wrong_book":
            wb = self.state["wrong_book"]
            if not wb["wrong_ids"]:
                wb["current_index"] = 0
                self._wb_just_removed = False
                self.save()
                return None
            if self._wb_just_removed:
                self._wb_just_removed = False
                wb["current_index"] = min(
                    wb["current_index"], len(wb["wrong_ids"]) - 1
                )
            elif wb["current_index"] < len(wb["wrong_ids"]) - 1:
                wb["current_index"] += 1
            self.save()
            return self.get_current_question()

        return None

    def prev_question(self) -> dict[str, Any] | None:
        """切换到上一题并持久化保存（顺序模式与错题本有效）。"""
        if self.mode == "sequential":
            seq = self.state["sequential"]
            if seq["current_index"] > 0:
                seq["current_index"] -= 1
            self.save()
            return self.get_current_question()

        if self.mode == "wrong_book":
            self._wb_just_removed = False
            wb = self.state["wrong_book"]
            if wb["wrong_ids"] and wb["current_index"] > 0:
                wb["current_index"] -= 1
            self.save()
            return self.get_current_question()

        return self.get_current_question()

    def jump_to(self, index: int) -> dict[str, Any] | None:
        """顺序模式下跳转到指定的 0-based 题号索引。"""
        if not (0 <= index < len(self.questions)):
            raise IndexError(f"题号索引越界: {index}（有效范围 0..{len(self.questions) - 1}）")
        self.state["sequential"]["current_index"] = index
        if self.mode != "sequential":
            self.mode = "sequential"
            self.state["last_mode"] = "sequential"
        self.save()
        return self.get_current_question()

    def remove_from_wrong_book(self, qid: int) -> bool:
        """手动将指定题目移出错题本并保存。"""
        wb = self.state["wrong_book"]
        if qid not in wb["wrong_ids"]:
            return False
        removed_pos = wb["wrong_ids"].index(qid)
        wb["wrong_ids"].remove(qid)
        if wb["wrong_ids"]:
            if removed_pos < wb["current_index"]:
                wb["current_index"] -= 1
            if wb["current_index"] >= len(wb["wrong_ids"]):
                wb["current_index"] = len(wb["wrong_ids"]) - 1
        else:
            wb["current_index"] = 0
        self._wb_just_removed = False
        self.save()
        return True

    def set_auto_remove_on_correct(self, enabled: bool) -> None:
        """设置错题本模式下答对是否自动移出。"""
        self.state["wrong_book"]["auto_remove_on_correct"] = bool(enabled)
        self.save()

    def reset_mode(self, mode: str | None = None) -> None:
        """重置指定模式（默认当前模式）的进度并保存。"""
        target = mode or self.mode
        if target not in MODES:
            raise ValueError(f"不支持的模式: {target}")

        if target == "sequential":
            self.state["sequential"] = {
                "current_index": 0,
                "answered": {},
            }
        elif target == "random_replace":
            self.state["random_replace"] = {
                "current_qid": self.rng.choice(self.all_ids),
                "total_answered": 0,
                "total_correct": 0,
            }
        elif target == "random_no_replace":
            prev_round = int(self.state["random_no_replace"].get("round", 1))
            pool = list(self.all_ids)
            self.rng.shuffle(pool)
            first_qid = pool.pop() if pool else None
            self.state["random_no_replace"] = {
                "remaining_ids": pool,
                "current_qid": first_qid,
                "answered": {},
                "round": prev_round + 1,
            }
        elif target == "wrong_book":
            auto_rm = bool(
                self.state["wrong_book"].get("auto_remove_on_correct", True)
            )
            self.state["wrong_book"] = {
                "wrong_ids": [],
                "wrong_counts": {},
                "current_index": 0,
                "auto_remove_on_correct": auto_rm,
            }
            self._wb_just_removed = False

        self.save()

    def get_mode_stats(self, mode: str | None = None) -> dict[str, Any]:
        """返回指定模式（默认当前模式）的统计与进度摘要。"""
        target = mode or self.mode
        total = len(self.questions)
        wb = self.state["wrong_book"]
        wrong_book_count = len(wb["wrong_ids"])

        if target == "sequential":
            seq = self.state["sequential"]
            answered = seq["answered"]
            answered_count = len(answered)
            correct_count = sum(
                1 for v in answered.values() if isinstance(v, dict) and v.get("is_correct")
            )
            accuracy = (correct_count / answered_count) if answered_count else 0.0
            idx = seq["current_index"]
            return {
                "mode": "sequential",
                "total_questions": total,
                "wrong_book_count": wrong_book_count,
                "current_index": idx,
                "current_position": idx + 1,
                "answered_count": answered_count,
                "correct_count": correct_count,
                "accuracy": accuracy,
            }

        if target == "random_replace":
            rr = self.state["random_replace"]
            total_ans = int(rr.get("total_answered", 0))
            total_cor = int(rr.get("total_correct", 0))
            accuracy = (total_cor / total_ans) if total_ans else 0.0
            return {
                "mode": "random_replace",
                "total_questions": total,
                "wrong_book_count": wrong_book_count,
                "total_answered": total_ans,
                "total_correct": total_cor,
                "accuracy": accuracy,
            }

        if target == "random_no_replace":
            rnr = self.state["random_no_replace"]
            answered = rnr["answered"]
            answered_count = len(answered)
            correct_count = sum(
                1 for v in answered.values() if isinstance(v, dict) and v.get("is_correct")
            )
            remaining_count = len(rnr["remaining_ids"]) + (
                1 if rnr["current_qid"] is not None else 0
            )
            completed_in_round = total - remaining_count
            accuracy = (correct_count / answered_count) if answered_count else 0.0
            return {
                "mode": "random_no_replace",
                "total_questions": total,
                "wrong_book_count": wrong_book_count,
                "round": int(rnr.get("round", 1)),
                "answered_count": answered_count,
                "correct_count": correct_count,
                "remaining_count": remaining_count,
                "completed_in_round": completed_in_round,
                "accuracy": accuracy,
            }

        if target == "wrong_book":
            idx = wb["current_index"] if wrong_book_count else 0
            return {
                "mode": "wrong_book",
                "total_questions": total,
                "wrong_book_count": wrong_book_count,
                "current_index": idx,
                "current_position": (idx + 1) if wrong_book_count else 0,
                "auto_remove_on_correct": bool(wb.get("auto_remove_on_correct", True)),
            }

        raise ValueError(f"不支持的模式: {target}")
