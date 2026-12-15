"""《马克思主义基本原理》客观题 PySide6 极简现代风桌面刷题界面。"""

from __future__ import annotations

import html
import sys
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QCloseEvent, QFont, QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from quiz_app.engine import GradeResult, QuizEngine
from quiz_app.theme import (
    apply_windows_titlebar_theme,
    build_stylesheet,
    get_theme,
)


class NavItem(QFrame):
    """侧边栏胶囊导航项（支持标题 + 右侧实时计数徽章）。"""

    clicked = Signal(str)

    def __init__(self, mode_key: str, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.mode_key = mode_key
        self._active = False
        self._hovered = False
        self._is_alert_badge = False
        self._theme_name = "light"

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(40)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 10, 0)
        layout.setSpacing(8)

        self.title_label = QLabel(label, self)
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.title_label, 1)

        self.badge_label = QLabel("", self)
        self.badge_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_label.setVisible(False)
        layout.addWidget(self.badge_label, 0)

        self._apply_style()

    def set_badge(self, text: str, alert: bool = False) -> None:
        self._is_alert_badge = alert
        if text:
            self.badge_label.setText(text)
            self.badge_label.setVisible(True)
        else:
            self.badge_label.setVisible(False)
        self._apply_style()

    def set_active(self, active: bool) -> None:
        self._active = active
        self._apply_style()

    def set_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        self._apply_style()

    def enterEvent(self, event: Any) -> None:
        self._hovered = True
        self._apply_style()
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:
        self._hovered = False
        self._apply_style()
        super().leaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.mode_key)
        super().mousePressEvent(event)

    def _apply_style(self) -> None:
        t = get_theme(self._theme_name)
        if self._active:
            bg = t["nav_active_bg"]
            fg = t["nav_active_fg"]
            weight = "600"
        elif self._hovered:
            bg = t["nav_hover"]
            fg = t["text_primary"]
            weight = "500"
        else:
            bg = "transparent"
            fg = t["text_secondary"]
            weight = "500"

        self.setStyleSheet(
            f"NavItem {{ background-color: {bg}; border-radius: 10px; border: none; }}"
        )
        self.title_label.setStyleSheet(
            f"color: {fg}; font-size: 13px; font-weight: {weight}; background: transparent;"
        )

        if self._is_alert_badge:
            b_bg = t["wrong_badge_bg"]
            b_fg = t["wrong_badge_fg"]
        else:
            b_bg = t["badge_bg"]
            b_fg = t["badge_fg"]

        self.badge_label.setStyleSheet(
            f"background-color: {b_bg}; color: {b_fg}; border-radius: 9px; "
            f"padding: 2px 7px; font-size: 11px; font-weight: 600;"
        )


class OptionCard(QFrame):
    """自定义圆角交互选项卡片（左侧圆形字母徽章 + 右侧多行文本）。"""

    clicked = Signal(str)

    def __init__(self, key: str, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self._state = "normal"  # normal | selected | correct | wrong
        self._hovered = False
        self._locked = False
        self._theme_name = "light"

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 13, 18, 13)
        layout.setSpacing(14)

        self.circle = QLabel(key, self)
        self.circle.setFixedSize(28, 28)
        self.circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.circle.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.circle, 0, Qt.AlignmentFlag.AlignTop)

        safe_text = html.escape(text)
        self.text_label = QLabel(
            f'<div style="line-height: 155%;">{safe_text}</div>', self
        )
        self.text_label.setWordWrap(True)
        self.text_label.setTextFormat(Qt.TextFormat.RichText)
        self.text_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        layout.addWidget(self.text_label, 1)

        self._apply_style()

    def set_state(self, state: str, locked: bool = False) -> None:
        self._state = state
        self._locked = locked
        self.setCursor(
            Qt.CursorShape.ArrowCursor if locked else Qt.CursorShape.PointingHandCursor
        )
        self._apply_style()

    def set_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        self._apply_style()

    def enterEvent(self, event: Any) -> None:
        if not self._locked:
            self._hovered = True
            self._apply_style()
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:
        self._hovered = False
        self._apply_style()
        super().leaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if not self._locked and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)

    def _apply_style(self) -> None:
        t = get_theme(self._theme_name)
        if self._state == "correct":
            bg = t["correct_bg"]
            border = t["correct_border"]
            text_fg = t["correct_fg"]
            c_bg = t["correct_circle_bg"]
            c_border = t["correct_circle_bg"]
            c_fg = "#FFFFFF"
            bw = "1.5px"
        elif self._state == "wrong":
            bg = t["wrong_bg"]
            border = t["wrong_border"]
            text_fg = t["wrong_fg"]
            c_bg = t["wrong_circle_bg"]
            c_border = t["wrong_circle_bg"]
            c_fg = "#FFFFFF"
            bw = "1.5px"
        elif self._state == "selected":
            bg = t["opt_selected_bg"]
            border = t["opt_selected_border"]
            text_fg = t["text_primary"]
            c_bg = t["accent"]
            c_border = t["accent"]
            c_fg = "#FFFFFF"
            bw = "1.5px"
        elif self._hovered:
            bg = t["opt_hover_bg"]
            border = t["opt_hover_border"]
            text_fg = t["text_primary"]
            c_bg = t["opt_circle_bg"]
            c_border = t["opt_hover_border"]
            c_fg = t["text_primary"]
            bw = "1px"
        else:
            bg = t["opt_bg"]
            border = t["opt_border"]
            text_fg = t["text_primary"]
            c_bg = t["opt_circle_bg"]
            c_border = t["opt_circle_border"]
            c_fg = t["opt_circle_fg"]
            bw = "1px"

        self.setStyleSheet(
            f"OptionCard {{ background-color: {bg}; border: {bw} solid {border}; border-radius: 12px; }}"
        )
        self.circle.setStyleSheet(
            f"background-color: {c_bg}; color: {c_fg}; border: 1px solid {c_border}; "
            f"border-radius: 14px; font-size: 12px; font-weight: 700;"
        )
        self.text_label.setStyleSheet(
            f"color: {text_fg}; font-size: 14px; background: transparent;"
        )


class QuizWindow(QMainWindow):
    """《马克思主义基本原理》客观题 PySide6 主窗口。"""

    def __init__(self, engine: QuizEngine) -> None:
        super().__init__()
        self.engine = engine
        self.theme_name: str = (
            "dark" if self.engine.state.get("theme") == "dark" else "light"
        )
        self.current_question: dict[str, Any] | None = None
        self.selected_keys: set[str] = set()
        self.submitted: bool = False
        self.last_grade: GradeResult | None = None

        self.nav_items: dict[str, NavItem] = {}
        self.option_cards: dict[str, OptionCard] = {}

        self.setWindowTitle("《马克思主义基本原理》客观题刷题系统")
        self.resize(1060, 740)
        self.setMinimumSize(860, 580)

        self._build_ui()
        self.apply_theme(self.theme_name, save=False)
        self.refresh_view()

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ==================== 1. 左侧导航栏 ====================
        sidebar = QFrame(root)
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 22, 16, 18)
        side_layout.setSpacing(6)

        # 品牌标题
        brand_title = QLabel("马原刷题", sidebar)
        brand_title.setObjectName("BrandTitle")
        side_layout.addWidget(brand_title)

        brand_sub = QLabel(f"2025.10 修订 · {len(self.engine.questions)} 题", sidebar)
        brand_sub.setObjectName("BrandSubtitle")
        side_layout.addWidget(brand_sub)

        side_layout.addSpacing(18)

        nav_header = QLabel("刷题模式", sidebar)
        nav_header.setObjectName("SectionLabel")
        side_layout.addWidget(nav_header)
        side_layout.addSpacing(4)

        mode_specs = [
            ("sequential", "顺序答题"),
            ("random_replace", "随机抽题 · 放回"),
            ("random_no_replace", "随机抽题 · 不放回"),
            ("wrong_book", "错题本"),
        ]
        for key, label in mode_specs:
            item = NavItem(key, label, sidebar)
            item.clicked.connect(self.switch_mode)
            self.nav_items[key] = item
            side_layout.addWidget(item)

        side_layout.addSpacing(18)

        # 统计卡片
        stat_header = QLabel("本模式统计", sidebar)
        stat_header.setObjectName("SectionLabel")
        side_layout.addWidget(stat_header)
        side_layout.addSpacing(4)

        stat_card = QFrame(sidebar)
        stat_card.setObjectName("StatCard")
        stat_layout = QVBoxLayout(stat_card)
        stat_layout.setContentsMargins(14, 14, 14, 14)
        stat_layout.setSpacing(8)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(8)

        col1 = QVBoxLayout()
        col1.setSpacing(2)
        self.stat_primary_val = QLabel("0", stat_card)
        self.stat_primary_val.setObjectName("StatValue")
        self.stat_primary_lbl = QLabel("已答", stat_card)
        self.stat_primary_lbl.setObjectName("StatLabel")
        col1.addWidget(self.stat_primary_val)
        col1.addWidget(self.stat_primary_lbl)

        col2 = QVBoxLayout()
        col2.setSpacing(2)
        self.stat_secondary_val = QLabel("0%", stat_card)
        self.stat_secondary_val.setObjectName("StatValue")
        self.stat_secondary_lbl = QLabel("正确率", stat_card)
        self.stat_secondary_lbl.setObjectName("StatLabel")
        col2.addWidget(self.stat_secondary_val)
        col2.addWidget(self.stat_secondary_lbl)

        metrics_row.addLayout(col1, 1)
        metrics_row.addLayout(col2, 1)
        stat_layout.addLayout(metrics_row)

        self.progress_bar = QProgressBar(stat_card)
        self.progress_bar.setObjectName("QuizProgress")
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        stat_layout.addWidget(self.progress_bar)

        self.stat_sub_label = QLabel("", stat_card)
        self.stat_sub_label.setObjectName("StatLabel")
        stat_layout.addWidget(self.stat_sub_label)

        side_layout.addWidget(stat_card)
        side_layout.addStretch(1)

        # 侧边栏底部工具按钮
        self.theme_btn = QPushButton("切换深色模式", sidebar)
        self.theme_btn.setObjectName("SidebarGhostBtn")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme)
        side_layout.addWidget(self.theme_btn)

        self.reset_btn = QPushButton("重置当前模式进度", sidebar)
        self.reset_btn.setObjectName("SidebarGhostBtn")
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_btn.clicked.connect(self._on_reset_mode)
        side_layout.addWidget(self.reset_btn)

        side_layout.addSpacing(6)

        self.exit_btn = QPushButton("保存并退出", sidebar)
        self.exit_btn.setObjectName("SidebarExitBtn")
        self.exit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.exit_btn.clicked.connect(self.on_exit)
        side_layout.addWidget(self.exit_btn)

        self.saved_label = QLabel("退出时自动保存进度", sidebar)
        self.saved_label.setObjectName("SavedStatusLabel")
        self.saved_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side_layout.addWidget(self.saved_label)

        root_layout.addWidget(sidebar)

        # ==================== 2. 右侧居中主画布 ====================
        stage = QWidget(root)
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(0, 0, 0, 0)
        stage_layout.setSpacing(0)

        self.scroll_area = QScrollArea(stage)
        self.scroll_area.setObjectName("MainScroll")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        scroll_content = QWidget()
        scroll_content.setObjectName("ScrollContent")
        scroll_outer = QHBoxLayout(scroll_content)
        scroll_outer.setContentsMargins(36, 30, 36, 20)
        scroll_outer.setSpacing(0)

        scroll_outer.addStretch(1)

        center_col = QWidget(scroll_content)
        center_col.setMaximumWidth(820)
        center_col.setMinimumWidth(560)
        center_col.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.center_layout = QVBoxLayout(center_col)
        self.center_layout.setContentsMargins(0, 0, 0, 0)
        self.center_layout.setSpacing(18)

        # 2.1 题目卡片
        self.question_card = QFrame(center_col)
        self.question_card.setObjectName("QuestionCard")
        self.card_shadow = QGraphicsDropShadowEffect(self.question_card)
        self.card_shadow.setBlurRadius(28)
        self.card_shadow.setOffset(0, 8)
        self.card_shadow.setColor(QColor(15, 23, 42, 18))
        self.question_card.setGraphicsEffect(self.card_shadow)

        card_layout = QVBoxLayout(self.question_card)
        card_layout.setContentsMargins(30, 26, 30, 28)
        card_layout.setSpacing(18)

        # 卡片顶栏：题型徽标 + 题号页码 + 错题次数 + 右侧快捷工具
        top_meta = QHBoxLayout()
        top_meta.setSpacing(10)

        self.type_pill = QLabel("单选题", self.question_card)
        self.type_pill.setObjectName("TypePillSingle")
        top_meta.addWidget(self.type_pill)

        self.meta_label = QLabel("第 1 题 · 第 1 页", self.question_card)
        self.meta_label.setObjectName("MetaLabel")
        top_meta.addWidget(self.meta_label)

        self.wrong_pill = QLabel("", self.question_card)
        self.wrong_pill.setObjectName("WrongCountPill")
        self.wrong_pill.setVisible(False)
        top_meta.addWidget(self.wrong_pill)

        top_meta.addStretch(1)

        # 顺序模式跳题控件
        self.jump_container = QWidget(self.question_card)
        jump_layout = QHBoxLayout(self.jump_container)
        jump_layout.setContentsMargins(0, 0, 0, 0)
        jump_layout.setSpacing(6)
        self.jump_input = QLineEdit(self.jump_container)
        self.jump_input.setObjectName("JumpInput")
        self.jump_input.setPlaceholderText("题号 1-286")
        self.jump_input.setFixedWidth(86)
        self.jump_input.returnPressed.connect(self._on_jump)
        jump_btn = QPushButton("跳转", self.jump_container)
        jump_btn.setObjectName("SmallBtn")
        jump_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        jump_btn.clicked.connect(self._on_jump)
        jump_layout.addWidget(self.jump_input)
        jump_layout.addWidget(jump_btn)
        top_meta.addWidget(self.jump_container)

        # 错题本自动移出开关
        self.auto_remove_cb = QCheckBox("答对自动移出", self.question_card)
        self.auto_remove_cb.setObjectName("AutoRemoveCheck")
        self.auto_remove_cb.setChecked(
            bool(self.engine.state["wrong_book"].get("auto_remove_on_correct", True))
        )
        self.auto_remove_cb.toggled.connect(self._on_toggle_auto_remove)
        self.auto_remove_cb.setVisible(False)
        top_meta.addWidget(self.auto_remove_cb)

        card_layout.addLayout(top_meta)

        # 题干
        self.stem_label = QLabel("", self.question_card)
        self.stem_label.setObjectName("StemLabel")
        self.stem_label.setWordWrap(True)
        self.stem_label.setTextFormat(Qt.TextFormat.RichText)
        self.stem_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        card_layout.addWidget(self.stem_label)

        # 选项列表容器
        self.options_layout = QVBoxLayout()
        self.options_layout.setContentsMargins(0, 4, 0, 0)
        self.options_layout.setSpacing(10)
        card_layout.addLayout(self.options_layout)

        # 即时判题反馈横幅
        self.feedback_frame = QFrame(self.question_card)
        self.feedback_frame.setVisible(False)
        fb_layout = QVBoxLayout(self.feedback_frame)
        fb_layout.setContentsMargins(16, 12, 16, 12)
        fb_layout.setSpacing(4)
        self.feedback_title = QLabel("", self.feedback_frame)
        self.feedback_detail = QLabel("", self.feedback_frame)
        self.feedback_detail.setObjectName("FeedbackDetail")
        self.feedback_detail.setWordWrap(True)
        fb_layout.addWidget(self.feedback_title)
        fb_layout.addWidget(self.feedback_detail)
        card_layout.addWidget(self.feedback_frame)

        self.center_layout.addWidget(self.question_card)

        # 2.2 空状态 / 本轮完成卡片
        self.empty_card = QFrame(center_col)
        self.empty_card.setObjectName("QuestionCard")
        self.empty_card.setVisible(False)
        empty_layout = QVBoxLayout(self.empty_card)
        empty_layout.setContentsMargins(40, 56, 40, 56)
        empty_layout.setSpacing(14)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.empty_title = QLabel("", self.empty_card)
        self.empty_title.setObjectName("EmptyTitle")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_title)

        self.empty_desc = QLabel("", self.empty_card)
        self.empty_desc.setObjectName("EmptyDesc")
        self.empty_desc.setWordWrap(True)
        self.empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_desc)

        empty_layout.addSpacing(8)

        self.empty_cta = QPushButton("", self.empty_card)
        self.empty_cta.setObjectName("PrimaryBtn")
        self.empty_cta.setCursor(Qt.CursorShape.PointingHandCursor)
        self.empty_cta.clicked.connect(self._on_empty_cta)
        empty_layout.addWidget(self.empty_cta, 0, Qt.AlignmentFlag.AlignCenter)

        self.center_layout.addWidget(self.empty_card)

        # 2.3 底部操作栏
        self.action_bar = QWidget(center_col)
        action_layout = QHBoxLayout(self.action_bar)
        action_layout.setContentsMargins(2, 4, 2, 0)
        action_layout.setSpacing(10)

        self.prev_btn = QPushButton("← 上一题", self.action_bar)
        self.prev_btn.setObjectName("SecondaryBtn")
        self.prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prev_btn.clicked.connect(self._on_prev)
        action_layout.addWidget(self.prev_btn)

        self.remove_wrong_btn = QPushButton("移出错题本", self.action_bar)
        self.remove_wrong_btn.setObjectName("SecondaryBtn")
        self.remove_wrong_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_wrong_btn.clicked.connect(self._on_remove_current_wrong)
        self.remove_wrong_btn.setVisible(False)
        action_layout.addWidget(self.remove_wrong_btn)

        action_layout.addStretch(1)

        self.primary_btn = QPushButton("提交答案", self.action_bar)
        self.primary_btn.setObjectName("PrimaryBtn")
        self.primary_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.primary_btn.clicked.connect(self.submit_or_next)
        action_layout.addWidget(self.primary_btn)

        self.center_layout.addWidget(self.action_bar)

        # 快捷键提示条
        hint_label = QLabel(
            "快捷键：A-E 或 1-5 选择选项  ·  Enter 提交 / 下一题  ·  ← / → 切换上下题",
            center_col,
        )
        hint_label.setObjectName("ShortcutHint")
        hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.center_layout.addWidget(hint_label)

        self.center_layout.addItem(
            QSpacerItem(0, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        scroll_outer.addWidget(center_col, 10)
        scroll_outer.addStretch(1)

        self.scroll_area.setWidget(scroll_content)
        stage_layout.addWidget(self.scroll_area)
        root_layout.addWidget(stage, 1)

    # ==================== 主题切换 ====================

    def apply_theme(self, theme_name: str, save: bool = True) -> None:
        self.theme_name = "dark" if theme_name == "dark" else "light"
        self.setStyleSheet(build_stylesheet(self.theme_name))
        is_dark = self.theme_name == "dark"
        self.theme_btn.setText("切换浅色模式" if is_dark else "切换深色模式")

        # 浅色模式启用柔和投影，深色模式关闭投影依靠细腻边框呈现层次
        self.card_shadow.setEnabled(not is_dark)

        for item in self.nav_items.values():
            item.set_theme(self.theme_name)
        for card in self.option_cards.values():
            card.set_theme(self.theme_name)

        apply_windows_titlebar_theme(int(self.winId()), is_dark)

        if save:
            self.engine.state["theme"] = self.theme_name
            self.engine.save()
            self._update_saved_status()

    def toggle_theme(self) -> None:
        next_theme = "light" if self.theme_name == "dark" else "dark"
        self.apply_theme(next_theme, save=True)

    # ==================== 视图刷新 ====================

    def refresh_view(self) -> None:
        self.current_question = self.engine.get_current_question()
        self.selected_keys.clear()
        self.submitted = False
        self.last_grade = None

        self._refresh_sidebar()

        mode = self.engine.mode
        self.jump_container.setVisible(mode == "sequential")
        self.auto_remove_cb.setVisible(mode == "wrong_book")
        self.remove_wrong_btn.setVisible(
            mode == "wrong_book" and self.current_question is not None
        )

        if self.current_question is None:
            self.question_card.setVisible(False)
            self.action_bar.setVisible(False)
            self.empty_card.setVisible(True)
            self._render_empty_state()
            return

        self.empty_card.setVisible(False)
        self.question_card.setVisible(True)
        self.action_bar.setVisible(True)
        self.feedback_frame.setVisible(False)

        q = self.current_question
        is_multi = q["type"] == "multiple"
        self.type_pill.setText("多选题" if is_multi else "单选题")
        self.type_pill.setObjectName(
            "TypePillMulti" if is_multi else "TypePillSingle"
        )
        self.type_pill.style().unpolish(self.type_pill)
        self.type_pill.style().polish(self.type_pill)

        # 题号与上下文元信息
        if mode == "sequential":
            pos = self.engine.state["sequential"]["current_index"] + 1
            meta = f"第 {pos} / {len(self.engine.questions)} 题  ·  PDF 第 {q['source_page']} 页"
        elif mode == "random_no_replace":
            stats = self.engine.get_mode_stats("random_no_replace")
            meta = (
                f"第 {stats['round']} 轮  ·  题号 #{q['id']}  ·  "
                f"剩余 {stats['remaining_count']} 题  ·  第 {q['source_page']} 页"
            )
        elif mode == "wrong_book":
            stats = self.engine.get_mode_stats("wrong_book")
            meta = (
                f"错题 {stats['current_position']} / {stats['wrong_book_count']}  ·  "
                f"原题号 #{q['id']}  ·  第 {q['source_page']} 页"
            )
        else:
            meta = f"随机题号 #{q['id']}  ·  PDF 第 {q['source_page']} 页"
        self.meta_label.setText(meta)

        wrong_cnt = self.engine.get_wrong_count(int(q["id"]))
        if wrong_cnt > 0:
            self.wrong_pill.setText(f"曾错 {wrong_cnt} 次")
            self.wrong_pill.setVisible(True)
        else:
            self.wrong_pill.setVisible(False)

        # 题干渲染（高亮空白括号）
        escaped_stem = html.escape(q["stem"]).replace(
            "（    ）",
            f'<span style="color: {get_theme(self.theme_name)["accent"]}; font-weight: 700;">（　　）</span>',
        )
        self.stem_label.setText(f'<div style="line-height: 170%;">{escaped_stem}</div>')

        self._render_options(q["options"])

        # 按钮状态
        can_prev = False
        if mode == "sequential":
            can_prev = self.engine.state["sequential"]["current_index"] > 0
        elif mode == "wrong_book":
            can_prev = self.engine.state["wrong_book"]["current_index"] > 0
        self.prev_btn.setVisible(mode in ("sequential", "wrong_book"))
        self.prev_btn.setEnabled(can_prev)

        self.primary_btn.setText("提交答案")
        self.primary_btn.setEnabled(True)
        self.scroll_area.verticalScrollBar().setValue(0)

    def _refresh_sidebar(self) -> None:
        seq_stats = self.engine.get_mode_stats("sequential")
        rnr_stats = self.engine.get_mode_stats("random_no_replace")
        wb_count = seq_stats["wrong_book_count"]

        for key, item in self.nav_items.items():
            item.set_active(key == self.engine.mode)

        self.nav_items["sequential"].set_badge(
            f"{seq_stats['answered_count']}/{seq_stats['total_questions']}"
        )
        self.nav_items["random_replace"].set_badge("")
        self.nav_items["random_no_replace"].set_badge(
            f"{rnr_stats['remaining_count']}"
        )
        self.nav_items["wrong_book"].set_badge(
            str(wb_count) if wb_count > 0 else "", alert=wb_count > 0
        )

        # 更新当前模式统计卡片
        cur = self.engine.get_mode_stats()
        mode = self.engine.mode
        if mode == "sequential":
            total = cur["total_questions"]
            ans = cur["answered_count"]
            pct = int(round((ans / total) * 100)) if total else 0
            acc = f"{cur['accuracy'] * 100:.0f}%" if ans else "—"
            self.stat_primary_val.setText(f"{ans}/{total}")
            self.stat_primary_lbl.setText("已答进度")
            self.stat_secondary_val.setText(acc)
            self.stat_secondary_lbl.setText("正确率")
            self.progress_bar.setValue(pct)
            self.stat_sub_label.setText(
                f"当前第 {cur['current_position']} 题 · 答对 {cur['correct_count']} 题"
            )
        elif mode == "random_replace":
            ans = cur["total_answered"]
            acc = f"{cur['accuracy'] * 100:.0f}%" if ans else "—"
            self.stat_primary_val.setText(str(ans))
            self.stat_primary_lbl.setText("累计作答")
            self.stat_secondary_val.setText(acc)
            self.stat_secondary_lbl.setText("正确率")
            self.progress_bar.setValue(int(round(cur["accuracy"] * 100)) if ans else 0)
            self.stat_sub_label.setText(f"答对 {cur['total_correct']} 题 · 每次有放回抽取")
        elif mode == "random_no_replace":
            total = cur["total_questions"]
            done = cur["completed_in_round"]
            ans = cur["answered_count"]
            pct = int(round((done / total) * 100)) if total else 0
            acc = f"{cur['accuracy'] * 100:.0f}%" if ans else "—"
            self.stat_primary_val.setText(f"{cur['remaining_count']}")
            self.stat_primary_lbl.setText("本轮剩余")
            self.stat_secondary_val.setText(acc)
            self.stat_secondary_lbl.setText("正确率")
            self.progress_bar.setValue(pct)
            self.stat_sub_label.setText(
                f"第 {cur['round']} 轮 · 已抽 {done}/{total} 题"
            )
        else:
            self.stat_primary_val.setText(str(wb_count))
            self.stat_primary_lbl.setText("待攻克错题")
            self.stat_secondary_val.setText(
                f"{cur['current_position']}" if wb_count else "0"
            )
            self.stat_secondary_lbl.setText("当前序号")
            self.progress_bar.setValue(0 if wb_count else 100)
            self.stat_sub_label.setText(
                "答对后将自动移出错题本"
                if cur["auto_remove_on_correct"]
                else "手动管理错题移出"
            )

        self._update_saved_status()

    def _update_saved_status(self) -> None:
        ts = self.engine.storage.last_saved_at
        if ts:
            self.saved_label.setText(f"已自动保存 · {ts}")
        else:
            self.saved_label.setText("退出时自动保存进度")

    def _render_options(self, options: dict[str, str]) -> None:
        while self.options_layout.count():
            child = self.options_layout.takeAt(0)
            if child.widget() is not None:
                child.widget().deleteLater()
        self.option_cards.clear()

        for key in sorted(options.keys()):
            card = OptionCard(key, options[key], self.question_card)
            card.set_theme(self.theme_name)
            card.clicked.connect(self.select_option)
            self.option_cards[key] = card
            self.options_layout.addWidget(card)

    def _render_empty_state(self) -> None:
        if self.engine.mode == "random_no_replace":
            stats = self.engine.get_mode_stats("random_no_replace")
            acc = f"{stats['accuracy'] * 100:.1f}%" if stats["answered_count"] else "0%"
            self.empty_title.setText(f"第 {stats['round']} 轮不放回抽题已全部完成")
            self.empty_desc.setText(
                f"本轮共完成 {stats['answered_count']} 题，答对 {stats['correct_count']} 题，"
                f"正确率 {acc}。可以开启新一轮随机洗牌继续巩固。"
            )
            self.empty_cta.setText(f"开启第 {stats['round'] + 1} 轮洗牌")
        else:
            self.empty_title.setText("错题本已清空")
            self.empty_desc.setText(
                "当前没有待复习的错题。在任意模式下答错的题目会自动收录到这里。"
            )
            self.empty_cta.setText("返回顺序答题")

    # ==================== 交互事件 ====================

    def select_option(self, key: str) -> None:
        if self.submitted or self.current_question is None:
            return
        if key not in self.option_cards:
            return

        if self.current_question["type"] == "single":
            self.selected_keys = {key}
        else:
            if key in self.selected_keys:
                self.selected_keys.remove(key)
            else:
                self.selected_keys.add(key)

        for k, card in self.option_cards.items():
            card.set_state("selected" if k in self.selected_keys else "normal", locked=False)

    def submit_or_next(self) -> None:
        if self.current_question is None:
            return

        if not self.submitted:
            if not self.selected_keys:
                QMessageBox.information(self, "提示", "请先选择一个或多个选项后再提交。")
                return
            result = self.engine.submit_answer(sorted(self.selected_keys))
            self.submitted = True
            self.last_grade = result
            self._show_grade_result(result)
            self._refresh_sidebar()
            self.primary_btn.setText("下一题 →")
        else:
            self._on_next()

    def _show_grade_result(self, result: GradeResult) -> None:
        correct_set = set(result.correct_answer)
        selected_set = set(result.selected)

        for key, card in self.option_cards.items():
            if key in correct_set:
                card.set_state("correct", locked=True)
            elif key in selected_set:
                card.set_state("wrong", locked=True)
            else:
                card.set_state("normal", locked=True)

        self.feedback_frame.setObjectName(
            "FeedbackCorrect" if result.is_correct else "FeedbackWrong"
        )
        self.feedback_title.setObjectName(
            "FeedbackTitleCorrect" if result.is_correct else "FeedbackTitleWrong"
        )
        for widget in (self.feedback_frame, self.feedback_title):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

        ans_str = "".join(result.correct_answer)
        sel_str = "".join(result.selected)
        if result.is_correct:
            self.feedback_title.setText("回答正确")
            extra = "  ·  已自动移出错题本" if result.removed_from_wrong_book else ""
            self.feedback_detail.setText(f"正确答案：{ans_str}{extra}")
        else:
            self.feedback_title.setText(f"回答错误  ·  正确答案：{ans_str}")
            self.feedback_detail.setText(
                f"你的选择：{sel_str}  ·  已自动收录至错题本（累计答错 {result.wrong_count} 次）"
            )

        self.feedback_frame.setVisible(True)

    def switch_mode(self, mode: str) -> None:
        self.engine.set_mode(mode)
        self.refresh_view()

    def _on_next(self) -> None:
        self.engine.next_question()
        self.refresh_view()

    def _on_prev(self) -> None:
        self.engine.prev_question()
        self.refresh_view()

    def _on_jump(self) -> None:
        raw = self.jump_input.text().strip()
        if not raw:
            return
        try:
            num = int(raw)
        except ValueError:
            QMessageBox.warning(self, "题号无效", "请输入 1 到 286 之间的整数题号。")
            return
        total = len(self.engine.questions)
        if not (1 <= num <= total):
            QMessageBox.warning(self, "题号越界", f"题号范围应为 1 到 {total}。")
            return
        self.jump_input.clear()
        self.jump_input.clearFocus()
        self.engine.jump_to(num - 1)
        self.refresh_view()

    def _on_toggle_auto_remove(self, checked: bool) -> None:
        self.engine.set_auto_remove_on_correct(checked)
        self._refresh_sidebar()

    def _on_remove_current_wrong(self) -> None:
        if self.current_question is None:
            return
        self.engine.remove_from_wrong_book(int(self.current_question["id"]))
        self.refresh_view()

    def _on_empty_cta(self) -> None:
        if self.engine.mode == "random_no_replace":
            self.engine.reset_mode("random_no_replace")
            self.refresh_view()
        else:
            self.switch_mode("sequential")

    def _on_reset_mode(self) -> None:
        mode_names = {
            "sequential": "顺序答题",
            "random_replace": "随机抽题（放回）",
            "random_no_replace": "随机抽题（不放回）",
            "wrong_book": "错题本",
        }
        title = mode_names.get(self.engine.mode, self.engine.mode)
        reply = QMessageBox.question(
            self,
            "确认重置",
            f"确定要重置「{title}」的当前进度吗？其他模式的进度不受影响。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.engine.reset_mode(self.engine.mode)
            self.refresh_view()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.jump_input.hasFocus():
            super().keyPressEvent(event)
            return

        key = event.key()
        key_map = {
            Qt.Key.Key_A: "A",
            Qt.Key.Key_B: "B",
            Qt.Key.Key_C: "C",
            Qt.Key.Key_D: "D",
            Qt.Key.Key_E: "E",
            Qt.Key.Key_1: "A",
            Qt.Key.Key_2: "B",
            Qt.Key.Key_3: "C",
            Qt.Key.Key_4: "D",
            Qt.Key.Key_5: "E",
        }
        if key in key_map:
            self.select_option(key_map[key])
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.submit_or_next()
            return
        if key == Qt.Key.Key_Left and self.prev_btn.isVisible() and self.prev_btn.isEnabled():
            self._on_prev()
            return
        if key == Qt.Key.Key_Right and self.current_question is not None:
            self._on_next()
            return
        super().keyPressEvent(event)

    def on_exit(self) -> None:
        self.engine.state["theme"] = self.theme_name
        self.engine.save()
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        self.engine.state["theme"] = self.theme_name
        self.engine.save()
        event.accept()


class QuizApp:
    """对外保持与 main.py 兼容的应用启动封装。"""

    def __init__(self, engine: QuizEngine) -> None:
        self.engine = engine
        existing = QApplication.instance()
        if existing is None:
            self.qt_app = QApplication(sys.argv)
            font = QFont("Microsoft YaHei UI", 10)
            self.qt_app.setFont(font)
        else:
            self.qt_app = existing
        self.window = QuizWindow(engine)

    def run(self) -> int:
        self.window.show()
        apply_windows_titlebar_theme(
            int(self.window.winId()), self.window.theme_name == "dark"
        )
        return self.qt_app.exec()
