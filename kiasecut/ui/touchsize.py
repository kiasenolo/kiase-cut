"""The smallest a thing a finger presses may be (Android; the desktop's sizes are left as they are).

On the tablet the buttons were the desktop's: a panel's 浮動 / close 18 px (2.5 mm there), the tool bars' icons 25 px.
Here every icon button, check box, combo box, number box and list row is made at least MIN (ROW) px, in Qt's px (the screen's dp);
a button with words, a tab and a panel's title bar keep the desktop's size (the user's marks on the tablet, 2026-12-11), and the words
are FONT times the desktop's:
- the sizes the style gives them (look.Style.sizeFromContents calls grown()),
- the buttons given a small fixed size in the code (look.Style.polish calls polish()),
- a tree's arrows: its indentation is the room they are pressed in.
What the program draws itself (the timeline's track header buttons, a node's check boxes) is hit by a wider area instead:
touch.scale(), or hit() here."""
import re
import sys

from PySide6.QtCore import QRectF, QSize
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QCheckBox, QComboBox, QRadioButton, QStyle, QStyleOptionButton,
                               QToolButton, QTreeView, QWidget)

MIN = 34                 # px: an icon button, check box, combo or number box (about 4.7 mm on the tablet)
BIG = 40                 # px: a widget whose property touchBig is set, and its tabs (the timeline's tabs and edit buttons: the user's
                         # choice, as they were at first)
FONT = 1.15              # the style sheet's font sizes times this
ROW = 36                 # px: a row of a list or tree
INDENT = 28              # px: a tree's indentation, where its arrows are pressed
SPIN_BUTTON = 26         # px: the width of a number box's up / down buttons
MENU_PAD = 9             # px above and below a menu item's text (the desktop's 5: rows of about 36 px)

_on = sys.platform == "android"


def on():
    """Whether the touch sizes are in use (Android)."""
    return _on


def set_on(value):
    """(tests) Use the touch sizes, or not, from now on."""
    global _on
    _on = bool(value)


def sheet():
    """The style sheet rules added to the program's (look.style_sheet): sub-controls the style's sizes do not reach."""
    if not _on:
        return ""
    return (f"\nQSpinBox::up-button, QSpinBox::down-button {{ width: {SPIN_BUTTON}px; }}"
            f"\nQComboBox::drop-down {{ width: {SPIN_BUTTON + 6}px; }}"
            f"\nQRadioButton, QCheckBox {{ min-height: {MIN}px; }}"
            f"\nQMenu::item {{ padding: {MENU_PAD}px 30px {MENU_PAD}px 28px; }}"
            f"\nQTreeView::branch:has-children {{ padding: 10px {(INDENT - 16) // 2}px; }}\n")     # (the arrow stays 16 px wide)


def fonts(sheet_text):
    """sheet_text with its font sizes (font-size: Npx) FONT times bigger while the touch sizes are in use."""
    if not _on:
        return sheet_text
    return re.sub(r"font-size:\s*(\d+)px", lambda m: f"font-size: {round(int(m.group(1)) * FONT)}px", sheet_text)


def grown(kind, option, size, widget=None):
    """size (what the style made for a widget of this kind) at least as big as a finger needs."""
    if not _on:
        return size
    if widget is not None and widget.property("touchBig"):
        return size.expandedTo(QSize(0, BIG) if kind == QStyle.CT_TabBarTab else QSize(BIG, BIG))
    if kind == QStyle.CT_PushButton and isinstance(option, QStyleOptionButton) and option.text:
        return size                                   # (a button with words: as on the desktop)
    if kind in (QStyle.CT_PushButton, QStyle.CT_ToolButton):
        return size.expandedTo(QSize(MIN, MIN))
    if kind in (QStyle.CT_CheckBox, QStyle.CT_RadioButton, QStyle.CT_ComboBox, QStyle.CT_SpinBox):
        return size.expandedTo(QSize(0, MIN))
    if kind == QStyle.CT_ItemViewItem:
        return size.expandedTo(QSize(0, ROW))
    return size


def polish(widget):
    """A widget the style polishes: an icon button the code made smaller than MIN grows to it (a check box, a combo or number box: its
    height); a tree's indentation to INDENT. Not a widget whose property touchKeep is set (a panel's title bar buttons), a button with
    words, or a node's own field (property kcField)."""
    if not _on or not isinstance(widget, QWidget) or widget.property("touchKeep") or widget.property("kcField") == "node":
        return
    if isinstance(widget, (QCheckBox, QRadioButton, QComboBox, QAbstractSpinBox)):     # (the style sheet sizes these: not grown())
        if widget.minimumHeight() < MIN and widget.maximumHeight() >= MIN:
            widget.setMinimumHeight(MIN)
    elif isinstance(widget, QAbstractButton) and widget.property("touchBig"):
        widget.setMinimumSize(max(widget.minimumWidth(), BIG), max(widget.minimumHeight(), BIG))
    elif isinstance(widget, QAbstractButton):
        if widget.text() and not isinstance(widget, (QCheckBox, QRadioButton)) and not isinstance(widget, QToolButton):
            return
        if widget.minimumWidth() < MIN or widget.minimumHeight() < MIN:
            widget.setMinimumSize(max(widget.minimumWidth(), MIN), max(widget.minimumHeight(), MIN))
    elif isinstance(widget, QTreeView):
        if 0 < widget.indentation() < INDENT:
            widget.setIndentation(INDENT)


def hit(rects, pos, span=None):
    """Which of rects (drawn side by side) pos presses: the rect itself with the mouse; with touch sizes on, the nearest one
    whose rect grown to MIN (but not into its neighbours' halves; and in height to span, (top, bottom), when given) holds pos.
    The index, or None."""
    for i, r in enumerate(rects):
        if r.contains(pos):
            return i
    if not _on or not rects:
        return None
    best, far = None, None
    for i, r in enumerate(rects):
        grow_w, grow_h = max(0.0, (MIN - r.width()) / 2), max(0.0, (MIN - r.height()) / 2)
        big = r.adjusted(-grow_w, -grow_h, grow_w, grow_h)
        if span is not None:
            big = QRectF(big.x(), min(big.top(), span[0]), big.width(), max(big.bottom(), span[1]) - min(big.top(), span[0]))
        if big.contains(pos):
            d = abs(pos.x() - r.center().x()) + abs(pos.y() - r.center().y())
            if far is None or d < far:
                best, far = i, d
    return best
