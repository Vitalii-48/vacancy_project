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
    assert "✅ Відгукнуті" in texts
    assert "⬜ Усі" in texts


def test_sources_keyboard_buttons_have_valid_status():
    from telegram_bot.keyboards import sources_keyboard

    keyboard = sources_keyboard([("DOU.ua", "DOU")])

    for row in keyboard.inline_keyboard:
        for button in row:
            if button.callback_data and button.callback_data.startswith("list:"):
                data = ListCb.unpack(button.callback_data)
                assert data.status == "all"


def test_local_source_has_info_button_instead_of_refresh():
    from telegram_bot.keyboards import sources_keyboard

    keyboard = sources_keyboard([("Work.ua", "Work.ua · лише локально")])
    texts = [b.text for row in keyboard.inline_keyboard for b in row]

    assert "ℹ Лише локально" in texts
    assert not any(t.startswith("🔄 Оновити Work.ua") for t in texts)
