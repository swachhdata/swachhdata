import re
import string
import unicodedata
import warnings
from functools import lru_cache
from html import unescape

import contractions
import emoji
import num2words
from bs4 import BeautifulSoup

from .base import BaseTextRecast
from ..utils import probe_string_data

__all__ = [
    'urlRecast',
    'htmlRecast',
    'EscapeSequencesRecast',
    'MentionsRecast',
    'ContractionsRecast',
    'CaseRecast',
    'EmojiRecast',
    'HashtagsRecast',
    'ShortWordsRecast',
    'StopWordsRecast',
    'NumbersRecast',
    'AlphabetRecast',
    'PunctuationsRecast',
    'TokenisationRecast',
    'StemmingRecast',
    'LemmatizationRecast',
]


# ---------------------------------------------------------------------- #
# Lazy loading of NLP resources
# ---------------------------------------------------------------------- #
def _ensure_nltk(*resources):
    """Make sure one of the given NLTK resources is available.

    ``resources`` are ``(path, package)`` pairs, e.g.
    ``('corpora/stopwords', 'stopwords')``. Alternatives are tried in order,
    so a resource renamed between NLTK versions can be listed twice. Missing
    data is downloaded on first use (not at import time).
    """
    import nltk

    for path, _ in resources:
        try:
            nltk.data.find(path)
            return
        except (LookupError, OSError):  # NLTK < 3.8 can raise OSError here
            pass

    for path, package in resources:
        try:
            if nltk.download(package, quiet=True):
                nltk.data.find(path)
                return
        except Exception:
            continue

    packages = ', '.join(repr(package) for _, package in resources)
    raise LookupError(
        f'NLTK data {packages} is not installed and could not be downloaded. '
        f'Install it with: python -m nltk.downloader {resources[0][1]}'
    )


@lru_cache(maxsize=None)
def _load_spacy(model='en_core_web_sm', disable=()):
    try:
        import spacy
    except ImportError as exc:  # pragma: no cover - spacy is a dependency
        raise ImportError('spaCy is required for package="spacy": pip install spacy') from exc
    try:
        return spacy.load(model, disable=list(disable))
    except OSError as exc:
        raise OSError(
            f'spaCy model {model!r} is not installed. '
            f'Install it with: python -m spacy download {model}'
        ) from exc


def _squash_spaces(text):
    return ' '.join(text.split())


def _check_package(name, package, supported):
    if package not in supported:
        raise ValueError(
            f'{name}: expected package to be one of {list(supported)}, got {package!r}'
        )


# ---------------------------------------------------------------------- #
# Recasts
# ---------------------------------------------------------------------- #
_URL_IPV4 = r'(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)'
_URL_IPV6 = (
    r'(?:(?:[0-9a-fA-F]{1,4}:){7,7}[0-9a-fA-F]{1,4}|(?:[0-9a-fA-F]{1,4}:){1,7}:|'
    r'(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|(?:[0-9a-fA-F]{1,4}:){1,5}(?::[0-9a-fA-F]{1,4}){1,2}|'
    r'(?:[0-9a-fA-F]{1,4}:){1,4}(?::[0-9a-fA-F]{1,4}){1,3}|(?:[0-9a-fA-F]{1,4}:){1,3}(?::[0-9a-fA-F]{1,4}){1,4}|'
    r'(?:[0-9a-fA-F]{1,4}:){1,2}(?::[0-9a-fA-F]{1,4}){1,5}|[0-9a-fA-F]{1,4}:(?:(?::[0-9a-fA-F]{1,4}){1,6})|'
    r':(?:(?::[0-9a-fA-F]{1,4}){1,7}|:)|fe80:(?::[0-9a-fA-F]{0,4}){0,4}%[0-9a-zA-Z]{1,}|'
    r'::(?:ffff(?::0{1,4}){0,1}:){0,1}' + _URL_IPV4 + r'|'
    r'(?:[0-9a-fA-F]{1,4}:){1,4}:' + _URL_IPV4 + r')'
)
# Hosts written with a scheme or "www." may use any letter case ...
_URL_PREFIXED_HOST = r'(?i:(?:https?://(?:www\.)?|www\.)(?:[\da-z-]+\.)+[a-z]{2,63})'
# ... bare hosts must be lower case, so "end.Next sentence" is not a URL.
_URL_BARE_HOST = r'(?:[\da-z-]+\.)+[a-z]{2,6}'
_URL_IP_HOST = r'(?:(?i:https?://))?(?:' + _URL_IPV4 + r'|' + _URL_IPV6 + r')'
_URL_PORT = r'(?::[0-9]{1,5})?'
_URL_PATH = r'(?:/[\w.~%+&=?#-]*)*/?'
_URL_REGEX = (
    r'\b((?:' + _URL_PREFIXED_HOST + r'|' + _URL_IP_HOST + r'|' + _URL_BARE_HOST + r')'
    + _URL_PORT + _URL_PATH + r')\b'
)


class urlRecast(BaseTextRecast):
    """Recast text data by removing or extracting URLs.

    URLs supported:
        * HTTP address: http://www.website.com
        * HTTPS address: https://www.website.com
        * www.website.com
        * website.com
        * www.website.gov.in/website.html
        * IPv4 address: http://192.168.1.1/website.jpg
        * Address with different Port: www.website.com:8080/website.jpg
        * IPv4: 192.168.1.1/website.jpg
        * Ipv6: 2001:0db8:0000:85a3:0000:0000:ac1f:8001/website.jpg
        * Other permutations and combinations of above URLs.
    
    Parameters
    ----------
    process: string ('remove', 'extract', 'extract_remove'), default='remove'
    verbose: int (0, 1, -1), default=0

    Attributes
    ----------
    regex : string
        regex being used by recast

    urls : list of string(s)
        extracted url(s)
    

    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import urlRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> url = urlRecast(process='remove')
    >>> url.setup(text)
    >>> url.recast()
    'You can have a look at our catalogue at in the services tab'
    >>> # OR
    >>> url.setup_recast(text)
    'You can have a look at our catalogue at in the services tab'
    >>> 
    >>> # process='extract'
    >>> from swachhdata.text import urlRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> url = urlRecast(process='extract')
    >>> url.setup(text)
    >>> url.recast()
    ['www.samplewebsite.com']
    >>> # OR
    >>> url.setup_recast(text)
    ['www.samplewebsite.com']
    >>> 
    >>> # process='extract_remove'
    >>> from swachhdata.text import urlRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> url = urlRecast(process='extract_remove')
    >>> url.setup(text)
    >>> url.recast()
    'You can have a look at our catalogue at in the services tab'
    ['www.samplewebsite.com']
    >>> # OR
    >>> url.setup_recast(text)
    'You can have a look at our catalogue at in the services tab'
    ['www.samplewebsite.com']
    >>>
    """

    _name = 'urlRecast'
    _valid_processes = ('remove', 'extract', 'extract_remove')
    _extract_attr = 'urls'
    _compiled = re.compile(_URL_REGEX)

    def __init__(self, process='remove', verbose=0):
        super().__init__(process, verbose)
        self.urls = None

    @property
    def regex(self):
        return self._compiled.pattern

    def _recast_text(self, text):
        if self._process == 'extract':
            return self._compiled.findall(text)
        urls = self._compiled.findall(text)
        text = _squash_spaces(self._compiled.sub(' ', text))
        if self._process == 'remove':
            return text
        return text, urls


class htmlRecast(BaseTextRecast):
    """Recast text data by removing HTML tags.

    uses lxml from BeautifulSoup to clean up html tags
    
    Parameters
    ----------
    verbose: int (0, 1, -1), default=0
    
    
    Examples
    --------
    >>> from swachhdata.text import htmlRecast
    >>> text = '<a href="www.samplewebsite.com">Click Here</a> to have a look at the menu in the services tab'
    >>> rec = htmlRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'Click Here to have a look at the menu in the services tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'Click Here to have a look at the menu in the services tab'
    """

    _name = 'htmlRecast'

    def __init__(self, verbose=0):
        super().__init__(verbose=verbose)

    @property
    def _label(self):
        return 'remove'

    def _recast_text(self, text):
        with warnings.catch_warnings():
            # Plain text that looks like a file name or URL makes bs4 warn.
            warnings.simplefilter('ignore')
            soup = BeautifulSoup(unescape(text), 'lxml')
        # separator=' ' keeps "<p>a</p><p>b</p>" from becoming "ab"
        return _squash_spaces(soup.get_text(separator=' '))


class EscapeSequencesRecast(BaseTextRecast):
    """Recast text data by removing Escape Sequences.

    Parameters
    ----------
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> from swachhdata.text import EscapeSequencesRecast
    >>> text = 'To have a look at the menu\nClick Here'
    >>> rec = EscapeSequencesRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'To have a look at the menu Click Here'
    >>> # OR
    >>> rec.setup_recast(text)
    'To have a look at the menu Click Here'
    """

    _name = 'EscapeSequencesRecast'
    _table = str.maketrans({'\r': ' ', '\n': ' ', '\t': ' ', '\f': ' ', '\v': ' '})

    def __init__(self, verbose=0):
        super().__init__(verbose=verbose)

    @property
    def _label(self):
        return 'remove'

    def _recast_text(self, text):
        return text.translate(self._table)


class MentionsRecast(BaseTextRecast):
    """Recast text data by removing or extracting Mentions.

    Mentions supported:
        * @jon_doe
        * @123jon_doe
        * @jon_doe123
        * @jondoe
        * @jon.doe
        * @jon:doe
        * @jon-doe
    
    Parameters
    ----------
    process: string ('remove', 'extract', 'extract_remove'), default='remove'
    verbose: int (0, 1, -1), default=0

    Attributes
    ----------
    regex : string
        regex being used by recast

    mentions : list of string(s)
        extracted mention(s)
    

    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import MentionsRecast
    >>> text = 'If you like the service we offer, post a review on google and tag us @jondoe'
    >>> rec = MentionsRecast(process='remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'If you like the service we offer, post a review on google and tag us'
    >>> # OR
    >>> rec.setup_recast(text)
    'If you like the service we offer, post a review on google and tag us'
    >>> 
    >>> # process='extract'
    >>> from swachhdata.text import MentionsRecast
    >>> text = 'If you like the service we offer, post a review on google and tag us @jondoe'
    >>> rec = MentionsRecast(process='extract')
    >>> rec.setup(text)
    >>> rec.recast()
    ['@jondoe']
    >>> # OR
    >>> rec.setup_recast(text)
    ['@jondoe']
    >>> 
    >>> # process='extract_remove'
    >>> from swachhdata.text import MentionsRecast
    >>> text = 'If you like the service we offer, post a review on google and tag us @jondoe'
    >>> rec = MentionsRecast(process='extract_remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'If you like the service we offer, post a review on google and tag us'
    ['@jondoe']
    >>> # OR
    >>> rec.setup_recast(text)
    'If you like the service we offer, post a review on google and tag us'
    ['@jondoe']
    """

    _name = 'MentionsRecast'
    _valid_processes = ('remove', 'extract', 'extract_remove')
    _extract_attr = 'mentions'
    # Not preceded by a word character (so e-mail addresses are left alone),
    # and not ending in '.', ':' or '-' (so "@jondoe." gives "@jondoe").
    _compiled = re.compile(r'(?<![\w@])(@\w(?:[\w.:-]*\w)?)')

    def __init__(self, process='remove', verbose=0):
        super().__init__(process, verbose)
        self.mentions = None

    @property
    def regex(self):
        return self._compiled.pattern

    def _recast_text(self, text):
        if self._process == 'extract':
            return self._compiled.findall(text)
        mentions = self._compiled.findall(text)
        text = _squash_spaces(self._compiled.sub(' ', text))
        if self._process == 'remove':
            return text
        return text, mentions


class ContractionsRecast(BaseTextRecast):
    """Recast text data by expanding Contractions
    
    Parameters
    ----------
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import ContractionsRecast
    >>> text = 'They're going to wildlife sanctuary, I guess Jon's going to be there too.'
    >>> rec = ContractionsRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'They are going to wildlife sanctuary, I guess Jon is going to be there too.'
    >>> # OR
    >>> rec.setup_recast(text)
    'They are going to wildlife sanctuary, I guess Jon is going to be there too.'
    """

    _name = 'ContractionsRecast'

    def __init__(self, verbose=0):
        super().__init__(verbose=verbose)

    @property
    def _label(self):
        return 'expand'

    def _recast_text(self, text):
        return contractions.fix(text)


class CaseRecast(BaseTextRecast):
    """Recast text data by case formatting the text

    Case formats supported:
        * UPPER case (upper)
        * lower case (lower)
        * Title (fupper / title / proper)
    
    Parameters
    ----------
    process: str ('lower', 'upper', 'fupper'), default='lower'
    verbose: int (0, 1, -1), default=0


    Examples
    --------
    >>> # process='lower'
    >>> from swachhdata.text import CaseRecast
    >>> text = 'You can have a look at our catalogue in the services tab'
    >>> rec = CaseRecast(process='lower')
    >>> rec.setup(text)
    >>> rec.recast()
    'you can have a look at our catalogue in the services tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'you can have a look at our catalogue in the services tab'
    >>> 
    >>> # process='upper'
    >>> from swachhdata.text import CaseRecast
    >>> text = 'You can have a look at our catalogue in the services tab'
    >>> rec = CaseRecast(process='upper')
    >>> rec.setup(text)
    >>> rec.recast()
    'YOU CAN HAVE A LOOK AT OUR CATALOGUE IN THE SERVICES TAB'
    >>> # OR
    >>> rec.setup_recast(text)
    'YOU CAN HAVE A LOOK AT OUR CATALOGUE IN THE SERVICES TAB'
    >>> 
    >>> # process='fupper'
    >>> from swachhdata.text import CaseRecast
    >>> text = 'You can have a look at our catalogue in the services tab'
    >>> rec = CaseRecast(process='fupper')
    >>> rec.setup(text)
    >>> rec.recast()
    'You Can Have A Look At Our Catalogue In The Services Tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'You Can Have A Look At Our Catalogue In The Services Tab'
    """

    _name = 'CaseRecast'
    _valid_processes = ('lower', 'upper', 'fupper')
    _process_aliases = {'title': 'fupper', 'proper': 'fupper'}

    def __init__(self, process='lower', verbose=0):
        super().__init__(process, verbose)

    def _recast_text(self, text):
        if self._process == 'lower':
            return text.lower()
        if self._process == 'upper':
            return text.upper()
        return text.title()


class EmojiRecast(BaseTextRecast):
    """Recast text data by removing, replacing or extracting Emoji(s).
    
    Parameters
    ----------
    process: string ('remove', 'replace', 'extract', 'extract_remove', 'extract_replace'), default='remove'
    space_out: bool, default=False
        put spaces around emoji before processing (useful with process="replace")
    verbose: int (0, 1, -1), default=0

    Attributes
    ----------
    emojis : list of emoji(s)
        extracted emoji(s)

    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import EmojiRecast
    >>> text = 'Thanks a lot for your wishes! 😊'
    >>> rec = EmojiRecast(process='remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'Thanks a lot for your wishes!'
    >>> # OR
    >>> rec.setup_recast(text)
    'Thanks a lot for your wishes!'
    >>> 
    >>> # process='replace'
    >>> from swachhdata.text import EmojiRecast
    >>> text = 'Thanks a lot for your wishes! 😊'
    >>> rec = EmojiRecast(process='replace')
    >>> rec.setup(text)
    >>> rec.recast()
    'Thanks a lot for your wishes! smiling_face_with_smiling_eyes '
    >>> # OR
    >>> rec.setup_recast(text)
    'Thanks a lot for your wishes! smiling_face_with_smiling_eyes '
    >>> 
    >>> # process='extract'
    >>> from swachhdata.text import EmojiRecast
    >>> text = 'Thanks a lot for your wishes! 😊'
    >>> rec = EmojiRecast(process='extract')
    >>> rec.setup(text)
    >>> rec.recast()
    ['😊']
    >>> # OR
    >>> rec.setup_recast(text)
    ['😊']
    >>> # process='extract_remove'
    >>> from swachhdata.text import EmojiRecast
    >>> text = 'Thanks a lot for your wishes! 😊'
    >>> rec = EmojiRecast(process='extract_remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'Thanks a lot for your wishes!'
    ['😊']
    >>> # OR
    >>> rec.setup_recast(text)
    'Thanks a lot for your wishes!'
    ['😊']
    >>> # process='extract_replace'
    >>> from swachhdata.text import EmojiRecast
    >>> text = 'Thanks a lot for your wishes! 😊'
    >>> rec = EmojiRecast(process='extract_replace')
    >>> rec.setup(text)
    >>> rec.recast()
    'Thanks a lot for your wishes! smiling_face_with_smiling_eyes'
    ['😊']
    >>> # OR
    >>> rec.setup_recast(text)
    'Thanks a lot for your wishes! smiling_face_with_smiling_eyes'
    ['😊']
    """

    _name = 'EmojiRecast'
    _valid_processes = ('remove', 'replace', 'extract', 'extract_remove', 'extract_replace')
    _extract_attr = 'emojis'

    def __init__(self, process='remove', space_out=False, verbose=0):
        super().__init__(process, verbose)
        self._space_out = space_out
        self.emojis = None

    def _recast_text(self, text):
        # emoji.emoji_list understands multi-codepoint emoji such as
        # skin tones, flags and ZWJ sequences (👍🏽, 🇮🇳, 👨‍👩‍👧).
        found = [item['emoji'] for item in emoji.emoji_list(text)]
        if self._process == 'extract':
            return found

        if self._space_out and found:
            text = emoji.replace_emoji(text, replace=lambda chars, data: f' {chars} ')
            text = _squash_spaces(text)

        if self._process in ('remove', 'extract_remove'):
            text = _squash_spaces(emoji.replace_emoji(text, replace=' '))
        else:
            text = emoji.demojize(text, delimiters=('', ''))

        if self._process.startswith('extract_'):
            return text, found
        return text


class HashtagsRecast(BaseTextRecast):
    """Recast text data by removing or extracting Hashtag(s).

     supported:
        * #sample_website
        * #sample_website123
        * #123sample_website
        * #sample_website
    
    Parameters
    ----------
    process: string ('remove', 'extract', 'extract_remove'), default='remove'
    verbose: int (0, 1, -1), default=0

    Attributes
    ----------
    regex : string
        regex being used by recast

    hashtags : list of string(s)
        extracted hashtag(s)
    
    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import HashtagsRecast
    >>> text = 'Post a photo with tag #samplephoto to win prizes'
    >>> rec = HashtagsRecast(process='remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'Post a photo with tag to win prizes'
    >>> # OR
    >>> rec.setup_recast(text)
    'Post a photo with tag to win prizes'
    >>> 
    >>> # process='extract'
    >>> from swachhdata.text import HashtagsRecast
    >>> text = 'Post a photo with tag #samplephoto to win prizes'
    >>> rec = HashtagsRecast(process='extract')
    >>> rec.setup(text)
    >>> rec.recast()
    ['#samplephoto']
    >>> # OR
    >>> rec.setup_recast(text)
    ['#samplephoto']
    >>> 
    >>> # process='extract_remove'
    >>> from swachhdata.text import HashtagsRecast
    >>> text = 'Post a photo with tag #samplephoto to win prizes'
    >>> rec = HashtagsRecast(process='extract_remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'Post a photo with tag to win prizes'
    ['#samplephoto']
    >>> # OR
    >>> rec.setup_recast(text)
    'Post a photo with tag to win prizes'
    ['#samplephoto']
    """

    _name = 'HashtagsRecast'
    _valid_processes = ('remove', 'extract', 'extract_remove')
    _extract_attr = 'hashtags'
    _compiled = re.compile(r'(?<![\w#&])(#\w+)')

    def __init__(self, process='remove', verbose=0):
        super().__init__(process, verbose)
        self.hashtags = None

    @property
    def regex(self):
        return self._compiled.pattern

    def _recast_text(self, text):
        if self._process == 'extract':
            return self._compiled.findall(text)
        hashtags = self._compiled.findall(text)
        text = _squash_spaces(self._compiled.sub(' ', text))
        if self._process == 'remove':
            return text
        return text, hashtags


class ShortWordsRecast(BaseTextRecast):
    """Recast text data by removing (short) words of specified length.
    
    Parameters
    ----------
    min_length int (>0), default=3
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> # min_length=3
    >>> from swachhdata.text import ShortWordsRecast
    >>> text = 'You can have a look at our catalogue in the services tab'
    >>> rec = ShortWordsRecast(min_length=3)
    >>> rec.setup(text)
    >>> rec.recast()
    'have look catalogue services'
    >>> # OR
    >>> rec.setup_recast(text)
    'have look catalogue services'
    """

    _name = 'ShortWordsRecast'

    def __init__(self, min_length=3, verbose=0):
        if isinstance(min_length, bool) or not isinstance(min_length, int) or min_length < 0:
            raise ValueError(f'min_length must be a non-negative int, got {min_length!r}')
        super().__init__(verbose=verbose)
        self._min_length = min_length

    @property
    def _label(self):
        return f'remove [min_length={self._min_length}]'

    def _recast_text(self, text):
        return ' '.join(word for word in text.split() if len(word) > self._min_length)


class StopWordsRecast(BaseTextRecast):
    """Recast text data by removing stop words.
    
    Parameters
    ----------
    package: str ('nltk', 'spacy', 'custom'), default='nltk'
    stopwords: list (package='custom'), list of stopwords
    verbose: int (0, 1, -1), default=0
    ignore_case: bool, default=False
        also remove stop words written with capitals (e.g. 'You', 'The')


    Examples
    --------
    >>> from swachhdata.text import StopWordsRecast
    >>> text = 'You can have a look at our catalogue in the services tab'
    >>> rec = StopWordsRecast(package='nltk')
    >>> rec.setup(text)
    >>> rec.recast()
    'You look catalogue services tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'You look catalogue services tab'
    """

    _name = 'StopWordsRecast'

    def __init__(self, package='nltk', stopwords=None, verbose=0, ignore_case=False):
        _check_package(self._name, package, ('nltk', 'spacy', 'custom'))
        if package == 'custom':
            if stopwords is None:
                raise ValueError('StopWordsRecast: package="custom" needs a stopwords list')
            stopwords = probe_string_data(stopwords)
        super().__init__(verbose=verbose)
        self._package = package
        self._ignore_case = ignore_case
        self._custom = stopwords
        self._stopWords = None

    @property
    def _label(self):
        return f'remove [package={self._package}]'

    def _prepare(self):
        if self._stopWords is not None:
            return
        if self._package == 'nltk':
            _ensure_nltk(('corpora/stopwords', 'stopwords'))
            from nltk.corpus import stopwords
            words = stopwords.words('english')
        elif self._package == 'spacy':
            # The stop word list ships with spaCy itself; no model is needed.
            from spacy.lang.en.stop_words import STOP_WORDS
            words = STOP_WORDS
        else:
            words = self._custom
        if self._ignore_case:
            words = [word.lower() for word in words]
        self._stopWords = frozenset(words)

    def _recast_text(self, text):
        if self._ignore_case:
            return ' '.join(word for word in text.split() if word.lower() not in self._stopWords)
        return ' '.join(word for word in text.split() if word not in self._stopWords)


class NumbersRecast(BaseTextRecast):
    """Recast text data by removing, replacing or extracting numbers.

    Number formats supported:
    * 1234567
    * 1,234,567 (use separator=',')
    * 12,34,567 (use separator=',')
    * 123.4567 (if not decimal, use separator='.')
    
    Parameters
    ----------
    process: string ('remove', 'replace', 'extract', 'extract_remove', 'extract_replace'), default='remove'
    separator: str (',', '.'), default=None
        thousands separator removed between digits (``seperator`` is still accepted)
    verbose: int (0, 1, -1), default=0

    Attributes
    ----------
    numbers : list of number(s)
        extracted number(s)
    

    Examples
    --------
    >>> # process='remove'
    >>> from swachhdata.text import NumbersRecast
    >>> text = 'The sales turnover of quarter 1 this year was $ 123456'
    >>> rec = NumbersRecast(process='remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'The sales turnover of quarter  this year was $ '
    >>> # OR
    >>> rec.setup_recast(text)
    'The sales turnover of quarter  this year was $ '
    >>> 
    >>> # process='replace'
    >>> from swachhdata.text import NumbersRecast
    >>> text = 'The sales turnover of quarter 1 this year was $ 123456'
    >>> rec = NumbersRecast(process='replace')
    >>> rec.setup(text)
    >>> rec.recast()
    'The sales turnover of quarter one this year was $ one hundred and twenty-three thousand, four hundred and fifty-six'
    >>> # OR
    >>> rec.setup_recast(text)
    'The sales turnover of quarter one this year was $ one hundred and twenty-three thousand, four hundred and fifty-six'
    >>> 
    >>> # process='extract'
    >>> from swachhdata.text import NumbersRecast
    >>> text = 'The sales turnover of quarter 1 this year was $ 123456'
    >>> rec = NumbersRecast(process='extract')
    >>> rec.setup(text)
    >>> rec.recast()
    ['1', '123456']
    >>> # OR
    >>> rec.setup_recast(text)
    ['1', '123456']
    >>> # process='extract_remove'
    >>> from swachhdata.text import NumbersRecast
    >>> text = 'The sales turnover of quarter 1 this year was $ 123456'
    >>> rec = NumbersRecast(process='extract_remove')
    >>> rec.setup(text)
    >>> rec.recast()
    'The sales turnover of quarter  this year was $ '
    ['1', '123456']
    >>> # OR
    >>> rec.setup_recast(text)
    'The sales turnover of quarter  this year was $ '
    ['1', '123456']
    >>> # process='extract_replace'
    >>> from swachhdata.text import NumbersRecast
    >>> text = 'The sales turnover of quarter 1 this year was $ 123456'
    >>> rec = NumbersRecast(process='extract_replace')
    >>> rec.setup(text)
    >>> rec.recast()
    'The sales turnover of quarter one this year was $ one hundred and twenty-three thousand, four hundred and fifty-six'
    ['1', '123456']
    >>> # OR
    >>> rec.setup_recast(text)
    'The sales turnover of quarter one this year was $ one hundred and twenty-three thousand, four hundred and fifty-six'
    ['1', '123456']
    """

    _name = 'NumbersRecast'
    _valid_processes = ('remove', 'replace', 'extract', 'extract_remove', 'extract_replace')
    _extract_attr = 'numbers'
    _number = re.compile(r'[0-9]+')
    _separators = {
        ',': re.compile(r'(?<=\d),(?=\d)'),
        '.': re.compile(r'(?<=\d)\.(?=\d)'),
    }

    def __init__(self, process='remove', separator=None, verbose=0, seperator=None):
        if separator is None:
            # "seperator" is the original (misspelt) name, kept for compatibility.
            separator = seperator
        if separator not in (None, ',', '.'):
            raise ValueError(f"separator must be None, ',' or '.', got {separator!r}")
        super().__init__(process, verbose)
        self._separator = separator
        self.numbers = None

    @staticmethod
    def _to_words(match):
        try:
            return num2words.num2words(int(match.group(0)))
        except (OverflowError, ValueError, NotImplementedError):
            return match.group(0)

    def _recast_text(self, text):
        if self._separator is not None:
            # Only drop the separator between two digits, never between words.
            text = self._separators[self._separator].sub('', text)

        if self._process == 'extract':
            return self._number.findall(text)

        numbers = self._number.findall(text)
        if self._process in ('remove', 'extract_remove'):
            text = self._number.sub('', text)
        else:
            text = self._number.sub(self._to_words, text)

        if self._process.startswith('extract_'):
            return text, numbers
        return text


class AlphabetRecast(BaseTextRecast):
    """Recast text data by removing all accented, non ascii characters and keeping only alphabets.
    
    Parameters
    ----------
    process: string / list ('all', 'keep_alpha', 'rem_non_ascii', 'rem_acc_char', or combination in a list), default='all'
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> # process='all' (default)
    >>> from swachhdata.text import AlphabetRecast
    >>> text = 'It was past lunch time so the 3 of us dropped by The Main Street Café ☕️ for a late lunch 🍛'
    >>> rec = AlphabetRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'It was past lunch time so the   of us dropped by The Main Street Cafe  for a late lunch '
    >>> # OR
    >>> rec.setup_recast(text
    'It was past lunch time so the   of us dropped by The Main Street Cafe  for a late lunch '
    """

    _name = 'AlphabetRecast'
    _steps = ('all', 'keep_alpha', 'rem_non_ascii', 'rem_acc_char')

    def __init__(self, process='all', verbose=0):
        steps = process if isinstance(process, list) else [process]
        if not steps:
            raise ValueError('AlphabetRecast: process list is empty')
        for step in steps:
            if step not in self._steps:
                raise ValueError(
                    f'AlphabetRecast: unsupported process {step!r}, expected one of {list(self._steps)}'
                )
        super().__init__(process, verbose)
        self._steps_to_run = steps

    @property
    def _label(self):
        return ', '.join(self._steps_to_run)

    @staticmethod
    def _apply(text, step):
        if step == 'all':
            text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('utf-8', 'ignore')
            return re.sub(r'[^a-zA-Z]', ' ', text)
        if step == 'keep_alpha':
            return re.sub(r'[^a-zA-Z]', ' ', text)
        if step == 'rem_non_ascii':
            return re.sub(r'[^\x00-\x7F]+', ' ', text)
        return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('utf-8', 'ignore')

    def _recast_text(self, text):
        for step in self._steps_to_run:
            text = self._apply(text, step)
        return text


class PunctuationsRecast(BaseTextRecast):
    """Recast text data by removing punctuations.
    
    Parameters
    ----------
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> from swachhdata.text import PunctuationsRecast
    >>> text = 'Have you fed that dog? I told you, "Don't feed that dog!"'
    >>> rec = PunctuationsRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'Have you fed that dog I told you Don t feed that dog'
    >>> # OR
    >>> rec.setup_recast(text)
    'Have you fed that dog I told you Don t feed that dog'
    """

    _name = 'PunctuationsRecast'
    _table = str.maketrans(string.punctuation, ' ' * len(string.punctuation))

    def __init__(self, verbose=0):
        super().__init__(verbose=verbose)

    @property
    def _label(self):
        return 'remove'

    def _recast_text(self, text):
        return _squash_spaces(text.translate(self._table))


class TokenisationRecast(BaseTextRecast):
    """Recast text data by tokenising it.

    Tokenisation supported:
        * word tokenisation
        * sentence tokenisation
    
    Parameters
    ----------
    package: string ('nltk', 'spacy'), default='nltk'
    method: string ('word', 'sentence'), default='word'

    Attributes
    ----------
    tokens : list of list(s) of token(s)

    Notes
    -----
    The output is lists of tokens rather than text, so in a Pipeline
    TokenisationRecast can only be the last step.
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> # method='word'
    >>> from swachhdata.text import TokenisationRecast
    >>> text = 'Grabbing her umbrella, Kate raced out of the house. Confused by her sister’s sudden change in mood, Jill stayed quiet.'
    >>> rec = TokenisationRecast(package='nltk', method='word')
    >>> rec.setup(text)
    >>> rec.recast()
    ['Grabbing', 'her', 'umbrella', ',', 'Kate', 'raced', 'out', 'of', 'the', 'house', '.', 'Confused', 'by', 'her', 'sister', '’', 's', 'sudden', 'change', 'in', 'mood', ',', 'Jill', 'stayed', 'quiet', '.']
    >>> # OR
    >>> rec.setup_recast(text)
    ['Grabbing', 'her', 'umbrella', ',', 'Kate', 'raced', 'out', 'of', 'the', 'house', '.', 'Confused', 'by', 'her', 'sister', '’', 's', 'sudden', 'change', 'in', 'mood', ',', 'Jill', 'stayed', 'quiet', '.']
    >>> 
    >>> # method='sentence'
    >>> from swachhdata.text import TokenisationRecast
    >>> text = 'Grabbing her umbrella, Kate raced out of the house. Confused by her sister’s sudden change in mood, Jill stayed quiet.'
    >>> rec = TokenisationRecast(package='nltk', method='sentence')
    >>> rec.setup(text)
    >>> rec.recast()
    ['Grabbing her umbrella, Kate raced out of the house.', 'Confused by her sister’s sudden change in mood, Jill stayed quiet.']
    >>> # OR
    >>> rec.setup_recast(text)
    ['Grabbing her umbrella, Kate raced out of the house.', 'Confused by her sister’s sudden change in mood, Jill stayed quiet.']
    """

    _name = 'TokenisationRecast'
    # Returns lists of tokens, not text: it can only end a Pipeline.
    _terminal = True

    def __init__(self, package='nltk', method='word', verbose=0):
        _check_package(self._name, package, ('nltk', 'spacy'))
        if method not in ('word', 'sentence'):
            raise ValueError(
                f"TokenisationRecast: expected method 'word' or 'sentence', got {method!r}"
            )
        super().__init__(verbose=verbose)
        self._package = package
        self._method = method
        self.tokens = None

    @property
    def _label(self):
        return f'{self._method} [package={self._package}]'

    def _prepare(self):
        if self._package == 'nltk':
            _ensure_nltk(('tokenizers/punkt_tab', 'punkt_tab'), ('tokenizers/punkt', 'punkt'))
            from nltk.tokenize import sent_tokenize, word_tokenize
            self._tokenize = word_tokenize if self._method == 'word' else sent_tokenize
        else:
            self._nlp = _load_spacy('en_core_web_sm')

    def _recast_text(self, text):
        if self._package == 'nltk':
            return self._tokenize(text)
        doc = self._nlp(text)
        if self._method == 'word':
            return [token.text for token in doc]
        return [sentence.text for sentence in doc.sents]

    def recast(self):
        super(BaseTextRecast, self).recast()
        self._prepare()
        tokens = [self._recast_text(text) for text in self._progress(self.data, self._label)]
        self.tokens = tokens
        return tokens


class StemmingRecast(BaseTextRecast):
    """Recast text data by performing stemming on it.
    
    Parameters
    ----------
    package: string ('nltk'), default='nltk'
    method: string ('porter', 'snowball', 'lancaster'), default='porter'
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> # method='porter'
    >>> from swachhdata.text import StemmingRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> rec = StemmingRecast(method='porter')
    >>> rec.setup(text)
    >>> rec.recast()
    'you can have a look at our catalogu at www.samplewebsite.com in the servic tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'you can have a look at our catalogu at www.samplewebsite.com in the servic tab'
    >>> 
    >>> # method='snowball'
    >>> from swachhdata.text import StemmingRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> rec = StemmingRecast(method='snowball')
    >>> rec.setup(text)
    >>> rec.recast()
    'you can have a look at our catalogu at www.samplewebsite.com in the servic tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'you can have a look at our catalogu at www.samplewebsite.com in the servic tab'
    """

    _name = 'StemmingRecast'
    _methods = ('porter', 'snowball', 'lancaster')

    def __init__(self, package='nltk', method='porter', verbose=0):
        _check_package(self._name, package, ('nltk',))
        if method not in self._methods:
            raise ValueError(
                f'StemmingRecast: expected method to be one of {list(self._methods)}, got {method!r}'
            )
        super().__init__(verbose=verbose)
        self._package = package
        self._method = method
        self._stemmer = None

    @property
    def _label(self):
        return f'stemming [method={self._method}]'

    def _prepare(self):
        if self._stemmer is not None:
            return
        if self._method == 'porter':
            from nltk.stem.porter import PorterStemmer
            self._stemmer = PorterStemmer()
        elif self._method == 'snowball':
            from nltk.stem.snowball import SnowballStemmer
            self._stemmer = SnowballStemmer('english')
        else:
            from nltk.stem.lancaster import LancasterStemmer
            self._stemmer = LancasterStemmer()

    def _recast_text(self, text):
        return ' '.join(self._stemmer.stem(word) for word in text.split())


class LemmatizationRecast(BaseTextRecast):
    """Recast text data by performing lemmatization on it.
    
    Parameters
    ----------
    package: string ('nltk', 'spacy'), default='nltk'
    verbose: int (0, 1, -1), default=0
    

    Examples
    --------
    >>> from swachhdata.text import LemmatizationRecast
    >>> text = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'
    >>> rec = LemmatizationRecast()
    >>> rec.setup(text)
    >>> rec.recast()
    'You can have a look at our catalogue at www.samplewebsite.com in the service tab'
    >>> # OR
    >>> rec.setup_recast(text)
    'You can have a look at our catalogue at www.samplewebsite.com in the service tab'
    """

    _name = 'LemmatizationRecast'

    def __init__(self, package='nltk', verbose=0):
        _check_package(self._name, package, ('nltk', 'spacy'))
        super().__init__(verbose=verbose)
        self._package = package
        self._lemmatizer = None

    @property
    def _label(self):
        return f'lemmatization [package={self._package}]'

    def _prepare(self):
        if self._lemmatizer is not None:
            return
        if self._package == 'spacy':
            self._lemmatizer = _load_spacy('en_core_web_sm', ('parser', 'ner'))
            return
        _ensure_nltk(('corpora/wordnet', 'wordnet'))
        _ensure_nltk(
            ('taggers/averaged_perceptron_tagger_eng', 'averaged_perceptron_tagger_eng'),
            ('taggers/averaged_perceptron_tagger', 'averaged_perceptron_tagger'),
        )
        from nltk.corpus import wordnet
        from nltk.stem import WordNetLemmatizer
        self._wordnet_tags = {'J': wordnet.ADJ, 'N': wordnet.NOUN, 'V': wordnet.VERB, 'R': wordnet.ADV}
        self._noun = wordnet.NOUN
        self._lemmatizer = WordNetLemmatizer()

    def _recast_text(self, text):
        if self._package == 'spacy':
            return ' '.join(token.lemma_ for token in self._lemmatizer(text))

        import nltk
        words = text.split()
        if not words:
            return ''
        # Tag the whole sentence at once: faster, and the tagger sees context.
        tagged = nltk.pos_tag(words)
        return ' '.join(
            self._lemmatizer.lemmatize(word, self._wordnet_tags.get(tag[:1].upper(), self._noun))
            for word, tag in tagged
        )
