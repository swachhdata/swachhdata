import pytest


def _nltk_has(*paths):
    try:
        import nltk
    except ImportError:
        return False
    for path in paths:
        try:
            nltk.data.find(path)
            return True
        except (LookupError, OSError):
            continue
    return False


def _require_nltk(*paths):
    if not _nltk_has(*paths):
        pytest.skip(f'NLTK data {paths} not installed')


@pytest.fixture
def nltk_stopwords():
    _require_nltk('corpora/stopwords')


@pytest.fixture
def nltk_punkt():
    _require_nltk('tokenizers/punkt_tab', 'tokenizers/punkt')


@pytest.fixture
def nltk_wordnet():
    _require_nltk('corpora/wordnet')
    _require_nltk('taggers/averaged_perceptron_tagger_eng', 'taggers/averaged_perceptron_tagger')


@pytest.fixture
def spacy_model():
    spacy = pytest.importorskip('spacy')
    try:
        spacy.load('en_core_web_sm')
    except OSError:
        pytest.skip('spaCy model en_core_web_sm not installed')
