"""极简现代风（Notion / Apple 质感）浅色与深色主题系统及 Win11 原生标题栏适配。"""

from __future__ import annotations

import ctypes
import sys

LIGHT_THEME: dict[str, str] = {
    "name": "light",
    "canvas_bg": "#F5F5F7",
    "sidebar_bg": "#FAFAFB",
    "sidebar_border": "#E5E7EB",
    "card_bg": "#FFFFFF",
    "card_border": "#E5E7EB",
    "text_primary": "#1D1D1F",
    "text_secondary": "#6E6E73",
    "text_muted": "#9CA3AF",
    "accent": "#0071E3",
    "accent_hover": "#0062C4",
    "accent_pressed": "#0051A8",
    "accent_soft": "#EBF4FF",
    "accent_border": "#93C5FD",
    "nav_hover": "#EFEFF2",
    "nav_active_bg": "#E8F1FD",
    "nav_active_fg": "#0062C4",
    "badge_bg": "#ECEEF2",
    "badge_fg": "#4B5563",
    "wrong_badge_bg": "#FEE2E2",
    "wrong_badge_fg": "#DC2626",
    "single_pill_bg": "#EBF4FF",
    "single_pill_fg": "#0062C4",
    "multi_pill_bg": "#F3E8FF",
    "multi_pill_fg": "#7E22CE",
    "warn_pill_bg": "#FEF3C7",
    "warn_pill_fg": "#B45309",
    "opt_bg": "#FAFAFC",
    "opt_border": "#E5E7EB",
    "opt_hover_bg": "#F2F4F8",
    "opt_hover_border": "#CBD5E1",
    "opt_selected_bg": "#EFF6FF",
    "opt_selected_border": "#0071E3",
    "opt_circle_bg": "#FFFFFF",
    "opt_circle_border": "#CBD5E1",
    "opt_circle_fg": "#475569",
    "correct_bg": "#ECFDF5",
    "correct_border": "#10B981",
    "correct_fg": "#065F46",
    "correct_circle_bg": "#10B981",
    "wrong_bg": "#FEF2F2",
    "wrong_border": "#EF4444",
    "wrong_fg": "#991B1B",
    "wrong_circle_bg": "#EF4444",
    "btn_sec_bg": "#FFFFFF",
    "btn_sec_hover": "#F3F4F6",
    "btn_sec_border": "#D1D5DB",
    "btn_sec_fg": "#1F2937",
    "btn_ghost_hover": "#EFEFF2",
    "progress_track": "#E5E7EB",
    "scrollbar_handle": "#D1D5DB",
    "scrollbar_hover": "#9CA3AF",
    "input_bg": "#FFFFFF",
    "input_border": "#D1D5DB",
    "stat_card_bg": "#FFFFFF",
    "stat_card_border": "#E5E7EB",
}

DARK_THEME: dict[str, str] = {
    "name": "dark",
    "canvas_bg": "#131316",
    "sidebar_bg": "#1A1A1F",
    "sidebar_border": "#27272E",
    "card_bg": "#1F1F26",
    "card_border": "#2D2D36",
    "text_primary": "#F5F5F7",
    "text_secondary": "#A1A1AA",
    "text_muted": "#71717A",
    "accent": "#3B82F6",
    "accent_hover": "#2563EB",
    "accent_pressed": "#1D4ED8",
    "accent_soft": "#172554",
    "accent_border": "#3B82F6",
    "nav_hover": "#25252D",
    "nav_active_bg": "#1E293B",
    "nav_active_fg": "#60A5FA",
    "badge_bg": "#27272F",
    "badge_fg": "#A1A1AA",
    "wrong_badge_bg": "#450A0A",
    "wrong_badge_fg": "#FCA5A5",
    "single_pill_bg": "#172554",
    "single_pill_fg": "#93C5FD",
    "multi_pill_bg": "#3B0764",
    "multi_pill_fg": "#D8B4FE",
    "warn_pill_bg": "#451A03",
    "warn_pill_fg": "#FCD34D",
    "opt_bg": "#25252D",
    "opt_border": "#32323D",
    "opt_hover_bg": "#2B2B35",
    "opt_hover_border": "#4B4B5C",
    "opt_selected_bg": "#172554",
    "opt_selected_border": "#3B82F6",
    "opt_circle_bg": "#1F1F26",
    "opt_circle_border": "#4B4B5C",
    "opt_circle_fg": "#D4D4D8",
    "correct_bg": "#064E3B",
    "correct_border": "#10B981",
    "correct_fg": "#6EE7B7",
    "correct_circle_bg": "#10B981",
    "wrong_bg": "#450A0A",
    "wrong_border": "#EF4444",
    "wrong_fg": "#FCA5A5",
    "wrong_circle_bg": "#EF4444",
    "btn_sec_bg": "#25252D",
    "btn_sec_hover": "#30303B",
    "btn_sec_border": "#3A3A47",
    "btn_sec_fg": "#E4E4E7",
    "btn_ghost_hover": "#25252D",
    "progress_track": "#2D2D36",
    "scrollbar_handle": "#3F3F4A",
    "scrollbar_hover": "#52525B",
    "input_bg": "#25252D",
    "input_border": "#3A3A47",
    "stat_card_bg": "#22222A",
    "stat_card_border": "#2E2E38",
}


def get_theme(name: str) -> dict[str, str]:
    """根据主题名称返回对应配色令牌字典。"""
    return DARK_THEME if name == "dark" else LIGHT_THEME


def apply_windows_titlebar_theme(hwnd: int, is_dark: bool) -> None:
    """在 Windows 10/11 下同步原生窗口标题栏深浅色。"""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwm = ctypes.windll.dwmapi
        value = ctypes.c_int(1 if is_dark else 0)
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Win11 / Win10 20H1+), fallback 19
        res = dwm.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), 20, ctypes.byref(value), ctypes.sizeof(value)
        )
        if res != 0:
            dwm.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd), 19, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


def build_stylesheet(theme_name: str) -> str:
    """生成全局 QSS 样式表。"""
    t = get_theme(theme_name)
    return f"""
    QMainWindow, QWidget#RootWidget {{
        background-color: {t['canvas_bg']};
        color: {t['text_primary']};
        font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    }}

    QFrame#Sidebar {{
        background-color: {t['sidebar_bg']};
        border-right: 1px solid {t['sidebar_border']};
    }}

    QLabel#BrandTitle {{
        color: {t['text_primary']};
        font-size: 18px;
        font-weight: 700;
    }}

    QLabel#BrandSubtitle {{
        color: {t['text_secondary']};
        font-size: 11px;
    }}

    QLabel#SectionLabel {{
        color: {t['text_muted']};
        font-size: 11px;
        font-weight: 600;
        padding-left: 6px;
    }}

    QFrame#StatCard {{
        background-color: {t['stat_card_bg']};
        border: 1px solid {t['stat_card_border']};
        border-radius: 12px;
    }}

    QLabel#StatValue {{
        color: {t['text_primary']};
        font-size: 19px;
        font-weight: 700;
    }}

    QLabel#StatLabel {{
        color: {t['text_secondary']};
        font-size: 11px;
    }}

    QProgressBar#QuizProgress {{
        background-color: {t['progress_track']};
        border: none;
        border-radius: 4px;
        height: 6px;
        text-align: center;
    }}

    QProgressBar#QuizProgress::chunk {{
        background-color: {t['accent']};
        border-radius: 4px;
    }}

    QPushButton#SidebarGhostBtn {{
        background-color: transparent;
        color: {t['text_secondary']};
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 8px 12px;
        text-align: left;
        font-size: 12px;
        font-weight: 500;
    }}

    QPushButton#SidebarGhostBtn:hover {{
        background-color: {t['btn_ghost_hover']};
        color: {t['text_primary']};
    }}

    QPushButton#SidebarExitBtn {{
        background-color: {t['btn_sec_bg']};
        color: {t['text_primary']};
        border: 1px solid {t['btn_sec_border']};
        border-radius: 9px;
        padding: 9px 12px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton#SidebarExitBtn:hover {{
        background-color: {t['btn_sec_hover']};
    }}

    QLabel#SavedStatusLabel {{
        color: {t['text_muted']};
        font-size: 11px;
    }}

    QScrollArea#MainScroll {{
        background-color: transparent;
        border: none;
    }}

    QWidget#ScrollContent {{
        background-color: transparent;
    }}

    QFrame#QuestionCard {{
        background-color: {t['card_bg']};
        border: 1px solid {t['card_border']};
        border-radius: 16px;
    }}

    QLabel#MetaLabel {{
        color: {t['text_secondary']};
        font-size: 12px;
        font-weight: 500;
    }}

    QLabel#TypePillSingle {{
        background-color: {t['single_pill_bg']};
        color: {t['single_pill_fg']};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QLabel#TypePillMulti {{
        background-color: {t['multi_pill_bg']};
        color: {t['multi_pill_fg']};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QLabel#WrongCountPill {{
        background-color: {t['warn_pill_bg']};
        color: {t['warn_pill_fg']};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QLabel#StemLabel {{
        color: {t['text_primary']};
        font-size: 16px;
        font-weight: 500;
    }}

    QLineEdit#JumpInput {{
        background-color: {t['input_bg']};
        color: {t['text_primary']};
        border: 1px solid {t['input_border']};
        border-radius: 8px;
        padding: 4px 8px;
        font-size: 12px;
    }}

    QLineEdit#JumpInput:focus {{
        border: 1px solid {t['accent']};
    }}

    QPushButton#SmallBtn {{
        background-color: {t['btn_sec_bg']};
        color: {t['btn_sec_fg']};
        border: 1px solid {t['btn_sec_border']};
        border-radius: 8px;
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 500;
    }}

    QPushButton#SmallBtn:hover {{
        background-color: {t['btn_sec_hover']};
    }}

    QCheckBox#AutoRemoveCheck {{
        color: {t['text_secondary']};
        font-size: 12px;
        spacing: 6px;
    }}

    QPushButton#PrimaryBtn {{
        background-color: {t['accent']};
        color: #FFFFFF;
        border: none;
        border-radius: 10px;
        padding: 10px 26px;
        font-size: 14px;
        font-weight: 600;
    }}

    QPushButton#PrimaryBtn:hover {{
        background-color: {t['accent_hover']};
    }}

    QPushButton#PrimaryBtn:pressed {{
        background-color: {t['accent_pressed']};
    }}

    QPushButton#PrimaryBtn:disabled {{
        background-color: {t['badge_bg']};
        color: {t['text_muted']};
    }}

    QPushButton#SecondaryBtn {{
        background-color: {t['btn_sec_bg']};
        color: {t['btn_sec_fg']};
        border: 1px solid {t['btn_sec_border']};
        border-radius: 10px;
        padding: 10px 18px;
        font-size: 13px;
        font-weight: 500;
    }}

    QPushButton#SecondaryBtn:hover {{
        background-color: {t['btn_sec_hover']};
    }}

    QPushButton#SecondaryBtn:disabled {{
        color: {t['text_muted']};
        border-color: {t['card_border']};
    }}

    QFrame#FeedbackCorrect {{
        background-color: {t['correct_bg']};
        border: 1px solid {t['correct_border']};
        border-radius: 12px;
    }}

    QFrame#FeedbackWrong {{
        background-color: {t['wrong_bg']};
        border: 1px solid {t['wrong_border']};
        border-radius: 12px;
    }}

    QLabel#FeedbackTitleCorrect {{
        color: {t['correct_fg']};
        font-size: 14px;
        font-weight: 700;
    }}

    QLabel#FeedbackTitleWrong {{
        color: {t['wrong_fg']};
        font-size: 14px;
        font-weight: 700;
    }}

    QLabel#FeedbackDetail {{
        color: {t['text_secondary']};
        font-size: 13px;
    }}

    QLabel#ShortcutHint {{
        color: {t['text_muted']};
        font-size: 11px;
    }}

    QLabel#EmptyTitle {{
        color: {t['text_primary']};
        font-size: 20px;
        font-weight: 700;
    }}

    QLabel#EmptyDesc {{
        color: {t['text_secondary']};
        font-size: 13px;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 4px 1px 4px 1px;
    }}

    QScrollBar::handle:vertical {{
        background: {t['scrollbar_handle']};
        border-radius: 3px;
        min-height: 28px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {t['scrollbar_hover']};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}
    """
