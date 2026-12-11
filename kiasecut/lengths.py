"""How long a new still clip is (a picture, a shape, a path, a static compound) and a new text: 設定 ▸ 編輯 sets them
(ui/habits.py hands them over); the defaults are the lengths these always had."""

state = {"still_us": 5_000_000, "text_us": 3_000_000}


def still_us():
    return state["still_us"]


def text_us():
    return state["text_us"]
