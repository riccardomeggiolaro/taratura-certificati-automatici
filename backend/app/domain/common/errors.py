class DomainError(Exception):
    """Errore di dominio con codice HTTP suggerito."""

    status_code = 400

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    """Conflitto di concorrenza (versione obsoleta) o vincolo violato."""

    status_code = 409


class ForbiddenError(DomainError):
    status_code = 403


class BusinessRuleError(DomainError):
    status_code = 422
