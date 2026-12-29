class GolazoError(Exception):
    """A failure the user can act on. The CLI prints its message to stderr and exits 1."""


class NotSettled(GolazoError):
    """The feed contradicts itself for a moment, as after a sending-off. Reading it again can pass."""
