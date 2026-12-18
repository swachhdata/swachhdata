import numpy as np
import pandas as pd
import pytest

from swachhdata.compose import BaseTextDatum, TextDatum


@pytest.mark.parametrize('data, expected', [
    ('hello', ['hello']),
    (['a', 'b'], ['a', 'b']),
    (np.array(['a', 'b']), ['a', 'b']),
    (pd.Series(['a', 'b']), ['a', 'b']),
    (pd.DataFrame({'col': ['a', 'b']}), ['a', 'b']),
])
def test_textdatum_accepts_all_input_types(data, expected):
    datum = TextDatum(data)
    assert datum.data == expected
    assert len(datum) == len(expected)
    assert datum.ntext == len(expected)


def test_textdatum_rejects_multi_column_dataframe():
    with pytest.raises(ValueError):
        TextDatum(pd.DataFrame({'a': ['x'], 'b': ['y']}))


def test_textdatum_rejects_bad_type():
    with pytest.raises(ValueError):
        TextDatum(123)


def test_textdatum_add_and_str():
    combined = TextDatum(['a']) + TextDatum(['b', 'c'])
    assert combined.data == ['a', 'b', 'c']
    assert str(combined) == "['a', 'b', 'c']"


def test_textdatum_recast_keeps_data():
    datum = TextDatum(['a'])
    datum.recast()
    assert datum.data == ['a']


def test_base_text_datum_empty():
    datum = BaseTextDatum()
    assert datum.data is None
    datum.data = 'x'
    assert datum.data == ['x']
