from typing import Sequence, TypeVar

T = TypeVar("T")


def get_page(records: Sequence[T], page: int, page_size: int) -> list[T]:
    """Return a single page of records using 1-based pagination.

    Args:
        records: The full sequence of records to paginate.
        page: The 1-based page number to retrieve (must be >= 1).
        page_size: The maximum number of records per page (must be >= 1).

    Returns:
        A list containing the records for the requested page, or an empty
        list if the page is beyond the available records.

    Raises:
        ValueError: If `page` or `page_size` is less than 1.
    """
    if page < 1:
        raise ValueError("page must be >= 1")
    if page_size < 1:
        raise ValueError("page_size must be >= 1")

    start = (page - 1) * page_size
    end = start + page_size
    return list(records[start:end])
