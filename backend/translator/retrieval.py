"""
Vector search over the glossary using character n-gram TF-IDF vectors.

Why character n-grams instead of whole words? isiXhosa is agglutinative: one
root takes many prefixes and suffixes (umntwana / abantwana / ngabantwana).
Splitting words into 3-5 character pieces lets "abantwana" still match the
glossary entry "umntwana" through shared pieces like "ntwa" and "twan", where
an exact word match would find nothing.

Pure Python, no numpy: the glossary is small (hundreds to a few thousand
terms), so an in-memory index rebuilt when the glossary changes is plenty fast.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

NGRAM_SIZES = (3, 4, 5)
_word_re = re.compile(r"[a-zA-Z']+")

# Common English words that carry no glossary meaning on their own.
EN_STOPWORDS = {
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "to", "of", "and", "or", "in",
    "on", "at", "for", "with", "it", "this", "that", "you", "i", "we", "they", "he", "she",
    "my", "your", "our", "their", "his", "her", "me", "us", "them", "do", "does", "did",
    "have", "has", "had", "will", "can", "not", "so", "but", "if", "as", "by", "from",
}

# Locatives such as "esikolweni" (at school) wrap a noun in e-...-eni and often
# add a "w". Strip that so the stem can match "isikolo".
_locative_re = re.compile(r"^e(.{3,}?)w?eni$")


def word_variants(word: str) -> list[str]:
    """The word itself plus simple isiXhosa morphological variants."""
    variants = [word]
    m = _locative_re.match(word)
    if m:
        stem = m.group(1)
        variants += [stem + "o", stem + "a"]
    return variants


def normalise(text: str) -> str:
    return text.lower().replace("’", "'")


def ngrams(text: str) -> Counter[str]:
    """Character n-grams of each word, padded so word starts/ends count."""
    grams: Counter[str] = Counter()
    for word in _word_re.findall(normalise(text)):
        padded = f"<{word}>"
        for n in NGRAM_SIZES:
            for i in range(len(padded) - n + 1):
                grams[padded[i : i + n]] += 1
    return grams


@dataclass(frozen=True)
class Doc:
    id: int
    text: str  # the side of the glossary entry we search on


@dataclass
class Hit:
    id: int
    score: float


class VectorIndex:
    def __init__(self, docs: list[Doc]):
        self.docs = docs
        df: Counter[str] = Counter()
        tfs = [ngrams(d.text) for d in docs]
        for tf in tfs:
            df.update(tf.keys())
        n = max(len(docs), 1)
        # Smoothed IDF: rare n-grams carry more meaning.
        self.idf = {g: math.log((1 + n) / (1 + c)) + 1 for g, c in df.items()}
        self.vectors = [self._weigh(tf) for tf in tfs]

    def _weigh(self, tf: Counter[str]) -> dict[str, float]:
        vec = {g: (1 + math.log(c)) * self.idf.get(g, 0.0) for g, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {g: v / norm for g, v in vec.items()}

    def query_vector(self, text: str) -> dict[str, float]:
        return self._weigh(ngrams(text))

    def search(self, text: str, k: int = 10, min_score: float = 0.35) -> list[Hit]:
        """Cosine similarity of one query string against every glossary entry."""
        q = self.query_vector(text)
        if not q:
            return []
        hits = []
        for doc, vec in zip(self.docs, self.vectors):
            score = sum(w * vec.get(g, 0.0) for g, w in q.items())
            if score >= min_score:
                hits.append(Hit(doc.id, round(score, 3)))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]

    def search_sentence(
        self, sentence: str, k: int = 12, min_score: float = 0.55, margin: float = 0.1
    ) -> list[Hit]:
        """
        Search each word (and each two-word phrase) of a sentence separately and
        keep the best score per glossary entry. Searching the whole sentence as
        one vector would drown short terms in noise.

        Per chunk we keep only its best hit and any hit within `margin` of it,
        so a word that matches one entry strongly doesn't drag in weak lookalikes.
        """
        words = [w for w in _word_re.findall(normalise(sentence)) if w not in EN_STOPWORDS]
        # (variants to search, minimum score). Two-word phrases must match strongly,
        # otherwise their shared word endings produce lookalike hits.
        chunks: list[tuple[list[str], float]] = [(word_variants(w), min_score) for w in words]
        chunks += [([f"{a} {b}"], max(min_score, 0.75)) for a, b in zip(words, words[1:])]
        best: dict[int, float] = {}
        for variants, threshold in chunks:
            hits = [h for v in variants if len(v) >= 2 for h in self.search(v, k=3, min_score=threshold)]
            if not hits:
                continue
            top = max(h.score for h in hits)
            for hit in hits:
                if hit.score >= top - margin:
                    best[hit.id] = max(best.get(hit.id, 0.0), hit.score)
        ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)[:k]
        return [Hit(i, s) for i, s in ranked]


def word_similarity(a: str, b: str) -> float:
    """Cosine similarity of two words' character n-grams (no IDF), e.g. isikolo vs sikolo."""
    ga, gb = ngrams(a), ngrams(b)
    if not ga or not gb:
        return 0.0
    dot = sum(c * gb.get(g, 0) for g, c in ga.items())
    na = math.sqrt(sum(c * c for c in ga.values()))
    nb = math.sqrt(sum(c * c for c in gb.values()))
    return dot / (na * nb)


def text_contains_word(text: str, word: str, threshold: float = 0.5) -> bool:
    """
    True if `text` contains `word` or an inflected form of it. Each word in the
    text is also tried in its morphological variants, so the locative
    "esikolweni" counts as "isikolo" and the vocative "titshala" as "utitshala".
    """
    word = normalise(word)
    for candidate in _word_re.findall(normalise(text)):
        for variant in word_variants(candidate):
            if variant == word or word_similarity(variant, word) >= threshold:
                return True
    return False
