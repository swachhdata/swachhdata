import pytest

import swachhdata.text as sdt


# ---------------------------------------------------------------------- #
# urlRecast
# ---------------------------------------------------------------------- #
class TestUrlRecast:
    TEXT = 'You can have a look at our catalogue at www.samplewebsite.com in the services tab'

    def test_docstring_examples(self):
        assert sdt.urlRecast().setup_recast(self.TEXT) == [
            'You can have a look at our catalogue at in the services tab']
        assert sdt.urlRecast(process='extract').setup_recast(self.TEXT) == [['www.samplewebsite.com']]
        rec = sdt.urlRecast(process='extract_remove')
        text, urls = rec.setup_recast(self.TEXT)
        assert text == ['You can have a look at our catalogue at in the services tab']
        assert urls == [['www.samplewebsite.com']]
        assert rec.urls == urls and rec.data == text

    @pytest.mark.parametrize('url', [
        'http://www.website.com',
        'https://www.website.com',
        'www.website.com',
        'website.com',
        'www.website.gov.in/website.html',
        'http://192.168.1.1/website.jpg',
        'www.website.com:8080/website.jpg',
        '192.168.1.1/website.jpg',
        '2001:0db8:0000:85a3:0000:0000:ac1f:8001/website.jpg',
        'https://example.com/search?q=swachh&page=2',
        'HTTPS://EXAMPLE.COM/Path',
        'WWW.EXAMPLE.COM',
    ])
    def test_supported_urls_are_extracted_whole(self, url):
        assert sdt.urlRecast(process='extract').setup_recast(f'go to {url} now') == [[url]]

    def test_ellipsis_is_kept(self):
        # Regression: every "..." in the text used to be deleted.
        assert sdt.urlRecast().setup_recast('Wait... what') == ['Wait... what']

    def test_ellipsis_after_url(self):
        assert sdt.urlRecast(process='extract').setup_recast('see www.site.com...') == [['www.site.com']]

    def test_trailing_full_stop_is_not_part_of_url(self):
        assert sdt.urlRecast(process='extract').setup_recast('Read www.site.com/page.') == [['www.site.com/page']]

    def test_capitalised_sentence_join_is_not_a_url(self):
        assert sdt.urlRecast(process='extract').setup_recast('the end.Next sentence') == [[]]

    def test_bare_number_after_url_is_not_a_port(self):
        # Regression: the port group's alternation could swallow bare 5-digit numbers.
        assert sdt.urlRecast(process='extract').setup_recast('site.com 12345') == [['site.com']]

    def test_port_numbers(self):
        assert sdt.urlRecast(process='extract').setup_recast('site.com:65535/x') == [['site.com:65535/x']]

    def test_regex_property(self):
        assert isinstance(sdt.urlRecast().regex, str)

    def test_no_urls(self):
        assert sdt.urlRecast().setup_recast(['plain text']) == ['plain text']


# ---------------------------------------------------------------------- #
# htmlRecast
# ---------------------------------------------------------------------- #
class TestHtmlRecast:
    def test_docstring_example(self):
        text = '<a href="www.samplewebsite.com">Click Here</a> to have a look at the menu in the services tab'
        assert sdt.htmlRecast().setup_recast(text) == [
            'Click Here to have a look at the menu in the services tab']

    def test_block_elements_do_not_merge_words(self):
        assert sdt.htmlRecast().setup_recast('<p>first</p><p>second</p>') == ['first second']

    def test_entities_are_unescaped(self):
        assert sdt.htmlRecast().setup_recast('Fish &amp; Chips') == ['Fish & Chips']

    def test_plain_text_and_url_like_text(self):
        assert sdt.htmlRecast().setup_recast(['no tags here', 'www.site.com']) == ['no tags here', 'www.site.com']

    def test_empty(self):
        assert sdt.htmlRecast().setup_recast('') == ['']


# ---------------------------------------------------------------------- #
# EscapeSequencesRecast
# ---------------------------------------------------------------------- #
def test_escape_sequences():
    rec = sdt.EscapeSequencesRecast()
    assert rec.setup_recast('To have a look at the menu\nClick Here') == ['To have a look at the menu Click Here']
    assert rec.setup_recast('a\rb\tc\fd\ve') == ['a b c d e']


# ---------------------------------------------------------------------- #
# MentionsRecast
# ---------------------------------------------------------------------- #
class TestMentionsRecast:
    TEXT = 'If you like the service we offer, post a review on google and tag us @jondoe'

    def test_docstring_examples(self):
        expected = 'If you like the service we offer, post a review on google and tag us'
        assert sdt.MentionsRecast().setup_recast(self.TEXT) == [expected]
        assert sdt.MentionsRecast(process='extract').setup_recast(self.TEXT) == [['@jondoe']]
        rec = sdt.MentionsRecast(process='extract_remove')
        assert rec.setup_recast(self.TEXT) == ([expected], [['@jondoe']])
        assert rec.mentions == [['@jondoe']]

    @pytest.mark.parametrize('mention', [
        '@jon_doe', '@123jon_doe', '@jon_doe123', '@jondoe', '@jon.doe', '@jon:doe', '@jon-doe',
    ])
    def test_supported_mentions(self, mention):
        assert sdt.MentionsRecast(process='extract').setup_recast(f'hi {mention} there') == [[mention]]

    def test_trailing_punctuation_is_not_part_of_mention(self):
        assert sdt.MentionsRecast(process='extract').setup_recast('thanks @jondoe.') == [['@jondoe']]

    def test_email_addresses_are_not_mentions(self):
        assert sdt.MentionsRecast(process='extract').setup_recast('mail jon@example.com') == [[]]

    def test_extract_leaves_data_unchanged(self):
        rec = sdt.MentionsRecast(process='extract')
        rec.setup_recast('hi @a')
        assert rec.data == ['hi @a']


# ---------------------------------------------------------------------- #
# ContractionsRecast
# ---------------------------------------------------------------------- #
def test_contractions():
    text = "They're going to wildlife sanctuary, I guess I'll be there too."
    assert sdt.ContractionsRecast().setup_recast(text) == [
        'They are going to wildlife sanctuary, I guess I will be there too.']


# ---------------------------------------------------------------------- #
# CaseRecast
# ---------------------------------------------------------------------- #
@pytest.mark.parametrize('process, expected', [
    ('lower', 'you can have a look'),
    ('upper', 'YOU CAN HAVE A LOOK'),
    ('fupper', 'You Can Have A Look'),
    ('title', 'You Can Have A Look'),
    ('proper', 'You Can Have A Look'),
])
def test_case(process, expected):
    assert sdt.CaseRecast(process=process).setup_recast('You can have a look') == [expected]


# ---------------------------------------------------------------------- #
# EmojiRecast
# ---------------------------------------------------------------------- #
class TestEmojiRecast:
    TEXT = 'Thanks a lot for your wishes! 😊'

    def test_remove(self):
        assert sdt.EmojiRecast().setup_recast(self.TEXT) == ['Thanks a lot for your wishes!']

    def test_remove_keeps_word_attached_to_emoji(self):
        # Regression: "great😊" used to be deleted entirely.
        assert sdt.EmojiRecast().setup_recast('great😊 job') == ['great job']

    def test_remove_multi_codepoint_emoji(self):
        assert sdt.EmojiRecast().setup_recast('ok 👍🏽 🇮🇳 👨‍👩‍👧 done') == ['ok done']

    def test_replace(self):
        assert sdt.EmojiRecast(process='replace').setup_recast(self.TEXT) == [
            'Thanks a lot for your wishes! smiling_face_with_smiling_eyes']

    def test_replace_with_space_out(self):
        assert sdt.EmojiRecast(process='replace', space_out=True).setup_recast('great😊') == [
            'great smiling_face_with_smiling_eyes']
        assert sdt.EmojiRecast(process='replace').setup_recast('great😊') == [
            'greatsmiling_face_with_smiling_eyes']

    def test_extract_whole_emoji(self):
        # Regression: skin tones, flags and ZWJ sequences used to be split up.
        rec = sdt.EmojiRecast(process='extract')
        assert rec.setup_recast('👨‍👩‍👧 🇮🇳 👍🏽') == [['👨‍👩‍👧', '🇮🇳', '👍🏽']]
        assert rec.emojis == [['👨‍👩‍👧', '🇮🇳', '👍🏽']]
        assert rec.data == ['👨‍👩‍👧 🇮🇳 👍🏽']

    def test_extract_remove(self):
        rec = sdt.EmojiRecast(process='extract_remove')
        assert rec.setup_recast(self.TEXT) == (['Thanks a lot for your wishes!'], [['😊']])
        assert rec.data == ['Thanks a lot for your wishes!']

    def test_extract_replace(self):
        rec = sdt.EmojiRecast(process='extract_replace')
        assert rec.setup_recast(self.TEXT) == (
            ['Thanks a lot for your wishes! smiling_face_with_smiling_eyes'], [['😊']])

    def test_no_emoji(self):
        assert sdt.EmojiRecast(process='extract_remove').setup_recast('plain') == (['plain'], [[]])

    def test_is_fast_enough(self):
        # Regression: membership tests against a 5,000-item list took ~8 ms a row.
        import time
        rows = ['hello world this is a sentence of text ' * 5] * 2000
        start = time.perf_counter()
        sdt.EmojiRecast(process='extract').setup_recast(rows)
        assert time.perf_counter() - start < 5


# ---------------------------------------------------------------------- #
# HashtagsRecast
# ---------------------------------------------------------------------- #
class TestHashtagsRecast:
    TEXT = 'Post a photo with tag #samplephoto to win prizes'

    def test_docstring_examples(self):
        assert sdt.HashtagsRecast().setup_recast(self.TEXT) == ['Post a photo with tag to win prizes']
        assert sdt.HashtagsRecast(process='extract').setup_recast(self.TEXT) == [['#samplephoto']]
        rec = sdt.HashtagsRecast(process='extract_remove')
        assert rec.setup_recast(self.TEXT) == (['Post a photo with tag to win prizes'], [['#samplephoto']])
        assert rec.hashtags == [['#samplephoto']]

    @pytest.mark.parametrize('tag', ['#sample_website', '#sample_website123', '#123sample_website', '#café'])
    def test_supported_hashtags(self, tag):
        assert sdt.HashtagsRecast(process='extract').setup_recast(f'a {tag} b') == [[tag]]

    def test_html_entities_and_mid_word_hash_are_not_hashtags(self):
        assert sdt.HashtagsRecast(process='extract').setup_recast('it&#39;s C#sharp') == [[]]

    def test_regex_property_is_the_one_used(self):
        rec = sdt.HashtagsRecast()
        assert '#' in rec.regex


# ---------------------------------------------------------------------- #
# ShortWordsRecast
# ---------------------------------------------------------------------- #
class TestShortWordsRecast:
    def test_docstring_example(self):
        text = 'You can have a look at our catalogue in the services tab'
        assert sdt.ShortWordsRecast(min_length=3).setup_recast(text) == ['have look catalogue services']

    def test_zero_keeps_everything(self):
        assert sdt.ShortWordsRecast(min_length=0).setup_recast('a bb') == ['a bb']

    @pytest.mark.parametrize('bad', [-1, 1.5, '3', True])
    def test_invalid_min_length(self, bad):
        with pytest.raises(ValueError):
            sdt.ShortWordsRecast(min_length=bad)


# ---------------------------------------------------------------------- #
# NumbersRecast
# ---------------------------------------------------------------------- #
class TestNumbersRecast:
    TEXT = 'The sales turnover of quarter 1 this year was $ 123456'

    def test_remove(self):
        assert sdt.NumbersRecast().setup_recast(self.TEXT) == ['The sales turnover of quarter  this year was $ ']

    def test_replace(self):
        assert sdt.NumbersRecast(process='replace').setup_recast(self.TEXT) == [
            'The sales turnover of quarter one this year was $ one hundred and twenty-three thousand, '
            'four hundred and fifty-six']

    def test_extract(self):
        rec = sdt.NumbersRecast(process='extract')
        assert rec.setup_recast(self.TEXT) == [['1', '123456']]
        assert rec.numbers == [['1', '123456']]
        assert rec.data == [self.TEXT]

    def test_extract_remove_updates_data(self):
        # Regression: the cleaned text used to be thrown away.
        rec = sdt.NumbersRecast(process='extract_remove')
        assert rec.setup_recast('I have 3 cats') == (['I have  cats'], [['3']])
        assert rec.data == ['I have  cats']
        assert rec.numbers == [['3']]

    def test_extract_replace_updates_data(self):
        rec = sdt.NumbersRecast(process='extract_replace')
        assert rec.setup_recast('I have 3 cats') == (['I have three cats'], [['3']])
        assert rec.data == ['I have three cats']

    @pytest.mark.parametrize('text, expected', [
        ('1,234,567', [['1234567']]),
        ('12,34,567', [['1234567']]),
        ('apples,oranges 1,000', [['1000']]),
    ])
    def test_comma_separator(self, text, expected):
        assert sdt.NumbersRecast(process='extract', separator=',').setup_recast(text) == expected

    def test_separator_only_between_digits(self):
        # Regression: "apples,oranges" used to become "applesoranges".
        assert sdt.NumbersRecast(separator=',').setup_recast('apples,oranges 1,000') == ['apples,oranges ']

    def test_dot_separator(self):
        assert sdt.NumbersRecast(process='extract', separator='.').setup_recast('1.234.567 end.') == [['1234567']]

    def test_old_misspelt_keyword_still_works(self):
        assert sdt.NumbersRecast(process='extract', seperator=',').setup_recast('1,000') == [['1000']]

    def test_invalid_separator(self):
        with pytest.raises(ValueError):
            sdt.NumbersRecast(separator=';')

    def test_huge_number_does_not_crash_replace(self):
        huge = '9' * 400
        assert sdt.NumbersRecast(process='replace').setup_recast(huge) == [huge]


# ---------------------------------------------------------------------- #
# AlphabetRecast
# ---------------------------------------------------------------------- #
class TestAlphabetRecast:
    TEXT = 'It was past lunch time so the 3 of us dropped by The Main Street Café ☕️ for a late lunch 🍛'

    def test_all(self):
        assert sdt.AlphabetRecast().setup_recast(self.TEXT) == [
            'It was past lunch time so the   of us dropped by The Main Street Cafe  for a late lunch ']

    def test_individual_steps(self):
        assert sdt.AlphabetRecast('keep_alpha').setup_recast('a1-b') == ['a  b']
        assert sdt.AlphabetRecast('rem_non_ascii').setup_recast('naïve☕') == ['na ve ']
        assert sdt.AlphabetRecast('rem_acc_char').setup_recast('Café') == ['Cafe']

    def test_list_of_steps_run_in_order(self):
        assert sdt.AlphabetRecast(['rem_acc_char', 'keep_alpha']).setup_recast('Café 1') == ['Cafe  ']

    @pytest.mark.parametrize('bad', ['nope', ['all', 'nope'], []])
    def test_invalid_process(self, bad):
        with pytest.raises(ValueError):
            sdt.AlphabetRecast(bad)


# ---------------------------------------------------------------------- #
# PunctuationsRecast
# ---------------------------------------------------------------------- #
class TestPunctuationsRecast:
    def test_docstring_example(self):
        text = 'Have you fed that dog? I told you, "Don\'t feed that dog!"'
        assert sdt.PunctuationsRecast().setup_recast(text) == [
            'Have you fed that dog I told you Don t feed that dog']

    def test_long_runs_of_punctuation_collapse_to_one_space(self):
        # Regression: 5+ spaces were not collapsed.
        assert sdt.PunctuationsRecast().setup_recast('a!!!!!!!!!b') == ['a b']

    def test_only_punctuation(self):
        assert sdt.PunctuationsRecast().setup_recast('?!.,') == ['']
