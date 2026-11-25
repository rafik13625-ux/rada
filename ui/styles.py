"""ui/styles.py — тёмная тема РАДЫ. Цвет акцента можно поменять в настройках."""

BG = "#0e1016"
PANEL = "#151822"
CARD = "#1b1f2b"
CARD_HOVER = "#232838"
BORDER = "#2a2f3f"
TEXT = "#e8eaf2"
MUTED = "#8a90a6"
OK = "#34d399"
ERR = "#f87171"


def stylesheet(accent: str = "#7c5cff") -> str:
    return f"""
    QWidget {{ background: {BG}; color: {TEXT};
               font-family: "Segoe UI", "Inter", sans-serif; font-size: 14px; }}
    #Sidebar {{ background: {PANEL}; border-right: 1px solid {BORDER}; }}
    #Logo {{ font-size: 26px; font-weight: 800; letter-spacing: 4px;
             color: {accent}; background: transparent; }}
    #Sub, #Muted {{ color: {MUTED}; background: transparent; font-size: 12px; }}
    #PageTitle {{ font-size: 20px; font-weight: 700; background: transparent; }}

    QPushButton#Nav {{ text-align: left; padding: 10px 14px; border: none;
                       border-radius: 10px; background: transparent; color: {MUTED};
                       font-size: 14px; font-weight: 600; }}
    QPushButton#Nav:hover {{ background: {CARD}; color: {TEXT}; }}
    QPushButton#Nav:checked {{ background: {accent}; color: white; }}

    QPushButton {{ background: {CARD}; border: 1px solid {BORDER};
                   border-radius: 10px; padding: 9px 16px; font-weight: 600; }}
    QPushButton:hover {{ background: {CARD_HOVER}; border-color: {accent}; }}
    QPushButton:disabled {{ color: {MUTED}; }}
    QPushButton#Primary {{ background: {accent}; border: none; color: white; }}
    QPushButton#Primary:hover {{ background: {accent}; border: 1px solid white; }}
    QPushButton#Mic {{ border-radius: 22px; min-width: 44px; max-width: 44px;
                       min-height: 44px; max-height: 44px; padding: 0;
                       font-size: 18px; background: {CARD}; }}
    QPushButton#Mic:checked {{ background: {ERR}; border: none; color: white; }}

    QLineEdit {{ background: {CARD}; border: 1px solid {BORDER};
                 border-radius: 12px; padding: 10px 14px; selection-background-color: {accent}; }}
    QLineEdit:focus {{ border-color: {accent}; }}

    QListWidget {{ background: {PANEL}; border: 1px solid {BORDER};
                   border-radius: 12px; padding: 6px; outline: none; }}
    QListWidget::item {{ padding: 9px 10px; border-radius: 8px; }}
    QListWidget::item:hover {{ background: {CARD}; }}
    QListWidget::item:selected {{ background: {accent}; color: white; }}

    QScrollArea {{ border: none; background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

    QCheckBox {{ background: transparent; spacing: 8px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px;
                            border: 1px solid {BORDER}; background: {CARD}; }}
    QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}

    #BubbleUser {{ background: {accent}; color: white; border-radius: 14px;
                   padding: 10px 14px; }}
    #BubbleRada {{ background: {CARD}; border: 1px solid {BORDER};
                   border-radius: 14px; padding: 10px 14px; }}
    #BubbleErr  {{ background: {CARD}; border: 1px solid {ERR}; color: {ERR};
                   border-radius: 14px; padding: 10px 14px; }}
    #Row {{ background: transparent; }}
    #Card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
    #Live {{ color: {MUTED}; background: transparent; font-style: italic; }}
    """
