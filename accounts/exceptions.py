class LinkError(Exception):
    """Linking failed. The text is safe to show to the user."""


class ProfileError(Exception):
    """The profile cannot be saved. The text is safe to show to the user."""