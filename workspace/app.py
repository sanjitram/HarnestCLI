"""Small demonstration application for the coding harness."""


def add_numbers(left: int, right: int) -> int:
    return left + right


def normalize_name(name: str) -> str:
    return " ".join(name.strip().split()).title()


def paginate(items: list, page: int, page_size: int) -> list:
    """Return one page of items."""
    if page < 1 or page_size < 1:
        return []
    start = (page - 1) * page_size
    end = start + page_size
    return items[start:end]
