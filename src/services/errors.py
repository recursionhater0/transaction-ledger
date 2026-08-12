from pydantic import BaseModel


class BaseError(Exception):
    code: str
    message: str
    status: int


class ErrorInfo(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorInfo


class InsufficientFundsError(BaseError):
    code = "insufficient_funds"
    message = "Account balance is too low for this transfer"
    status = 409


class AccountNotFoundError(BaseError):
    code = "account_not_found"
    message = "Account not found"
    status = 404


class TransferConflictError(BaseError):
    code = "transfer_conflict"
    message = "Transfer id is already used with other values"
    status = 409


class SameAccountError(BaseError):
    code = "same_account"
    message = "Transfer to the same account"
    status = 409


class TooManyRetriesError(BaseError):
    code = "too_many_retries"
    message = "The transfer met too many conflicts, try again"
    status = 503


class DatabaseUnavailableError(BaseError):
    code = "database_unavailable"
    message = "The database is not available, try again later"
    status = 503


class ValidationError(BaseError):
    code = "validation_error"
    message = "Request does not match the expected format"
    status = 422
