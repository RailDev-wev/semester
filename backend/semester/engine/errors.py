"""Game-specific exceptions. The server turns these into error messages for players."""


class GameError(Exception):
    """Base class for every expected game problem."""


class InvalidAction(GameError):
    """The player's decision breaks a rule (too many hours, no permit, ...)."""


class InvalidEvent(GameError):
    """An event (from the deck or the LLM) has the wrong shape."""


class WrongPhase(GameError):
    """An action arrived at the wrong moment (e.g. choosing after the round ended)."""


class PlayerNotFound(GameError):
    """No player with this id in the room."""
