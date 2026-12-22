class AIError(Exception):
    """An AI step failed. The text is safe to show to the user."""


class AIQuotaExceeded(AIError):
    """The daily AI limit is used up."""


class AIChatError(AIError):
    """The follow-up cannot run (no chat, limit reached, profile changed)."""
