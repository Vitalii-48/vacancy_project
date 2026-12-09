from telegram_bot.callbacks import ActionCb, ListCb
from telegram_bot.keyboards import vacancies_keyboard


def test_list_button_keeps_status():
    data = ListCb(source="DOU.ua", page=2, status="applied").pack()
    assert ListCb.unpack(data).status == "applied"


def test_longest_button_fits_telegram_limit():
    data = ActionCb(
        id=999999, action="irrelevant", source="Robota.ua", page=99, status="irrelevant"
    ).pack()
    assert len(data.encode()) <= 64


def test_current_filter_is_marked():
    keyboard = vacancies_keyboard([], "DOU.ua", "applied", 1, 1)
    texts = [b.text for row in keyboard.inline_keyboard for b in row]
    assert "✓ Відгукнуті" in texts
    assert "Усі" in texts