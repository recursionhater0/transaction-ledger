from enum import StrEnum


class EventType(StrEnum):
    ACCOUNT_OPENED = "AccountOpened"
    MONEY_DEBITED = "MoneyDebited"
    MONEY_CREDITED = "MoneyCredited"
