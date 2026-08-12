class InsufficientFundsError(Exception):
    pass


class AccountNotFoundError(Exception):
    pass


class TransferConflictError(Exception):
    pass


class SameAccountError(Exception):
    pass
