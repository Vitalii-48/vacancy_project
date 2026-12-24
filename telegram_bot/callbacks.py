from aiogram.filters.callback_data import CallbackData


class ListCb(CallbackData, prefix="list"):
    """Button: show one page of the vacancy list."""
    source: str
    page: int
    status: str = "all"


class VacancyCb(CallbackData, prefix="vac"):
    """Button: open one vacancy (we handle it in step 12)."""
    id: int
    source: str
    page: int
    status: str = "all"


class MenuCb(CallbackData, prefix="menu"):
    """Button: go back to the list of sources."""


class ActionCb(CallbackData, prefix="act"):
    """Button: set a status (applied, irrelevant, reset) for one vacancy."""
    id: int
    action: str
    source: str
    page: int
    status: str = "all"


class RunCb(CallbackData, prefix="run"):
    """Button: start parsing. source is "all" or one source value."""
    source: str
