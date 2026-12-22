from asgiref.sync import sync_to_async
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import aget_object_or_404, render
from django.views.decorators.http import require_http_methods

from accounts.exceptions import ProfileError
from accounts.queries import get_profile_text
from accounts.services import delete_profile, save_profile
from accounts.text import clean_resume_text

from jobs.models import Vacancy

from .constants import AI_MAX_FOLLOWUPS
from .exceptions import AIChatError, AIError
from .forms import QuestionForm, ResumeForm
from .limits import remaining_requests
from .service import follow_up, load_vacancy_text, start_analysis

SESSION_KEY = "ai_chat"

# These views are async: waiting for the AI or for a vacancy page must not block the server.
# The profile functions of `accounts` are short and synchronous, so they run through sync_to_async.


def _profile_button(saved: str | None, current: str) -> str:
    """Which profile button to show: save, update or delete."""
    if saved is None:
        return "save"
    if not current or saved == current:
        return "delete"
    return "update"


async def _get_chat(request, vacancy: Vacancy) -> dict | None:
    """The chat of THIS vacancy from the session, or None."""
    chat = await request.session.aget(SESSION_KEY)
    return chat if chat and chat.get("vacancy_id") == vacancy.pk else None


async def _render(request, user, vacancy: Vacancy, form: ResumeForm):
    chat = await _get_chat(request, vacancy)
    current = clean_resume_text(form["resume_text"].value() or "")
    saved = await sync_to_async(get_profile_text)(user)
    context = {
        "vacancy": vacancy,
        "form": form,
        "question_form": QuestionForm(),
        "has_chat": chat is not None,
        "turns": chat["turns"] if chat else [],
        "no_description": bool(chat and chat["no_description"]),
        "followups_left": AI_MAX_FOLLOWUPS - chat["followups"] if chat else 0,
        "remaining": await remaining_requests(user),
        "profile_button": _profile_button(saved, current),
        # The warning is shown whenever the field is empty.
        "vacancy_text_missing": not (form["vacancy_text"].value() or "").strip(),
    }
    # Rendering reads request.user and the messages lazily (synchronous database access),
    # so it runs in a thread. It is fast: no network here.
    return await sync_to_async(render)(request, "ai_helper/analyze.html", context)


async def _analyze(request, user, vacancy):
    form = ResumeForm(request.POST)
    if not form.is_valid():
        return await _render(request, user, vacancy, form)
    text = form.cleaned_data["resume_text"]
    if not text:
        form.add_error("resume_text", "Вставте текст з резюме.")
        return await _render(request, user, vacancy, form)

    await request.session.apop(SESSION_KEY, None)  # a new analysis starts a new chat
    try:
        chat = await start_analysis(user, vacancy, text, form.cleaned_data["vacancy_text"])
    except AIError as e:
        messages.error(request, str(e))  # the text is written by us, safe to show
    else:
        await request.session.aset(SESSION_KEY, chat)
    return await _render(request, user, vacancy, form)


async def _ask(request, user, vacancy):
    form = ResumeForm(request.POST)
    question_form = QuestionForm(request.POST)
    chat = await _get_chat(request, vacancy)

    if chat is None:
        messages.error(request, "Спочатку натисніть «Проаналізувати».")
    elif not form.is_valid():
        pass  # the errors are shown next to the field
    elif not question_form.is_valid():
        messages.error(request, "Введіть запитання (до 500 символів).")
    else:
        try:
            new_chat = await follow_up(
                user,
                vacancy,
                chat,
                form.cleaned_data["resume_text"],
                form.cleaned_data["vacancy_text"],
                question_form.cleaned_data["question"],
            )
        except AIChatError as e:
            messages.warning(request, str(e))
        except AIError as e:
            messages.error(request, str(e))
        else:
            await request.session.aset(SESSION_KEY, new_chat)
    return await _render(request, user, vacancy, form)


async def _profile_save(request, user, vacancy):
    form = ResumeForm(request.POST)
    if form.is_valid():
        try:
            # The profile is ALWAYS taken from the logged-in user, never from the form.
            await sync_to_async(save_profile)(user, form.cleaned_data["resume_text"])
        except ProfileError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "Профіль збережено.")
    # No redirect: the page is shown again with what the user typed,
    # so a pasted vacancy text is not lost (saving a profile is safe to repeat).
    return await _render(request, user, vacancy, form)


async def _profile_delete(request, user, vacancy):
    await sync_to_async(delete_profile)(user)
    messages.success(request, "Дані профілю видалено.")
    return await _render(request, user, vacancy, ResumeForm(request.POST))


ACTIONS = {
    "analyze": _analyze,
    "ask": _ask,
    "profile_save": _profile_save,
    "profile_update": _profile_save,
    "profile_delete": _profile_delete,
}


@login_required
@require_http_methods(["GET", "POST"])
async def ai_analyze(request, vacancy_id):
    """The AI page of one vacancy. Only for logged-in users."""
    user = await request.auser()  # request.user is lazy and synchronous: not for async code
    vacancy = await aget_object_or_404(Vacancy, pk=vacancy_id)

    if request.method == "GET":
        # Opening the page always starts clean: the old chat is erased.
        await request.session.apop(SESSION_KEY, None)
        form = ResumeForm(initial={
            "resume_text": await sync_to_async(get_profile_text)(user) or "",
            # Loaded now (DOU only), so the user sees what the AI will get and can fix it.
            "vacancy_text": await load_vacancy_text(vacancy) or "",
        })
        return await _render(request, user, vacancy, form)

    handler = ACTIONS.get(request.POST.get("action", ""))
    if handler is None:
        return HttpResponseBadRequest("Unknown action")
    return await handler(request, user, vacancy)
