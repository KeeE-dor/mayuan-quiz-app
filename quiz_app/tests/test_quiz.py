"""《马克思主义基本原理》客观题刷题小程序完整自动化测试套件。"""

from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

from quiz_app.engine import QuizEngine
from quiz_app.main import ensure_questions
from quiz_app.parse_pdf import DEFAULT_OUTPUT_PATH, DEFAULT_PDF_PATH, parse_pdf
from quiz_app.storage import ProgressStorage


class TestParsePdf(unittest.TestCase):
    """验证 PDF 题库解析的完整性与边界处理。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.questions = parse_pdf(DEFAULT_PDF_PATH, DEFAULT_OUTPUT_PATH)

    def test_total_and_type_counts(self) -> None:
        self.assertTrue(DEFAULT_OUTPUT_PATH.exists())
        self.assertEqual(len(self.questions), 286)
        singles = [q for q in self.questions if q["type"] == "single"]
        multiples = [q for q in self.questions if q["type"] == "multiple"]
        self.assertEqual(len(singles), 106)
        self.assertEqual(len(multiples), 180)

    def test_first_and_last_questions(self) -> None:
        q1 = self.questions[0]
        self.assertEqual(q1["id"], 1)
        self.assertEqual(q1["source_page"], 1)
        self.assertIn("（    ）", q1["stem"])
        self.assertTrue(all(a in q1["options"] for a in q1["answer"]))

        q286 = self.questions[-1]
        self.assertEqual(q286["id"], 286)
        self.assertEqual(q286["source_page"], 59)
        self.assertTrue(q286["stem"].strip())
        self.assertTrue(all(a in q286["options"] for a in q286["answer"]))

    def test_page39_missing_tag_multiple_choice(self) -> None:
        matches = [
            q for q in self.questions if "商品经济的发展阶段有" in q["stem"]
        ]
        self.assertEqual(len(matches), 1)
        q = matches[0]
        self.assertEqual(q["source_page"], 39)
        self.assertEqual(q["type"], "multiple")
        self.assertEqual(q["answer"], ["A", "B"])
        self.assertIn("（    ）", q["stem"])

    def test_six_right_margin_wrapped_last_option_questions(self) -> None:
        wrapped_ids = (38, 52, 76, 150, 157, 218)
        for qid in wrapped_ids:
            q = self.questions[qid - 1]
            self.assertEqual(q["id"], qid)
            last_opt_key = sorted(q["options"].keys())[-1]
            self.assertTrue(
                len(q["options"][last_opt_key]) >= 4,
                f"第 {qid} 题末选项过短，疑似未合并续行: {q['options'][last_opt_key]}",
            )
            # 验证紧随其后的下一题题干完整未被吞并
            nxt = self.questions[qid]
            self.assertEqual(nxt["id"], qid + 1)
            self.assertIn("（    ）", nxt["stem"])


class TestQuizEngineAndStorage(unittest.TestCase):
    """验证 4 种刷题模式、判题、错题本及持久化恢复。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.questions = ensure_questions(DEFAULT_PDF_PATH, DEFAULT_OUTPUT_PATH)

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.progress_path = Path(self.tmp_dir.name) / "progress.json"
        self.storage = ProgressStorage(self.progress_path)
        self.engine = QuizEngine(
            self.questions, self.storage, rng=random.Random(2026)
        )

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_sequential_navigation_jump_and_reset(self) -> None:
        self.assertEqual(self.engine.mode, "sequential")
        self.assertEqual(self.engine.get_current_question()["id"], 1)

        # 首题时上一题保持在第 1 题
        self.engine.prev_question()
        self.assertEqual(self.engine.get_current_question()["id"], 1)

        # 前进与后退
        self.engine.next_question()
        self.assertEqual(self.engine.get_current_question()["id"], 2)
        self.engine.prev_question()
        self.assertEqual(self.engine.get_current_question()["id"], 1)

        # 跳题与末题边界
        self.engine.jump_to(285)
        self.assertEqual(self.engine.get_current_question()["id"], 286)
        self.engine.next_question()
        self.assertEqual(self.engine.get_current_question()["id"], 286)

        with self.assertRaises(IndexError):
            self.engine.jump_to(286)

        # 提交一题后重置顺序模式
        q286 = self.engine.get_current_question()
        self.engine.submit_answer(q286["answer"])
        self.engine.reset_mode("sequential")
        self.assertEqual(self.engine.get_current_question()["id"], 1)
        self.assertEqual(self.engine.get_mode_stats("sequential")["answered_count"], 0)

    def test_random_replace_mode(self) -> None:
        self.engine.set_mode("random_replace")
        q = self.engine.get_current_question()
        self.assertIsNotNone(q)

        res1 = self.engine.submit_answer(q["answer"])
        self.assertTrue(res1.is_correct)

        self.engine.next_question()
        q2 = self.engine.get_current_question()
        self.assertIsNotNone(q2)
        wrong_choice = ["A"] if q2["answer"] != ["A"] else ["B"]
        res2 = self.engine.submit_answer(wrong_choice)
        self.assertFalse(res2.is_correct)

        stats = self.engine.get_mode_stats("random_replace")
        self.assertEqual(stats["total_answered"], 2)
        self.assertEqual(stats["total_correct"], 1)

    def test_random_no_replace_full_round_and_round_two(self) -> None:
        self.engine.set_mode("random_no_replace")
        seen_ids: list[int] = []

        for _ in range(286):
            q = self.engine.get_current_question()
            self.assertIsNotNone(q)
            seen_ids.append(q["id"])
            self.engine.submit_answer(q["answer"])
            self.engine.next_question()

        # 零重复抽完 286 题
        self.assertEqual(len(seen_ids), 286)
        self.assertEqual(len(set(seen_ids)), 286)

        # 本轮完成状态
        self.assertIsNone(self.engine.get_current_question())
        stats_r1 = self.engine.get_mode_stats("random_no_replace")
        self.assertEqual(stats_r1["round"], 1)
        self.assertEqual(stats_r1["remaining_count"], 0)
        self.assertEqual(stats_r1["answered_count"], 286)

        # 开启第 2 轮
        self.engine.reset_mode("random_no_replace")
        stats_r2 = self.engine.get_mode_stats("random_no_replace")
        self.assertEqual(stats_r2["round"], 2)
        self.assertEqual(stats_r2["remaining_count"], 286)
        self.assertIsNotNone(self.engine.get_current_question())

    def test_grading_and_wrong_book_lifecycle(self) -> None:
        single_q = next(q for q in self.questions if q["type"] == "single")
        multi_q = next(q for q in self.questions if q["type"] == "multiple")

        # 单选判错 -> 自动进错题本
        self.engine.jump_to(single_q["id"] - 1)
        wrong_single = ["A"] if single_q["answer"] != ["A"] else ["B"]
        g1 = self.engine.submit_answer(wrong_single)
        self.assertFalse(g1.is_correct)
        self.assertEqual(g1.wrong_count, 1)
        self.assertIn(single_q["id"], self.engine.state["wrong_book"]["wrong_ids"])

        # 多选漏选 / 多选判错
        self.engine.jump_to(multi_q["id"] - 1)
        under_select = [multi_q["answer"][0]]
        g2 = self.engine.submit_answer(under_select)
        self.assertFalse(g2.is_correct)
        self.assertEqual(g2.wrong_count, 1)

        over_select = sorted(set(multi_q["options"].keys()))
        if over_select != sorted(multi_q["answer"]):
            g3 = self.engine.submit_answer(over_select)
            self.assertFalse(g3.is_correct)
            self.assertEqual(g3.wrong_count, 2)

        # 多选乱序全对判对
        reversed_ans = list(reversed(multi_q["answer"]))
        g4 = self.engine.submit_answer(reversed_ans)
        self.assertTrue(g4.is_correct)

        # 错题本模式下答对自动移出
        self.engine.set_mode("wrong_book")
        self.engine.set_auto_remove_on_correct(True)
        cur_wb_q = self.engine.get_current_question()
        self.assertEqual(cur_wb_q["id"], single_q["id"])
        g_wb = self.engine.submit_answer(cur_wb_q["answer"])
        self.assertTrue(g_wb.is_correct)
        self.assertTrue(g_wb.removed_from_wrong_book)
        self.assertNotIn(single_q["id"], self.engine.state["wrong_book"]["wrong_ids"])

        # 手动移出错题本
        removed = self.engine.remove_from_wrong_book(multi_q["id"])
        self.assertTrue(removed)
        self.assertIsNone(self.engine.get_current_question())

    def test_persistence_and_reload_restoration(self) -> None:
        # 顺序模式跳到第 50 题（index=49）并答错加入错题本
        self.engine.jump_to(49)
        q50 = self.engine.get_current_question()
        wrong_ans = ["A"] if q50["answer"] != ["A"] else ["B"]
        self.engine.submit_answer(wrong_ans)

        # 切换到随机不放回模式并作答 3 题
        self.engine.set_mode("random_no_replace")
        for _ in range(3):
            cur = self.engine.get_current_question()
            self.engine.submit_answer(cur["answer"])
            self.engine.next_question()

        expected_rnr_qid = self.engine.get_current_question()["id"]
        expected_remaining = list(
            self.engine.state["random_no_replace"]["remaining_ids"]
        )
        expected_wrong_ids = list(self.engine.state["wrong_book"]["wrong_ids"])
        self.engine.save()

        # 重新从磁盘加载新引擎实例
        reloaded_storage = ProgressStorage(self.progress_path)
        reloaded_engine = QuizEngine(self.questions, reloaded_storage)

        self.assertEqual(reloaded_engine.mode, "random_no_replace")
        self.assertEqual(
            reloaded_engine.state["sequential"]["current_index"], 49
        )
        self.assertEqual(
            reloaded_engine.get_current_question()["id"], expected_rnr_qid
        )
        self.assertEqual(
            reloaded_engine.state["random_no_replace"]["remaining_ids"],
            expected_remaining,
        )
        self.assertEqual(
            reloaded_engine.state["wrong_book"]["wrong_ids"], expected_wrong_ids
        )

    def test_gui_and_main_imports(self) -> None:
        import quiz_app.app as app_mod
        import quiz_app.main as main_mod

        self.assertTrue(hasattr(app_mod, "QuizApp"))
        self.assertTrue(hasattr(main_mod, "main"))
        loaded = json.loads(DEFAULT_OUTPUT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(loaded), 286)

    def test_pyside6_gui_flow_and_theme_persistence(self) -> None:
        from quiz_app.app import QuizApp

        app = QuizApp(self.engine)
        win = app.window

        # 顺序模式选错第 1 题 -> 自动收录错题本
        win.select_option("A")
        win.submit_or_next()
        self.assertTrue(win.submitted)
        self.assertFalse(win.last_grade.is_correct)
        self.assertIn(1, self.engine.state["wrong_book"]["wrong_ids"])

        # 切换深色模式并切到随机不放回模式
        win.toggle_theme()
        self.assertEqual(win.theme_name, "dark")
        win.switch_mode("random_no_replace")
        win.on_exit()

        # 重新加载磁盘状态验证主题与进度均完整保存
        reloaded = ProgressStorage(self.progress_path).load()
        self.assertEqual(reloaded["theme"], "dark")
        self.assertEqual(reloaded["last_mode"], "random_no_replace")
        self.assertIn(1, reloaded["wrong_book"]["wrong_ids"])


if __name__ == "__main__":
    unittest.main()
