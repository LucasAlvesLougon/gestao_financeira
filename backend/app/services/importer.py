"""Leitura de extratos em CSV (Nubank e formato genérico).

Formatos reconhecidos pelo cabeçalho:

* Fatura do cartão Nubank: ``date,title,amount`` (às vezes com ``category``).
  Valor positivo é compra (despesa); negativo é estorno (receita) ou o
  pagamento da própria fatura, que é ignorado por padrão.
* Extrato da conta Nubank (NuConta): ``Data,Valor,Identificador,Descrição``.
  Valor negativo é saída (despesa), positivo é entrada (receita).
* Genérico: qualquer CSV com colunas de data, valor e descrição. Segue a
  convenção de extrato bancário: negativo é despesa.

Os valores viram centavos inteiros com ``Decimal`` (nunca ``float``).
"""

import csv
import datetime as dt
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.models.enums import TransactionType

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
MAX_DESCRIPTION = 255

FORMAT_CARD = "nubank_card"
FORMAT_ACCOUNT = "nubank_account"
FORMAT_GENERIC = "generic"


class ImportFormatError(ValueError):
    """O arquivo não pôde ser lido como extrato."""


@dataclass
class ParsedRow:
    line: int
    date: dt.date
    description: str
    amount_cents: int  # sempre positivo; o sentido está em `type`
    type: TransactionType
    external_id: str
    skip_reason: str | None = None


@dataclass
class ParseError:
    line: int
    message: str


@dataclass
class ParseResult:
    format: str
    rows: list[ParsedRow]
    errors: list[ParseError]


def normalize(text: str) -> str:
    """Minúsculas, sem acentos e com espaços simples: base para comparar textos."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", without_accents).strip().lower()


def decode(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Planilhas salvas no Windows costumam vir em Latin-1.
        return content.decode("latin-1")


def parse_amount(raw: str) -> int:
    """Texto de valor para centavos com sinal: '-1.234,56', '50.00', 'R$ 10,5'."""
    text = raw.strip().replace("R$", "").replace(" ", "").replace(" ", "")
    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    text = text.strip("-+()")
    if not text:
        raise ValueError("valor vazio")

    if "," in text and "." in text:
        # O separador que aparece por último é o decimal.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"valor inválido: {raw!r}") from exc

    cents = int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return -cents if negative else cents


def parse_date(raw: str) -> dt.date:
    text = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"data inválida: {raw!r}")


DATE_COLUMNS = ("data", "date", "data lancamento", "data da transacao", "dt")
AMOUNT_COLUMNS = ("valor", "amount", "value", "valor (r$)", "quantia")
DESCRIPTION_COLUMNS = ("descricao", "title", "description", "historico", "estabelecimento", "titulo")


def _find(headers: list[str], options: tuple[str, ...]) -> int | None:
    for option in options:
        if option in headers:
            return headers.index(option)
    return None


def _detect(headers: list[str]) -> tuple[str, int, int, int, int | None]:
    """Devolve (formato, col_data, col_valor, col_descricao, col_identificador)."""
    if {"date", "title", "amount"} <= set(headers):
        return FORMAT_CARD, headers.index("date"), headers.index("amount"), headers.index("title"), None
    if {"data", "valor", "identificador", "descricao"} <= set(headers):
        return (
            FORMAT_ACCOUNT,
            headers.index("data"),
            headers.index("valor"),
            headers.index("descricao"),
            headers.index("identificador"),
        )
    date_col = _find(headers, DATE_COLUMNS)
    amount_col = _find(headers, AMOUNT_COLUMNS)
    description_col = _find(headers, DESCRIPTION_COLUMNS)
    if date_col is None or amount_col is None or description_col is None:
        raise ImportFormatError(
            "Não reconheci o formato do arquivo. Envie a fatura do cartão Nubank "
            "(date, title, amount), o extrato da conta Nubank (Data, Valor, "
            "Identificador, Descrição) ou um CSV com colunas de data, valor e descrição."
        )
    return FORMAT_GENERIC, date_col, amount_col, description_col, None


# Movimentos que, por padrão, não entram: contá-los duplicaria valores que já
# aparecem em outro lugar (compras do cartão x pagamento da fatura).
CARD_PAYMENT = ("pagamento recebido",)
ACCOUNT_SKIP = {
    "pagamento de fatura": "Pagamento da fatura do cartão (as compras já entram pela fatura)",
    "aplicacao rdb": "Aplicação em investimento",
    "resgate rdb": "Resgate de investimento",
}


def _skip_reason(fmt: str, description: str, signed_cents: int) -> str | None:
    text = normalize(description)
    if fmt == FORMAT_CARD and signed_cents < 0 and text.startswith(CARD_PAYMENT):
        return "Pagamento da fatura (não é gasto nem receita)"
    if fmt == FORMAT_ACCOUNT:
        for needle, reason in ACCOUNT_SKIP.items():
            if needle in text:
                return reason
    return None


def _hash_id(fmt: str, date: dt.date, signed_cents: int, description: str, occurrence: int) -> str:
    """Identidade estável de uma linha sem identificador próprio.

    `occurrence` diferencia linhas idênticas no mesmo arquivo (dois cafés iguais
    no mesmo dia continuam sendo dois lançamentos), mas reenviar o mesmo
    arquivo gera os mesmos identificadores.
    """
    key = f"{fmt}|{date.isoformat()}|{signed_cents}|{normalize(description)}|{occurrence}"
    return f"{fmt}:{hashlib.sha256(key.encode()).hexdigest()[:40]}"


def parse_statement(content: bytes) -> ParseResult:
    if len(content) > MAX_FILE_BYTES:
        raise ImportFormatError("Arquivo grande demais (máximo de 2 MB).")
    text = decode(content).strip()
    if not text:
        raise ImportFormatError("O arquivo está vazio.")

    first_line = text.splitlines()[0]
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    headers = [normalize(h) for h in next(reader)]
    fmt, date_col, amount_col, description_col, id_col = _detect(headers)

    rows: list[ParsedRow] = []
    errors: list[ParseError] = []
    seen: dict[tuple, int] = {}

    for line_number, record in enumerate(reader, start=2):
        if not any(cell.strip() for cell in record):
            continue
        if len(rows) + len(errors) >= MAX_ROWS:
            raise ImportFormatError(f"O arquivo tem mais de {MAX_ROWS} linhas.")
        try:
            date = parse_date(record[date_col])
            signed = parse_amount(record[amount_col])
            description = record[description_col].strip()[:MAX_DESCRIPTION]
        except (IndexError, ValueError) as exc:
            errors.append(ParseError(line_number, str(exc) or "linha incompleta"))
            continue
        if signed == 0:
            errors.append(ParseError(line_number, "valor zero"))
            continue

        # Fatura do cartão: positivo é compra. Extratos: negativo é saída.
        is_expense = signed > 0 if fmt == FORMAT_CARD else signed < 0

        if id_col is not None and id_col < len(record) and record[id_col].strip():
            external_id = f"{fmt}:{record[id_col].strip()[:60]}"
        else:
            key = (date, signed, normalize(description))
            seen[key] = seen.get(key, 0) + 1
            external_id = _hash_id(fmt, date, signed, description, seen[key])

        rows.append(
            ParsedRow(
                line=line_number,
                date=date,
                description=description,
                amount_cents=abs(signed),
                type=TransactionType.EXPENSE if is_expense else TransactionType.INCOME,
                external_id=external_id,
                skip_reason=_skip_reason(fmt, description, signed),
            )
        )

    return ParseResult(format=fmt, rows=rows, errors=errors)
