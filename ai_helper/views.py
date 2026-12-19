from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render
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


def _profile_button(saved: str | None, current: str) -> str:
    """Which profile button to show: save, update or delete."""
    if saved is None:
        return "save"
    if not current or saved == current:
        return "delete"
    return "update"


def _get_chat(request, vacancy: Vacancy) -> dict | None:
    """The chat of THIS vacancy from the session, or None."""
    chat = request.session.get(SESSION_KEY)
    return chat if chat and chat.get("vacancy_id") == vacancy.pk else None


def _render(request, vacancy: Vacancy, form: ResumeForm):
    chat = _get_chat(request, vacancy)
    current = clean_resume_text(form["resume_text"].value() or "")
    return render(request, "ai_helper/analyze.html", {
        "vacancy": vacancy,
        "form": form,
        "question_form": QuestionForm(),
        "has_chat": chat is not None,
        "turns": chat["turns"] if chat else [],
        "no_description": bool(chat and chat["no_description"]),
        "followups_left": AI_MAX_FOLLOWUPS - chat["followups"] if chat else 0,
        "remaining": remaining_requests(request.user),
        "profile_button": _profile_button(get_profile_text(request.user), current),
        # The warning is shown whenever the field is empty.
        "vacancy_text_missing": not (form["vacancy_text"].value() or "").strip(),
    })


def _analyze(request, vacancy):
    form = ResumeForm(request.POST)
    if not form.is_valid():
        return _render(request, vacancy, form)
    text = form.cleaned_data["resume_text"]
    if not text:
        form.add_error("resume_text", "Вставте текст з резюме.")
        return _render(request, vacancy, form)

    request.session.pop(SESSION_KEY, None)  # a new analysis starts a new chat
    try:
        request.session[SESSION_KEY] = start_analysis(
            request.user, vacancy, text, form.cleaned_data["vacancy_text"]
        )
    except AIError as e:
        messages.error(request, str(e))  # the text is written by us, safe to show
    return _render(request, vacancy, form)


def _ask(request, vacancy):
    form = ResumeForm(request.POST)
    question_form = QuestionForm(request.POST)
    chat = _get_chat(request, vacancy)

    if chat is None:
        messages.error(request, "Спочатку натисніть «Проаналізувати».")
    elif not form.is_valid():
        pass  # the errors are shown next to the field
    elif not question_form.is_valid():
        messages.error(request, "Введіть запитання (до 500 символів).")
    else:
        try:
            request.session[SESSION_KEY] = follow_up(
                request.user,
                chat,
                form.cleaned_data["resume_text"],
                form.cleaned_data["vacancy_text"],
                question_form.cleaned_data["question"],
            )
        except AIChatError as e:
            messages.warning(request, str(e))
        except AIError as e:
            messages.error(request, str(e))
    return _render(request, vacancy, form)


def _profile_save(request, vacancy):
    form = ResumeForm(request.POST)
    if form.is_valid():
        try:
            # The profile is ALWAYS taken from request.user, never from the form.
            save_profile(request.user, form.cleaned_data["resume_text"])
        except ProfileError as e:
            messages.error(request, str(e))
        else:
            messages.success(request, "Профіль збережено.")
    # No redirect: the page is shown again with what the user typed,
    # so a pasted vacancy text is not lost (saving a profile is safe to repeat).
    return _render(request, vacancy, form)


def _profile_delete(request, vacancy):
    delete_profile(request.user)
    messages.success(request, "Дані профілю видалено.")
    return _render(request, vacancy, ResumeForm(request.POST))

ACTIONS = {
    "analyze": _analyze,
    "ask": _ask,
    "profile_save": _profile_save,
    "profile_update": _profile_save,
    "profile_delete": _profile_delete,
}


@login_required
@require_http_methods(["GET", "POST"])
def ai_analyze(request, vacancy_id):
    """The AI page of one vacancy. Only for logged-in users."""
    vacancy = get_object_or_404(Vacancy, pk=vacancy_id)

    if request.method == "GET":
        # Opening the page always starts clean: the old chat is erased.
        request.session.pop(SESSION_KEY, None)
        form = ResumeForm(initial={
            "resume_text": get_profile_text(request.user) or "",
            # Loaded now (DOU only), so the user sees what the AI will get and can fix it.
            "vacancy_text": load_vacancy_text(vacancy) or "",
        })
        return _render(request, vacancy, form)

    handler = ACTIONS.get(request.POST.get("action", ""))
    if handler is None:
        return HttpResponseBadRequest("Unknown action")
    return handler(request, vacancy)