import re

from app.services.categories import DEFAULT_CATEGORIES


def test_cores_padrao_sao_hex_unicas():
    cores = [c for _, _, c in DEFAULT_CATEGORIES]
    assert all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in cores)
    assert len(set(cores)) == len(cores)
