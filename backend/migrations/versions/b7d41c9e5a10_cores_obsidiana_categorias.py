"""troca as cores padrão antigas das categorias pelas do sistema Obsidiana

Só muda categorias que ainda têm exatamente a cor padrão antiga; cores
escolhidas pelo usuário ficam como estão.

Revision ID: b7d41c9e5a10
Revises: 4ac0b66645d2
"""
from alembic import op

revision = "b7d41c9e5a10"
down_revision = "4ac0b66645d2"
branch_labels = None
depends_on = None

CORES = {
    "#2E7D32": "#4FD1A1",
    "#00897B": "#2FA37F",
    "#EF6C00": "#6FB3FF",
    "#1565C0": "#D9B26A",
    "#6A1B9A": "#BFAE96",
    "#C2185B": "#FF7A6B",
}


def _trocar(mapa: dict[str, str]) -> None:
    for antiga, nova in mapa.items():
        op.execute(f"UPDATE categories SET color = '{nova}' WHERE color = '{antiga}'")


def upgrade() -> None:
    _trocar(CORES)


def downgrade() -> None:
    _trocar({nova: antiga for antiga, nova in CORES.items()})
