from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async

from jobs.exceptions import ParseNotAllowed
from jobs.queries import (
    VALID_STATUSES,
    get_available_sources,
    get_vacancy,
    get_vacancy_page)
from jobs.services import (
    STATUS_FIELDS,
    set_vacancy_status,
    start_parse,
    start_parse_all,
)
from telegram_bot.callbacks import ActionCb, ListCb, MenuCb, RunCb, VacancyCb
from telegram_bot.keyboards import (
    sources_keyboard,
    vacancies_keyboard,
    vacancy_card_keyboard,
)
from telegram_bot.middlewares import AuthMiddleware
from telegram_bot.constants import PER_PAGE, STATUS_LABELS


router = Router()
router.message.filter(F.chat.type == "private")
router.message.middleware(AuthMiddleware())
router.callback_query.middleware(AuthMiddleware())


@router.message(Command("vacancies"))
async def cmd_vacancies(message: Message, user):
    sources = await sync_to_async(get_available_sources)()
    if not sources:
        await message.answer("Вакансій поки немає.")
        return
    await message.answer("Оберіть джерело вакансій:", reply_markup=sources_keyboard(sources))


@router.callback_query(MenuCb.filter())
async def back_to_sources(call: CallbackQuery, user):
    if not isinstance(call.message, Message):
        await call.answer()
        return
    sources = await sync_to_async(get_available_sources)()
    await call.message.edit_text("Оберіть джерело вакансій:", reply_markup=sources_keyboard(sources))
    await call.answer()


@router.callback_query(ListCb.filter())
async def show_page(call: CallbackQuery, callback_data: ListCb, user):
    if not isinstance(call.message, Message):
        await call.answer()
        return

    sources = await sync_to_async(get_available_sources)()
    labels = dict(sources)
    source = callback_data.source
    status = callback_data.status
    if source != "all" and source not in labels:
        await call.answer("Невідоме джерело.", show_alert=True)
        return
    # Button data can be forged, so accept only known statuses.
    if status not in VALID_STATUSES:
        await call.answer("Невідомий фільтр.", show_alert=True)
        return

    vacancies, page, pages = await sync_to_async(get_vacancy_page)(
        user, None if source == "all" else source, status, callback_data.page, PER_PAGE,
    )

    title = f"{'Всі джерела' if source == 'all' else labels[source]} · {STATUS_LABELS[status]}"
    if not vacancies:
        text = f"{title}: вакансій не знайдено."
    else:
        text = f"{title}. Сторінка {page} з {pages}:"

    try:
        await call.message.edit_text(
            text, reply_markup=vacancies_keyboard(vacancies, source, status, page, pages),
        )
    except TelegramBadRequest:
        pass  # the user pressed the filter that is already active: nothing changes
    await call.answer()


def _card_text(v) -> str:
    """Plain text of the vacancy card. No parse_mode, so no escaping needed."""
    if v.user_applied:
        status = "✅ Відгукнувся"
    elif v.user_irrelevant:
        status = "❌ Нерелевантна"
    else:
        status = "—"
    return (
        f"{v.title}\n"
        f"🏢 {v.company}\n"
        f"🏠 {v.location}\n"
        f"🌐 {v.get_source_display()}\n"
        f"📅 {v.shown_date:%d.%m.%Y}{' (дата додавання)' if v.date_is_estimated else ''}\n"
        f"🏷️ Статус: {status}"
    )


async def _show_card(call: CallbackQuery, user, vacancy_id: int, source: str, page: int, status: str):
    """Load the vacancy and show its card in the same message."""
    vacancy = await sync_to_async(get_vacancy)(user, vacancy_id)
    if vacancy is None:
        await call.answer("Вакансію не знайдено.", show_alert=True)
        return
    try:
        await call.message.edit_text(
            _card_text(vacancy),
            reply_markup=vacancy_card_keyboard(vacancy, source, page, status),
        )
    except TelegramBadRequest:
        pass
    await call.answer()


@router.callback_query(VacancyCb.filter())
async def open_vacancy(call: CallbackQuery, callback_data: VacancyCb, user):
    if not isinstance(call.message, Message):
        await call.answer()
        return
    await _show_card(call, user, callback_data.id, callback_data.source, callback_data.page, callback_data.status)


@router.callback_query(ActionCb.filter())
async def change_status(call: CallbackQuery, callback_data: ActionCb, user):
    if not isinstance(call.message, Message):
        await call.answer()
        return

    # Button data can be forged, so accept only known actions.
    if callback_data.action not in STATUS_FIELDS:
        await call.answer("Невідома дія.", show_alert=True)
        return

    vacancy = await sync_to_async(get_vacancy)(user, callback_data.id)
    if vacancy is None:
        await call.answer("Вакансію не знайдено.", show_alert=True)
        return

    await sync_to_async(set_vacancy_status)(user, vacancy, callback_data.action)
    await _show_card(call, user, callback_data.id, callback_data.source, callback_data.page, callback_data.status)


@router.callback_query(RunCb.filter())
async def run_parsers(call: CallbackQuery, callback_data: RunCb, user):
    """Start parsing. The cooldown and other rules live in the service."""
    source = callback_data.source

    if source == "all":
        started, skipped = await sync_to_async(start_parse_all)(user)
        parts = []
        if started:
            parts.append("Запущено: " + ", ".join(started))
        parts.extend(skipped)
        text = "\n".join(parts) or "Нічого не запущено."
    else:
        try:
            # start_parse checks that the source is known (button data can be forged).
            await sync_to_async(start_parse)(user, source)
        except ParseNotAllowed as e:
            text = str(e)  # our own text, safe to show
        else:
            text = "Парсинг запущено. Відкрийте джерело знову за хвилину."

    # A popup is enough: the list on the screen stays as it is.
    # Telegram allows at most 200 characters in a popup.
    await call.answer(text[:200], show_alert=True)
