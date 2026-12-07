from pydantic import BaseModel


class AccountBalance(BaseModel):
    account_id: int
    name: str
    balance_cents: int


class BalanceReport(BaseModel):
    total_balance_cents: int
    accounts: list[AccountBalance]


class MonthlySummary(BaseModel):
    year: int
    month: int
    income_cents: int
    expense_cents: int
    balance_cents: int


class CategoryExpense(BaseModel):
    category_id: int
    name: str
    color: str
    total_cents: int
