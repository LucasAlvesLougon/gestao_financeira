from app.models import Category
from app.models.enums import TransactionType

DEFAULT_CATEGORIES = [
    ("Salário", TransactionType.INCOME, "#2E7D32"),
    # Estornos, reembolsos e outras entradas que não são salário.
    ("Outras receitas", TransactionType.INCOME, "#00897B"),
    ("Alimentação", TransactionType.EXPENSE, "#EF6C00"),
    ("Moradia", TransactionType.EXPENSE, "#1565C0"),
    ("Transporte", TransactionType.EXPENSE, "#6A1B9A"),
    ("Lazer", TransactionType.EXPENSE, "#C2185B"),
]

def build_default_categories(user_id: int) -> list[Category]:
    return [
        Category(name=name, type=type_, color=color, user_id=user_id)
        for name, type_, color in DEFAULT_CATEGORIES
    ]