"""Парсер доходов и расходов: читает сообщения из файла и пишет отчёт."""

import sys
from pathlib import Path

BASE_CURRENCY = "KGS"

# Сколько сомов стоит одна единица валюты
EXCHANGE_RATES = {
    "KGS": 1.0,
    "USD": 87.0,
    "EUR": 95.0,
    "RUB": 0.95,
}

# Все варианты записи валют -> единый код
CURRENCY_MAP = {
    "$": "USD",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "₽": "RUB",
    "rub": "RUB",
    "с.": "KGS",  # русская буква "с"
    "c.": "KGS",  # латинская буква "c", выглядит так же
    "сом": "KGS",
    "som": "KGS",
    "kgs": "KGS",
}

# Глаголы точно указывают направление денег, поэтому проверяются первыми
INCOME_ACTIONS = {"received", "earned"}
EXPENSE_ACTIONS = {"paid", "spent", "bought"}

# Остальные слова только подсказывают тип
INCOME_KEYWORDS = {"salary", "bonus", "freelance", "income", "deposit"}
EXPENSE_KEYWORDS = {"expense", "bill", "purchase", "coffee"}

FILLER_WORDS = {"for", "from", "to", "on", "at", "in"}
PUNCTUATION = ".,!?:;-+"
TEMPLATE_HEADER = "# TEMPLATE:"


def read_lines(path: str) -> list[str]:
    """Читает файл и возвращает непустые строки без пробелов по краям."""
    text = Path(path).read_text(encoding="utf-8-sig")
    return [line.strip() for line in text.splitlines() if line.strip()]


def parse_number(text: str) -> float | None:
    """
    Превращает текст в число. Если число испорчено, возвращает None.
    '1,500.50' -> 1500.5, '4,50' -> 4.5, '1.2.3' -> None
    """
    whole, dot, fraction = text.partition(".")
    groups = whole.split(",")

    if len(groups) > 1:
        # Запятая делит тысячи, если после неё всегда ровно 3 цифры
        is_thousands = groups[0] not in ("", "0") and len(groups[0]) <= 3
        is_thousands = is_thousands and all(len(g) == 3 for g in groups[1:])
        if is_thousands:
            whole = "".join(groups)
        elif len(groups) == 2 and not dot:
            whole, fraction = groups  # запятая отделяет дробную часть
        else:
            return None

    if not whole.isdecimal() or (fraction and not fraction.isdecimal()):
        return None
    return float(f"{whole}.{fraction or '0'}")


def detect_currency(token: str) -> str | None:
    """Возвращает код валюты, если слово является валютой: 'som' -> 'KGS'."""
    clean = token.strip(",;:!?").lower()
    if clean in CURRENCY_MAP:
        return CURRENCY_MAP[clean]
    return CURRENCY_MAP.get(clean.rstrip("."))


def split_money_token(token: str) -> tuple[str | None, float | None, str | None]:
    """
    Разбирает слово, где знак, число и валюта могут быть слиты вместе.
    '-4.50$' -> ('-', 4.5, 'USD'), '$50' -> (None, 50.0, 'USD')
    Если слово не похоже на сумму, возвращает (None, None, None).
    """
    nothing = (None, None, None)
    text = token.strip(",;:!?")

    # Делим слово на три части: до числа, само число, после числа
    start = 0
    while start < len(text) and not text[start].isdecimal():
        start += 1
    end = start
    while end < len(text) and (text[end].isdecimal() or text[end] in ".,"):
        end += 1

    prefix, number, suffix = text[:start], text[start:end], text[end:]
    amount = parse_number(number.rstrip(".,"))
    if amount is None:
        return nothing

    sign = None
    for symbol in "+-":
        if symbol in prefix:
            sign = symbol
            prefix = prefix.replace(symbol, "", 1)

    # Всё, что приклеено к числу, обязано быть валютой
    currency = None
    for part in (prefix, suffix):
        if part:
            currency = detect_currency(part) or detect_currency(part + ".")
            if currency is None:
                return nothing
    return sign, amount, currency


def find_amount_index(words: list[str]) -> int | None:
    """
    Выбирает, какое из чисел в строке является суммой.
    Порядок: число с валютой, число рядом с валютой, число со знаком, первое число.
    """
    parsed = [split_money_token(word) for word in words]
    numbers = [i for i, (_, amount, _) in enumerate(parsed) if amount is not None]

    for i in numbers:
        if parsed[i][2] is not None:
            return i
    for i in numbers:
        if i + 1 < len(words) and detect_currency(words[i + 1]):
            return i
    for i in numbers:
        if i > 0 and detect_currency(words[i - 1]):
            return i
    for i in numbers:
        if parsed[i][0] is not None:
            return i
    return numbers[0] if numbers else None


def find_currency_index(words: list[str], amount_index: int | None) -> int | None:
    """Ищет слово-валюту: сначала рядом с суммой, потом во всей строке."""
    order = list(range(len(words)))
    if amount_index is not None:
        order = [amount_index + 1, amount_index - 1] + order
    for i in order:
        if 0 <= i < len(words) and detect_currency(words[i]):
            return i
    return None


def classify_transaction(words: list[str], sign: str | None) -> str:
    """Определяет тип: INCOME, EXPENSE или UNKNOWN."""
    if sign == "+":
        return "INCOME"
    if sign == "-":
        return "EXPENSE"

    clean_words = {word.strip(PUNCTUATION).lower() for word in words}
    if clean_words & INCOME_ACTIONS:
        return "INCOME"
    if clean_words & EXPENSE_ACTIONS:
        return "EXPENSE"
    if clean_words & INCOME_KEYWORDS:
        return "INCOME"
    if clean_words & EXPENSE_KEYWORDS:
        return "EXPENSE"

    # Последняя подсказка: знак, который стоит отдельно в начале строки
    if words and words[0] == "+":
        return "INCOME"
    if words and words[0] == "-":
        return "EXPENSE"
    return "UNKNOWN"


def extract_note(words: list[str]) -> str:
    """Собирает описание из слов, которые остались после суммы и валюты."""
    note_words = []
    for word in words:
        clean = word.strip(PUNCTUATION).lower()
        if clean and clean not in INCOME_ACTIONS | EXPENSE_ACTIONS:
            note_words.append(word.strip(".,;"))

    while note_words and note_words[0].lower() in FILLER_WORDS:
        note_words.pop(0)
    return " ".join(note_words) or "Uncategorized"


def build_warning(tx_type: str, amount: float | None, currency: str | None) -> str:
    """Перечисляет, чего не хватает: 'Missing currency & type'."""
    missing = []
    if amount is None:
        missing.append("amount")
    if currency is None:
        missing.append("currency")
    if tx_type == "UNKNOWN":
        missing.append("type")
    return "Missing " + " & ".join(missing) if missing else ""


def make_record(tx_type: str, amount: float | None, currency: str | None, note: str) -> dict:
    """Собирает данные одной операции в словарь."""
    return {
        "type": tx_type,
        "amount": amount,
        "currency": currency,
        "note": note,
        "warning": build_warning(tx_type, amount, currency),
    }


def match_template(line: str, template: str) -> dict | None:
    """
    Раскладывает строку по полям шаблона, например [TYPE] [AMOUNT] - [NOTE].
    Возвращает {'TYPE': ..., 'AMOUNT': ...} или None, если строка не подошла.
    """
    fields = {}
    rest = line
    for part in template.split("[")[1:]:
        name, _, separator = part.partition("]")
        if separator:
            value, found, rest = rest.partition(separator)
            if not found:
                return None
        else:
            value, rest = rest, ""
        fields[name.strip().upper()] = value.strip()
    return fields


def parse_with_template(line: str, template: str) -> dict | None:
    """Разбирает строку по шаблону. None означает, что шаблон не подошёл."""
    fields = match_template(line, template)
    if fields is None:
        return None

    sign, amount, currency = split_money_token(fields.get("AMOUNT", ""))
    currency = currency or detect_currency(fields.get("CURRENCY", ""))
    if amount is None or currency is None:
        return None

    tx_type = classify_transaction(fields.get("TYPE", "").split(), sign)
    return make_record(tx_type, amount, currency, fields.get("NOTE") or "Uncategorized")


def parse_line(line: str, template: str | None = None) -> dict:
    """Разбирает одну строку: сначала по шаблону, иначе в свободной форме."""
    if template:
        record = parse_with_template(line, template)
        if record:
            return record

    words = line.split()
    sign = amount = currency = None
    used = set()  # номера слов, которые не должны попасть в описание

    amount_index = find_amount_index(words)
    if amount_index is not None:
        sign, amount, currency = split_money_token(words[amount_index])
        used.add(amount_index)

    if currency is None:
        currency_index = find_currency_index(words, amount_index)
        if currency_index is not None:
            currency = detect_currency(words[currency_index])
            used.add(currency_index)

    tx_type = classify_transaction(words, sign)
    note = extract_note([word for i, word in enumerate(words) if i not in used])
    return make_record(tx_type, amount, currency, note)


def parse_lines(lines: list[str]) -> list[dict]:
    """Разбирает все строки. Строка '# TEMPLATE:' включает шаблон для следующих."""
    template = None
    records = []
    for line in lines:
        if line.upper().startswith(TEMPLATE_HEADER):
            template = line[len(TEMPLATE_HEADER):].strip()
        else:
            records.append(parse_line(line, template))
    return records


def convert_to_base(amount: float, currency: str) -> float:
    """Переводит сумму в базовую валюту (KGS)."""
    return amount * EXCHANGE_RATES[currency]


def calculate_totals(records: list[dict]) -> dict:
    """Считает доходы, расходы и число помеченных записей."""
    totals = {"income": 0.0, "outcome": 0.0, "flagged": 0}
    for record in records:
        if record["warning"]:
            totals["flagged"] += 1
            continue
        converted = convert_to_base(record["amount"], record["currency"])
        if record["type"] == "INCOME":
            totals["income"] += converted
        else:
            totals["outcome"] += converted
    return totals


def format_record(number: int, record: dict) -> str:
    """Делает из одной операции строку отчёта."""
    amount, currency = record["amount"], record["currency"]
    tag = f"[{record['type']}]"
    amount_text = "???" if amount is None else f"{amount:.2f}"

    if amount is None or currency is None:
        converted_text = "    INVALID  "
    else:
        converted_text = f"{convert_to_base(amount, currency):10,.2f} {BASE_CURRENCY}"

    line = (
        f"{number}. {tag:<9} | Amount: {amount_text:>7} {currency or '???'} "
        f"({converted_text}) | Note: {record['note']}"
    )
    if record["warning"]:
        line += f" [Warning: {record['warning']}]"
    return line


def build_report(records: list[dict]) -> str:
    """Собирает полный текст отчёта: список операций и итоги."""
    totals = calculate_totals(records)
    income = f"{totals['income']:,.2f}"
    outcome = f"{totals['outcome']:,.2f}"
    balance = f"{totals['income'] - totals['outcome']:+,.2f}"

    lines = ["=== PARSED TRANSACTIONS ==="]
    lines += [format_record(i, record) for i, record in enumerate(records, start=1)]
    lines += [
        "",
        f"=== FINANCIAL SUMMARY (Base: {BASE_CURRENCY}) ===",
        f"{'Total Income:':<15}{income:>11} {BASE_CURRENCY}",
        f"{'Total Outcome:':<15}{outcome:>11} {BASE_CURRENCY}",
        f"{'Net Balance:':<15}{balance:>11} {BASE_CURRENCY}",
        f"Skipped/Flagged Entries: {totals['flagged']}",
    ]
    return "\n".join(lines) + "\n"


def generate_report(input_path: str, output_path: str) -> str:
    """Полный путь: прочитать файл, разобрать строки, записать отчёт."""
    records = parse_lines(read_lines(input_path))
    report = build_report(records)
    Path(output_path).write_text(report, encoding="utf-8")
    return report


def main() -> None:
    """Запуск: python parser.py [входной файл] [выходной файл]"""
    sys.stdout.reconfigure(encoding="utf-8")
    input_path = sys.argv[1] if len(sys.argv) > 1 else "input.txt"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "output_1.txt"
    try:
        print(generate_report(input_path, output_path))
    except FileNotFoundError as error:
        print(f"File not found: {error.filename}")


if __name__ == "__main__":
    main()
