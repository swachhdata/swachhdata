import pytest

import swachhdata.text as sdt
from swachhdata.text import recast as recast_module

TEXT = 'You can have a look at our catalogue in the services tab'


# ---------------------------------------------------------------------- #
# StopWordsRecast
# ---------------------------------------------------------------------- #
class TestStopWordsRecast:
    def test_nltk_docstring_example(self, nltk_stopwords):
        assert sdt.StopWordsRecast(package='nltk').setup_recast(TEXT) == ['You look catalogue services tab']

    def test_nltk_ignore_case(self, nltk_stopwords):
        assert sdt.StopWordsRecast(ignore_case=True).setup_recast(TEXT) == ['look catalogue services tab']

    def test_spacy_needs_no_model(self):
        result = sdt.StopWordsRecast(package='spacy').setup_recast('this is a catalogue')
        assert result == ['catalogue']

    def test_custom(self):
        rec = sdt.StopWordsRecast(package='custom', stopwords=['look', 'tab'])
        assert rec.setup_recast(TEXT) == ['You can have a at our catalogue in the services']

    def test_custom_ignore_case(self):
        rec = sdt.StopWordsRecast(package='custom', stopwords=['YOU'], ignore_case=True)
        assert rec.setup_recast('you and You') == ['and']

    def test_custom_requires_list(self):
        with pytest.raises(ValueError):
            sdt.StopWordsRecast(package='custom')

    def test_custom_list_must_be_strings(self):
        with pytest.raises(ValueError):
            sdt.StopWordsRecast(package='custom', stopwords=['a', 1])

    @pytest.mark.parametrize('package', ['gensim', 'NLTK', None])
    def test_unknown_package(self, package):
        with pytest.raises(ValueError, match='package'):
            sdt.StopWordsRecast(package=package)

    def test_stop_word_set_is_built_once(self):
        rec = sdt.StopWordsRecast(package='custom', stopwords=['a'])
        rec.setup_recast('a b')
        words = rec._stopWords
        rec.setup_recast('a c')
        assert rec._stopWords is words
        assert isinstance(words, frozenset)


# ---------------------------------------------------------------------- #
# StemmingRecast
# ---------------------------------------------------------------------- #
class TestStemmingRecast:
    @pytest.mark.parametrize('method', ['porter', 'snowball'])
    def test_docstring_examples(self, method):
        text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
        assert sdt.StemmingRecast(method=method).setup_recast(text) == [
            'you can have a look at our catalogu at www.samplewebsite.com in the servic tab']

    def test_lancaster(self):
        assert sdt.StemmingRecast(method='lancaster').setup_recast('running') == ['run']

    def test_unknown_method(self):
        # Regression: used to fail with UnboundLocalError during recast.
        with pytest.raises(ValueError, match='method'):
            sdt.StemmingRecast(method='nope')

    def test_spacy_is_rejected_instead_of_ignored(self):
        with pytest.raises(ValueError, match='package'):
            sdt.StemmingRecast(package='spacy')

    def test_stemmer_is_built_once(self):
        rec = sdt.StemmingRecast()
        rec.setup_recast('cats')
        stemmer = rec._stemmer
        rec.setup_recast('dogs')
        assert rec._stemmer is stemmer


# ---------------------------------------------------------------------- #
# LemmatizationRecast
# ---------------------------------------------------------------------- #
class TestLemmatizationRecast:
    def test_nltk_docstring_example(self, nltk_wordnet):
        text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
        assert sdt.LemmatizationRecast().setup_recast(text) == [
            'You can have a look at our catalogue at www.samplewebsite.com in the service tab']

    def test_nltk_uses_part_of_speech(self, nltk_wordnet):
        assert sdt.LemmatizationRecast().setup_recast('the cats were running') == ['the cat be run']

    def test_nltk_empty_text(self, nltk_wordnet):
        assert sdt.LemmatizationRecast().setup_recast(['', '   ']) == ['', '']

    def test_spacy(self, spacy_model):
        # Regression: package='spacy' always crashed (wrong attribute, removed model name).
        assert sdt.LemmatizationRecast(package='spacy').setup_recast('the cats were running') == [
            'the cat be run']

    def test_unknown_package(self):
        with pytest.raises(ValueError, match='package'):
            sdt.LemmatizationRecast(package='gensim')


# ---------------------------------------------------------------------- #
# TokenisationRecast
# ---------------------------------------------------------------------- #
SENTENCES = ('Grabbing her umbrella, Kate raced out of the house. '
             'Confused by her sister’s sudden change in mood, Jill stayed quiet.')


class TestTokenisationRecast:
    def test_default_method_is_word(self, nltk_punkt):
        # Regression: the default (method=None) returned None.
        assert sdt.TokenisationRecast().setup_recast('hi there') == [['hi', 'there']]

    def test_nltk_word(self, nltk_punkt):
        rec = sdt.TokenisationRecast(package='nltk', method='word')
        tokens = rec.setup_recast(SENTENCES)
        assert tokens[0][:4] == ['Grabbing', 'her', 'umbrella', ',']
        assert rec.tokens == tokens
        assert rec.data == [SENTENCES]  # input text is not overwritten

    def test_nltk_sentence(self, nltk_punkt):
        assert sdt.TokenisationRecast(method='sentence').setup_recast(SENTENCES) == [[
            'Grabbing her umbrella, Kate raced out of the house.',
            'Confused by her sister’s sudden change in mood, Jill stayed quiet.']]

    def test_spacy_word(self, spacy_model):
        assert sdt.TokenisationRecast(package='spacy').setup_recast('hi there!') == [['hi', 'there', '!']]

    def test_spacy_sentence_returns_strings(self, spacy_model):
        result = sdt.TokenisationRecast(package='spacy', method='sentence').setup_recast(SENTENCES)
        assert all(isinstance(s, str) for s in result[0])
        assert len(result[0]) == 2

    def test_invalid_method(self):
        with pytest.raises(ValueError, match='method'):
            sdt.TokenisationRecast(method=None)

    def test_invalid_package(self):
        with pytest.raises(ValueError, match='package'):
            sdt.TokenisationRecast(package='gensim')


# ---------------------------------------------------------------------- #
# Resource loading helpers
# ---------------------------------------------------------------------- #
def test_ensure_nltk_reports_missing_resource(monkeypatch):
    import nltk

    def missing(path):
        raise LookupError(path)

    monkeypatch.setattr(nltk.data, 'find', missing)
    monkeypatch.setattr(nltk, 'download', lambda *a, **k: False)
    with pytest.raises(LookupError, match='python -m nltk.downloader stopwords'):
        recast_module._ensure_nltk(('corpora/stopwords', 'stopwords'))


def test_ensure_nltk_downloads_on_first_use(monkeypatch):
    import nltk
    state = {'downloaded': False}

    def find(path):
        if not state['downloaded']:
            raise LookupError(path)

    def download(package, quiet=True):
        state['downloaded'] = True
        return True

    monkeypatch.setattr(nltk.data, 'find', find)
    monkeypatch.setattr(nltk, 'download', download)
    recast_module._ensure_nltk(('corpora/stopwords', 'stopwords'))
    assert state['downloaded']


def test_ensure_nltk_accepts_alternative_names(monkeypatch):
    import nltk

    def find(path):
        if path != 'tokenizers/punkt':
            raise LookupError(path)

    monkeypatch.setattr(nltk.data, 'find', find)
    monkeypatch.setattr(nltk, 'download', lambda *a, **k: pytest.fail('should not download'))
    recast_module._ensure_nltk(('tokenizers/punkt_tab', 'punkt_tab'), ('tokenizers/punkt', 'punkt'))


def test_missing_spacy_model_gives_install_hint():
    pytest.importorskip('spacy')
    with pytest.raises(OSError, match='python -m spacy download'):
        recast_module._load_spacy('no_such_model_xyz')
