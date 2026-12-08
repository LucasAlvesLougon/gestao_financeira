from app.models import Category
from app.models.enums import TransactionType

# Cores do sistema de design Obsidiana (tokens cat-*, income e expense).
DEFAULT_CATEGORIES = [
    ("Salário", TransactionType.INCOME, "#4FD1A1"),
    # Estornos, reembolsos e outras entradas que não são salário.
    ("Outras receitas", TransactionType.INCOME, "#2FA37F"),
    ("Alimentação", TransactionType.EXPENSE, "#6FB3FF"),
    ("Moradia", TransactionType.EXPENSE, "#D9B26A"),
    ("Transporte", TransactionType.EXPENSE, "#BFAE96"),
    ("Lazer", TransactionType.EXPENSE, "#FF7A6B"),
]

def build_default_categories(user_id: int) -> list[Category]:
    return [
        Category(name=name, type=type_, color=color, user_id=user_id)
        for name, type_, color in DEFAULT_CATEGORIES
    ]