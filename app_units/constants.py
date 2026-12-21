from datetime import date

# «Заглушка» для неизвестных дат. По ней можно искать объекты
# с неуточнёнными датами и позже вносить корректные значения.
UNKNOWN_DATE = date(1900, 1, 1)


def is_unknown_date(value) -> bool:
    return value == UNKNOWN_DATE
