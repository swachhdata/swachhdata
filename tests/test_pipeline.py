import pandas as pd
import pytest

import swachhdata.text as sdt
from swachhdata.text import Pipeline


def names(pipeline):
    return [step._name for step in pipeline.chain]


class TestComposition:
    def test_recast_plus_recast(self):
        assert names(sdt.CaseRecast() + sdt.PunctuationsRecast()) == ['CaseRecast', 'PunctuationsRecast']

    def test_pipeline_plus_recast(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        assert names(pipe + sdt.HashtagsRecast()) == ['CaseRecast', 'PunctuationsRecast', 'HashtagsRecast']

    def test_recast_plus_pipeline_keeps_order(self):
        # Regression: this used to put the recast at the end.
        pipe = sdt.PunctuationsRecast() + sdt.HashtagsRecast()
        assert names(sdt.CaseRecast() + pipe) == ['CaseRecast', 'PunctuationsRecast', 'HashtagsRecast']

    def test_pipeline_plus_pipeline(self):
        first = sdt.CaseRecast() + sdt.PunctuationsRecast()
        second = sdt.HashtagsRecast() + sdt.MentionsRecast()
        assert names(first + second) == ['CaseRecast', 'PunctuationsRecast', 'HashtagsRecast', 'MentionsRecast']

    def test_adding_does_not_mutate_operands(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        _ = pipe + sdt.HashtagsRecast()
        assert len(pipe.chain) == 2

    def test_adding_non_recast_raises(self):
        with pytest.raises(TypeError):
            sdt.CaseRecast() + 'text'

    def test_subtract(self):
        case, punct = sdt.CaseRecast(), sdt.PunctuationsRecast()
        pipe = case + punct
        smaller = pipe - case
        assert names(smaller) == ['PunctuationsRecast']
        # The original pipeline is left alone.
        assert names(pipe) == ['CaseRecast', 'PunctuationsRecast']

    def test_subtract_missing_step(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        with pytest.raises(ValueError, match='not found'):
            pipe - sdt.HashtagsRecast()

    def test_subtract_from_recast(self):
        with pytest.raises(TypeError):
            sdt.CaseRecast() - sdt.CaseRecast()

    def test_default_chain_is_not_shared(self):
        a, b = Pipeline(), Pipeline()
        a.chain.append(sdt.CaseRecast())
        assert b.chain == []


class TestRunning:
    def test_steps_run_in_order(self):
        pipe = sdt.CaseRecast(process='upper') + sdt.ShortWordsRecast(min_length=2)
        assert pipe.setup_recast('a bb ccc') == ['CCC']

    def test_setup_then_recast(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        pipe.setup('Hi, There!')
        assert pipe.recast() == ['hi there']

    def test_empty_pipeline_returns_input(self):
        assert Pipeline().setup_recast('x') == ['x']

    def test_extract_steps_pass_text_on_and_keep_extractions(self):
        # Regression: extract steps returned tuples that broke the next step.
        hashtags = sdt.HashtagsRecast(process='extract_remove')
        mentions = sdt.MentionsRecast(process='extract')
        pipe = hashtags + mentions + sdt.CaseRecast()
        assert pipe.setup_recast('#Hello @Jon World') == ['@jon world']
        assert hashtags.hashtags == [['#Hello']]
        assert mentions.mentions == [['@Jon']]

    def test_numbers_extract_remove_in_pipeline(self):
        numbers = sdt.NumbersRecast(process='extract_remove')
        pipe = numbers + sdt.PunctuationsRecast()
        assert pipe.setup_recast('I have 3 cats') == ['I have cats']
        assert numbers.numbers == [['3']]

    def test_tokeniser_as_last_step(self, nltk_punkt):
        pipe = sdt.CaseRecast() + sdt.TokenisationRecast()
        assert pipe.setup_recast('Hi There') == [['hi', 'there']]

    def test_tokeniser_not_last_raises(self):
        pipe = sdt.TokenisationRecast() + sdt.CaseRecast()
        with pytest.raises(ValueError, match='last step'):
            pipe.setup_recast('Hi')

    def test_step_verbose_is_restored(self):
        step = sdt.CaseRecast(verbose=1)
        (step + sdt.PunctuationsRecast()).setup_recast('x')
        assert step._verbose_level == 1 and step._verbose is False

    @pytest.mark.parametrize('verbose', [0, 1, -1])
    def test_pipeline_verbose_levels(self, verbose):
        pipe = Pipeline([sdt.CaseRecast()], verbose=verbose)
        assert pipe.setup_recast('A') == ['a']

    def test_dataframe_input(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        assert pipe.setup_recast(pd.DataFrame({'t': ['A!', None]})) == ['a', '']

    def test_pipeline_is_reusable(self):
        pipe = sdt.CaseRecast() + sdt.PunctuationsRecast()
        assert pipe.setup_recast('A!') == ['a']
        assert pipe.setup_recast('B?') == ['b']


def test_readme_pipeline(nltk_stopwords, nltk_wordnet):
    pipeline = sdt.htmlRecast() + \
        sdt.EscapeSequencesRecast() + \
        sdt.MentionsRecast(process='remove') + \
        sdt.ContractionsRecast() + \
        sdt.CaseRecast(process='lower') + \
        sdt.EmojiRecast(process='replace', space_out=True) + \
        sdt.HashtagsRecast(process='remove') + \
        sdt.ShortWordsRecast(min_length=3) + \
        sdt.StopWordsRecast(package='nltk') + \
        sdt.NumbersRecast(process='replace', seperator=',') + \
        sdt.AlphabetRecast(process='all') + \
        sdt.PunctuationsRecast() + \
        sdt.LemmatizationRecast()

    text = pd.Series([
        '<p>Hey @jon, we\'re visiting 1,000 cafés 😊 #travel</p>\nThey\'re amazing!',
        None,
    ])
    result = pipeline.setup_recast(text)
    assert len(result) == 2
    assert result[1] == ''
    words = result[0].split()
    assert '@jon' not in result[0] and '#travel' not in result[0]
    assert 'thousand' in words
    assert 'cafe' in words
    assert 'smile' in result[0] or 'smiling' in result[0]
    assert all(word.isalpha() for word in words)
