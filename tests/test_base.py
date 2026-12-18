import pandas as pd
import pytest

import swachhdata.text as sdt
from swachhdata.compose import TextDatum
from swachhdata.utils.exceptions import (
    IncorrectProcessDataType,
    IncorrectVerboseDataType,
    SetupNotImplementedError,
)

RECASTS_WITH_PROCESS = [
    sdt.urlRecast,
    sdt.MentionsRecast,
    sdt.HashtagsRecast,
    sdt.CaseRecast,
    sdt.EmojiRecast,
    sdt.NumbersRecast,
]

ALL_RECAST_FACTORIES = [
    sdt.urlRecast,
    sdt.htmlRecast,
    sdt.EscapeSequencesRecast,
    sdt.MentionsRecast,
    sdt.ContractionsRecast,
    sdt.CaseRecast,
    sdt.EmojiRecast,
    sdt.HashtagsRecast,
    sdt.ShortWordsRecast,
    sdt.NumbersRecast,
    sdt.AlphabetRecast,
    sdt.PunctuationsRecast,
]


@pytest.mark.parametrize('cls', RECASTS_WITH_PROCESS)
def test_unknown_process_raises_at_construction(cls):
    # Regression: a typo used to return None and fail later with a confusing error.
    with pytest.raises(ValueError, match='unsupported process'):
        cls(process='not-a-process')


@pytest.mark.parametrize('cls', RECASTS_WITH_PROCESS)
def test_non_string_process_raises(cls):
    with pytest.raises(IncorrectProcessDataType):
        cls(process=1)


@pytest.mark.parametrize('cls', ALL_RECAST_FACTORIES)
@pytest.mark.parametrize('verbose', ['1', 1.0, None, True])
def test_bad_verbose_raises(cls, verbose):
    with pytest.raises(IncorrectVerboseDataType):
        cls(verbose=verbose)


@pytest.mark.parametrize('cls', ALL_RECAST_FACTORIES)
def test_recast_before_setup_raises(cls):
    with pytest.raises(SetupNotImplementedError):
        cls().recast()


@pytest.mark.parametrize('cls', ALL_RECAST_FACTORIES)
@pytest.mark.parametrize('verbose', [0, 1, -1])
def test_every_recast_runs_with_every_verbose_level(cls, verbose):
    result = cls(verbose=verbose).setup_recast(['Some text 123', ''])
    assert len(result) == 2


@pytest.mark.parametrize('cls', ALL_RECAST_FACTORIES)
def test_every_recast_handles_missing_values(cls):
    result = cls().setup_recast(pd.Series(['Hello', None]))
    assert len(result) == 2


def test_verbose_levels_map_to_tqdm_flags():
    quiet, shown, transient = (sdt.CaseRecast(verbose=v) for v in (0, 1, -1))
    assert quiet._verbose is True  # disabled
    assert shown._verbose is False and shown._verbose_status is True
    assert transient._verbose is False and transient._verbose_status is False


def test_process_aliases():
    assert sdt.HashtagsRecast(process='remove_extract')._process == 'extract_remove'
    assert sdt.NumbersRecast(process='replace_extract')._process == 'extract_replace'
    assert sdt.CaseRecast(process='title')._process == 'fupper'
    assert sdt.CaseRecast(process='proper')._process == 'fupper'


def test_setup_with_textdatum_only_takes_its_data():
    rec = sdt.CaseRecast(process='upper')
    rec.setup(TextDatum(['abc']))
    assert rec.recast() == ['ABC']
    # The recast's own configuration must survive (it used to be overwritten).
    assert rec._process == 'upper'
    assert rec._name == 'CaseRecast'


def test_setup_with_another_recast_does_not_copy_its_settings():
    source = sdt.CaseRecast(process='upper')
    source.setup_recast(['abc'])
    target = sdt.CaseRecast(process='lower')
    assert target.setup_recast(source) == ['abc']
    assert target._process == 'lower'


@pytest.mark.parametrize('data', [
    'Hello', ['Hello'], pd.Series(['Hello']), pd.DataFrame({'a': ['Hello']}),
])
def test_input_types(data):
    assert sdt.CaseRecast().setup_recast(data) == ['hello']


def test_setup_and_recast_separately_match_setup_recast():
    rec = sdt.CaseRecast()
    rec.setup('ABC')
    assert rec.recast() == sdt.CaseRecast().setup_recast('ABC')
