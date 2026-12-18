from .verify import (
    verify_list,
    verify_str
)

from .recast import (
    recast_to_list
)


def _is_missing(item):
    """True for None, float NaN, pandas.NA and pandas.NaT."""
    if item is None:
        return True
    try:
        return bool(item != item)  # NaN, NaT and NA are not equal to themselves
    except (TypeError, ValueError):
        # pandas.NA raises "boolean value of NA is ambiguous"
        return type(item).__name__ == 'NAType'


def probe_string_data(data):
    """Return ``data`` as a list of strings.

    Missing values (None, NaN, pandas.NA) become empty strings so that one
    empty cell in a DataFrame does not stop the whole recast. Any other
    non-string value raises ``ValueError``.
    """
    if not verify_list(data):
        data = recast_to_list(data)

    cleaned = []
    for item in data:
        if verify_str(item):
            cleaned.append(item)
        elif _is_missing(item):
            cleaned.append('')
        else:
            raise ValueError(
                f'All items in list should be of type str, got {type(item).__name__}: {item!r}'
            )

    return cleaned
