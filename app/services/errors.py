class BaseError(Exception):
    code: str
    message: str
    status: int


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
