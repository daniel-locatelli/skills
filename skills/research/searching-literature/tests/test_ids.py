import pytest

from lit_ids import BadInput, Seed, canon_arxiv, content_words, names_match, parse_seed, split_doi, tokens


@pytest.mark.parametrize("text", [
    "2408.08054", "2408.08054v2", "arXiv:2408.08054", "https://arxiv.org/abs/2408.08054v3",
    "https://arxiv.org/pdf/2408.08054v1.pdf", "https://arxiv.org/pdf/2408.08054",
    "10.48550/arXiv.2408.08054", "https://doi.org/10.48550/arXiv.2408.08054", "doi:10.48550/arxiv.2408.08054",
])
def test_arxiv_forms_normalize_to_one_seed(text):
    s = parse_seed(text)
    assert (s.doi, s.arxiv) == (None, "2408.08054")
    assert s.input == text


@pytest.mark.parametrize("text", ["10.1061/JCCEE5.CPENG-6386", "https://doi.org/10.1061/jccee5.cpeng-6386",
                                  "doi:10.1061/jccee5.cpeng-6386", "https://dx.doi.org/10.1061/jccee5.cpeng-6386"])
def test_doi_forms_normalize_lowercase(text):
    assert parse_seed(text) == Seed(text, doi="10.1061/jccee5.cpeng-6386", arxiv=None)


def test_legacy_arxiv_ids_keep_archive_rules():
    assert parse_seed("hep-th/9901001v2").arxiv == "hep-th/9901001"
    assert parse_seed("https://arxiv.org/abs/math.GT/0309136").arxiv == "math.GT/0309136"
    assert canon_arxiv("math.gt/0309136") == "math.GT/0309136"


@pytest.mark.parametrize("text", ["", "hello world", "10.1234", "https://example.org/abs/2408.08054", "12345"])
def test_unsupported_seed_raises(text):
    with pytest.raises(BadInput, match="unsupported seed"):
        parse_seed(text)


def test_split_doi():
    assert split_doi("10.48550/arxiv.2408.08054") == (None, "2408.08054")
    assert split_doi("10.1145/3787499") == ("10.1145/3787499", None)
    assert split_doi("not-a-doi") == (None, None)


def test_tokens_fold_accents_case_and_punctuation():
    assert tokens("André  BORRMANN") == ["andre", "borrmann"]
    assert tokens("Text2BIM: Generating—Models!") == ["text2bim", "generating", "models"]
    assert tokens(None) == []


def test_content_words_drop_short_and_stopwords():
    assert content_words("A Study of the Timber Plates with Robots") == ["study", "timber", "plates", "robots"]


@pytest.mark.parametrize("a,b,same", [
    ("John Smith", "John Smith", True),
    ("John Smith", "Smith John", True),
    ("John Smith", "Mary John", False),
    ("David Martin", "Martin Jones", False),
    ("Smith", "Smith", False),
    ("OpenAI", "OpenAI", False),
    ("A. Borrmann", "André Borrmann", False),
    (None, "John Smith", False),
])
def test_names_match_only_equal_or_reversed(a, b, same):
    assert names_match(a, b) is same
