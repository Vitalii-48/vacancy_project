from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from jobs.sources import LOCAL_SOURCES, WEB_SOURCES, sources_label

from .callbacks import ActionCb, ListCb, MenuCb, RunCb, VacancyCb
from .constants import STATUS_FILTERS


def sources_keyboard(sources) -> InlineKeyboardMarkup:
    """One row per source: show its vacancies and refresh it."""
    rows = [[
        InlineKeyboardButton(
            text="🌐 Всі джерела",
            callback_data=ListCb(source="all", page=1).pack(),
        ),
        InlineKeyboardButton(
            text="🔄 Оновити джерела",
            callback_data=RunCb(source="all").pack(),
        ),
    ]]
    for value, label in sources:
        if value in LOCAL_SOURCES:
            # The same callback: the handler answers with "only local" in a popup.
            second = InlineKeyboardButton(
                text="ℹ Лише локально",
                callback_data=RunCb(source=value).pack(),
            )
        else:
            second = InlineKeyboardButton(
                text=f"🔄 Оновити {label}",
                callback_data=RunCb(source=value).pack(),
            )
        rows.append([
            InlineKeyboardButton(
                text=label,
                callback_data=ListCb(source=value, page=1).pack(),
            ),
            second,
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def vacancies_keyboard(vacancies, source, status, page, pages) -> InlineKeyboardMarkup:
    """Filter buttons, one button per vacancy, Back/Next, then "to sources"."""
    # Two rows of two: four long labels do not fit in one row.
    filter_buttons = [
        InlineKeyboardButton(
            text=f"✅ {label}" if value == status else f"⬜ {label}",            callback_data=ListCb(source=source, page=1, status=value).pack(),
        )
        for value, label in STATUS_FILTERS
    ]
    rows = [filter_buttons[:2], filter_buttons[2:]]

    for v in vacancies:
        text = f"{v.title} · {v.company}"[:60]
        rows.append([InlineKeyboardButton(
            text=text,
            callback_data=VacancyCb(id=v.id, source=source, page=page, status=status).pack(),
        )])

    nav = []
    if page > 1:
        nav.append(InlineKeyboardButton(
            text="← Назад",
            callback_data=ListCb(source=source, page=page - 1, status=status).pack(),
        ))
    if page < pages:
        nav.append(InlineKeyboardButton(
            text="Далі →",
            callback_data=ListCb(source=source, page=page + 1, status=status).pack(),
        ))
    if nav:
        rows.append(nav)

    rows.append([InlineKeyboardButton(
        text="⬅️ До джерел", callback_data=MenuCb().pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def vacancy_card_keyboard(vacancy, source, page, status) -> InlineKeyboardMarkup:
    """Open link, status buttons, back to the same filtered list."""

    def action(text, name):
        return InlineKeyboardButton(
            text=text,
            callback_data=ActionCb(
                id=vacancy.id, action=name, source=source, page=page, status=status
            ).pack(),
        )

    rows = [
        [InlineKeyboardButton(text="🔗 Відкрити вакансію", url=vacancy.link)],
        [action("✅ Відгукнувся", "applied"), action("❌ Нерелевантна", "irrelevant")],
        [action("↩️ Скинути", "reset")],
        [InlineKeyboardButton(
            text="← До списку",
            callback_data=ListCb(source=source, page=page, status=status).pack(),
        )],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)