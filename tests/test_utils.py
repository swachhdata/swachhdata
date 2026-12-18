import numpy as np
import pandas as pd
import pytest

from swachhdata.utils import (
    fetch_array_dim,
    fetch_num_columns,
    fetch_num_rows,
    probe_string_data,
    recast_to_list,
    verify_array,
    verify_dataframe,
    verify_list,
    verify_series,
    verify_str,
    verify_valid_dtype_text,
    verify_valid_ndim_text,
)


class TestVerify:
    def test_type_checks(self):
        assert verify_array(np.array(['a']))
        assert verify_dataframe(pd.DataFrame({'a': ['x']}))
        assert verify_series(pd.Series(['x']))
        assert verify_list(['x'])
        assert verify_str('x')
        assert not verify_str(['x'])
        assert not verify_list('x')

    @pytest.mark.parametrize('data', ['x', ['x'], np.array(['x']), pd.Series(['x']), pd.DataFrame({'a': ['x']})])
    def test_valid_dtype(self, data):
        assert verify_valid_dtype_text(data) is True

    @pytest.mark.parametrize('data', [1, 1.5, None, {'a': 1}, ('x',)])
    def test_invalid_dtype(self, data):
        with pytest.raises(ValueError):
            verify_valid_dtype_text(data)

    def test_ndim_accepts_single_column_dataframe(self):
        # Regression: every DataFrame used to be rejected.
        verify_valid_ndim_text(pd.DataFrame({'a': ['x', 'y']}))

    def test_ndim_rejects_multi_column_dataframe(self):
        with pytest.raises(ValueError, match='got 2'):
            verify_valid_ndim_text(pd.DataFrame({'a': ['x'], 'b': ['y']}))

    def test_ndim_array(self):
        verify_valid_ndim_text(np.array(['x', 'y']))
        with pytest.raises(ValueError, match='dimension'):
            verify_valid_ndim_text(np.array([['x', 'y']]))


class TestTools:
    def test_fetch_num_rows(self):
        assert fetch_num_rows(['a', 'b']) == 2
        assert fetch_num_rows(np.array(['a', 'b', 'c'])) == 3
        assert fetch_num_rows(pd.Series(['a'])) == 1
        assert fetch_num_rows(pd.DataFrame({'a': ['x', 'y']})) == 2

    def test_fetch_num_columns_and_dim(self):
        assert fetch_num_columns(pd.DataFrame({'a': [1], 'b': [2]})) == 2
        assert fetch_array_dim(np.zeros((2, 3))) == 2


class TestRecastToList:
    def test_conversions(self):
        assert recast_to_list('x') == ['x']
        assert recast_to_list(['x', 'y']) == ['x', 'y']
        assert recast_to_list(np.array(['x', 'y'])) == ['x', 'y']
        assert recast_to_list(pd.Series(['x', 'y'])) == ['x', 'y']
        assert recast_to_list(pd.DataFrame({'a': ['x', 'y']})) == ['x', 'y']

    def test_errors(self):
        with pytest.raises(ValueError):
            recast_to_list(np.array([['x'], ['y']]))
        with pytest.raises(ValueError):
            recast_to_list(pd.DataFrame({'a': ['x'], 'b': ['y']}))
        with pytest.raises(ValueError):
            recast_to_list(42)


class TestProbeStringData:
    def test_strings_pass_through(self):
        assert probe_string_data(['a', 'b']) == ['a', 'b']

    def test_returns_a_copy(self):
        data = ['a']
        assert probe_string_data(data) is not data

    def test_missing_values_become_empty_strings(self):
        series = pd.Series(['a', None, np.nan, pd.NA], dtype=object)
        assert probe_string_data(series) == ['a', '', '', '']

    def test_dataframe_with_nan(self):
        assert probe_string_data(pd.DataFrame({'a': ['x', np.nan]})) == ['x', '']

    @pytest.mark.parametrize('bad', [1, 2.5, ['nested'], b'bytes'])
    def test_other_types_raise(self, bad):
        with pytest.raises(ValueError, match='should be of type str'):
            probe_string_data(['ok', bad])


class TestModernStringTypes:
    """String containers introduced by newer pandas / numpy releases."""

    def test_pandas_string_dtype_with_na(self):
        series = pd.Series(['a', None], dtype='string')
        assert probe_string_data(series) == ['a', '']

    def test_pandas_default_inferred_strings(self):
        # pandas 3 infers its own "str" dtype for text by default.
        series = pd.Series(['a', None, 'c'])
        assert probe_string_data(series) == ['a', '', 'c']

    def test_pandas_categorical_strings(self):
        series = pd.Series(['a', 'b', 'a'], dtype='category')
        assert probe_string_data(series) == ['a', 'b', 'a']

    def test_pyarrow_backed_strings(self):
        pytest.importorskip('pyarrow')
        series = pd.Series(['a', None], dtype='string[pyarrow]')
        assert probe_string_data(series) == ['a', '']

    def test_numpy_unicode_array(self):
        assert probe_string_data(np.array(['a', 'b'], dtype='U1')) == ['a', 'b']

    def test_numpy_object_array_with_nan(self):
        assert probe_string_data(np.array(['a', np.nan], dtype=object)) == ['a', '']

    def test_numpy_string_dtype(self):
        dtypes = getattr(np, 'dtypes', None)
        if dtypes is None or not hasattr(dtypes, 'StringDType'):
            pytest.skip('numpy.dtypes.StringDType needs numpy >= 2.0')
        arr = np.array(['a', 'bb'], dtype=dtypes.StringDType())
        assert probe_string_data(arr) == ['a', 'bb']
