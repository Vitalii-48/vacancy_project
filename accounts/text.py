import re

# Max length of the saved profile text (after cleaning).
PROFILE_MAX_LENGTH = 1000

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HANDLE_RE = re.compile(r"(?<!\w)@\w{3,}")  # @username style contacts
# Digits with spaces, dots, dashes, brackets. No \n here, so lines are not glued.
PHONE_RE = re.compile(r"\+?\d[\d \t().-]{7,}\d")


def _drop_phone(match: re.Match) -> str:
    """Remove only real phones (9+ digits). Keep ranges like '2020 - 2023'."""
    digits = sum(ch.isdigit() for ch in match.group())
    return "" if digits >= 9 else match.group()


def clean_resume_text(text: str) -> str:
    """Remove email, phone and @handles. Normalize line breaks and spaces."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = EMAIL_RE.sub("", text)
    text = HANDLE_RE.sub("", text)
    text = PHONE_RE.sub(_drop_phone, text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    return text.strip()
