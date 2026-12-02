from translator.retrieval import Doc, VectorIndex, ngrams, text_contains_word, word_variants

DOCS = [
    Doc(1, "umntwana"), Doc(2, "abantwana"), Doc(3, "isikolo"),
    Doc(4, "enkosi"), Doc(5, "ivenkile"), Doc(6, "molo"),
]


def ids(hits):
    return [h.id for h in hits]


def test_ngrams_mark_word_boundaries():
    grams = ngrams("molo")
    assert "<mo" in grams and "lo>" in grams


def test_exact_word_scores_one():
    assert VectorIndex(DOCS).search("isikolo")[0].score == 1.0


def test_prefix_change_still_matches():
    # "bantwana" (vocative, no initial vowel) should still find "abantwana".
    assert ids(VectorIndex(DOCS).search("bantwana"))[0] == 2


def test_locative_variants():
    assert "sikolo" in word_variants("esikolweni")
    assert "venkilo" in word_variants("evenkileni") or "venkila" in word_variants("evenkileni")


def test_sentence_search_finds_locative_noun():
    found = ids(VectorIndex(DOCS).search_sentence("Abantwana baya esikolweni"))
    assert 2 in found and 3 in found


def test_unrelated_text_finds_nothing():
    assert VectorIndex(DOCS).search_sentence("xyz qqq") == []


def test_stopwords_are_ignored():
    index = VectorIndex([Doc(1, "how are you"), Doc(2, "teacher")])
    assert ids(index.search_sentence("you are the teacher")) == [2]


def test_two_word_phrases_need_a_strong_match():
    index = VectorIndex([Doc(1, "molweni"), Doc(2, "isikolo"), Doc(3, "hamba kakuhle")])
    assert 1 not in ids(index.search_sentence("baya esikolweni"))
    assert ids(index.search_sentence("Hamba kakuhle!"))[0] == 3


def test_text_contains_inflected_forms():
    assert text_contains_word("Abantwana baya esikolweni.", "isikolo")  # locative
    assert text_contains_word("Enkosi, titshala.", "utitshala")  # vocative
    assert text_contains_word("The children go to school.", "children")
    assert not text_contains_word("Enkosi, titshala.", "isibhedlele")
