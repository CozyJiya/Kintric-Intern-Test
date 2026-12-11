"""Find the guide sentences that best match a learner's question.

Deliberately simple and transparent: keyword overlap weighted by how rare a
word is in the guide (IDF), plus a small hand-made list of learner phrasings
("deadline", "exam", "cert") mapped to the words the guide actually uses.
With a 6-section guide this beats embeddings on explainability and needs no
extra install. See README "Design choices" for when I'd switch.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .guide import Section

# ---------------------------------------------------------------- text utils

STOPWORDS = set(
    """a an the and or but if of to in on at by for with from as is are was were be been
    being am do does did doing have has had i me my mine we our you your it its this that
    these those there here what which who whom how where why will would can could
    should shall may might must about into than then so too very just also any some all
    get got please tell know need want course let much many happen happens happened
    work works take taking use able allowed possible way go going still ever really
    find see make there's i'm""".split()
)

# Multi-word learner phrasings, rewritten before tokenising.
PHRASES = {
    r"\bhow many times\b": "attempts",
    r"\b(more|extra|additional) time\b": "extension",
    r"\bhow (long|soon) (until|before|till)\b": "when",
    r"\btopics\b|\bsyllabus\b|\bwhat will i learn\b|\bwhat does the course cover\b": "modules",
    r"\bnot working\b|\bwon't (play|load|work)\b|\bdoesn't (play|load|work)\b": "technical",
}

# Irregular forms and learner wording -> the word the guide uses.
ALIASES = {
    "quizzes": "quiz", "exam": "quiz", "exams": "quiz", "test": "quiz", "tests": "quiz",
    "cert": "certificate", "certification": "certificate", "diploma": "certificate",
    "enrol": "enrolment", "enroll": "enrolment", "enrolled": "enrolment",
    "enrollment": "enrolment", "enrolling": "enrolment",
    "resubmit": "resubmitted", "resubmission": "resubmitted",
    "tutor": "mentor", "teacher": "mentor", "instructor": "mentor",
    "attempts": "attempt", "tries": "attempt", "try": "attempt",
    "expiry": "expire", "expires": "expire", "expired": "expire", "valid": "expire",
    "extend": "extension", "extended": "extension",
    "check": "verify", "verified": "verify", "verification": "verify",
}

# A matched trigger adds these guide words to the query at lower weight.
EXPANSIONS = {
    "deadline": ["access", "week", "enrolment", "date"],
    "due": ["access", "week", "enrolment"],
    "when": ["arrive", "within", "every"],
    "soon": ["within", "arrive"], "quickly": ["within", "answer"], "fast": ["within"],
    "longer": ["extension"],
    "extension": ["request", "access"],
    "fail": ["attempt", "pass", "resubmitted", "better"],
    "retake": ["attempt"], "retry": ["attempt"], "redo": ["attempt"], "again": ["attempt"],
    "score": ["pass", "mark"], "grade": ["pass", "mark"], "percent": ["pass", "mark"],
    "assignment": ["project", "brief"], "capstone": ["project"], "essay": ["project", "brief"],
    "expire": ["certificate"],
    "employer": ["verify"], "linkedin": ["verify", "certificate"], "proof": ["verify"],
    "duration": ["week", "finish"], "long": ["week", "finish"], "hour": ["week"],
    "language": ["english", "taught"], "hindi": ["english", "taught"],
    "order": ["recommend", "first"], "sequence": ["order"], "start": ["first", "recommend"],
    "begin": ["first", "recommend"],
    "cover": ["module"], "learn": ["module"], "topic": ["module"],
    "contact": ["mentor", "forum", "help"], "question": ["mentor", "forum"],
    "support": ["help", "learner"], "stuck": ["mentor", "forum"],
    "live": ["office", "hour"], "call": ["office", "hour"], "session": ["office", "hour"],
    "video": ["technical", "support"], "technical": ["support", "help"],
    "bug": ["technical", "support"], "error": ["technical", "support"],
    "broken": ["technical", "support"], "login": ["technical", "support"],
    "reply": ["answer", "working", "day"], "respond": ["answer", "working", "day"],
    "email": ["certificate"], "receive": ["arrive"],
}

EXPANSION_WEIGHT = 0.6
CONTEXT_WEIGHT = 0.5  # words from the previous sentence ("The pass mark is 70%" <- "...quiz.")
TITLE_BONUS = 0.5


def _stem(word: str) -> str:
    """Tiny suffix stripper: enough for 'modules'/'module', 'weeks'/'week'."""
    if len(word) >= 6 and word.endswith("ing"):
        return word[:-3]
    if len(word) >= 5 and word.endswith("ed"):
        return word[:-2]
    if len(word) >= 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) >= 5 and re.search(r"(s|x|z|ch|sh)es$", word):
        return word[:-2]
    if len(word) >= 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def normalise(word: str) -> str:
    word = ALIASES.get(word, word)
    word = _stem(word)
    return ALIASES.get(word, word)


def tokens(text: str, rewrite_phrases: bool = False) -> list[str]:
    text = text.lower().replace("’", "'")
    if rewrite_phrases:
        for pattern, replacement in PHRASES.items():
            text = re.sub(pattern, replacement, text)
    raw = re.findall(r"\d+:\d+|\d+%|[a-z0-9']+", text)
    out = []
    for w in raw:
        w = w.strip("'")
        if w.endswith("'s"):
            w = w[:-2]
        if w and w not in STOPWORDS:
            out.append(normalise(w))
    return out


# -------------------------------------------------------------- out of scope

# Topics the brief names as NOT covered. We refuse these before any scoring
# or model call: a confident-sounding wrong answer about money or credit is
# the worst failure this product can have.
OUT_OF_SCOPE = [
    ("price", r"\b(price|pricing|costs?|fees?|pay|paid|payment|discounts?|expensive|cheap)\b"
              r"|\b(is|are) (it|the course|this) free\b|\bfor free\b|\bfree of charge\b"),
    ("refunds", r"\b(refunds?|refunded|money back|reimburse\w*)\b"),
    ("university credit", r"\b(university|college|academic|ects|degree)\b.*\bcredits?\b"
                          r"|\bcredits?\b.*\b(university|college|degree)\b|\baccredit\w*"
                          r"|\bcounts? towards? (a|my) degree\b"),
    ("mentors' names", r"\b(names?|who)\b.*\bmentors?\b|\bmentors?'?s? names?\b"),
]


def out_of_scope_topic(question: str) -> str | None:
    q = question.lower()
    for topic, pattern in OUT_OF_SCOPE:
        if re.search(pattern, q):
            return topic
    return None


# ------------------------------------------------------------------- scoring

@dataclass(frozen=True)
class Hit:
    score: float
    section: int
    sentence: str
    position: int  # order in the guide, so answers read naturally
    # Short or pronoun-led sentence ("The pass mark is 70%.", "It arrives...") that
    # matched partly via the previous sentence: show both, or it reads wrong.
    needs_previous: bool


@dataclass(frozen=True)
class Coverage:
    """How much of the question the guide's vocabulary can even talk about."""

    known_terms: list[str]
    unknown_terms: list[str]


class Retriever:
    def __init__(self, sections: list[Section]):
        self.sections = sections
        self.docs: list[tuple[Section, str, set[str], set[str]]] = []
        for s in sections:
            prev: set[str] = set()
            for sent in s.sentences:
                toks = set(tokens(sent))
                self.docs.append((s, sent, toks, prev - toks))
                prev = toks
        df = Counter(t for _, _, toks, _ in self.docs for t in toks)
        n = len(self.docs)
        self.idf = {t: math.log(1 + n / c) for t, c in df.items()}
        self.vocab = set(df)
        self._title_tokens = {s.number: set(tokens(s.title)) for s in sections}
        self._known_triggers = set(EXPANSIONS) | set(ALIASES.values())

    def _query_weights(self, question: str) -> dict[str, float]:
        weights = {t: 1.0 for t in tokens(question, rewrite_phrases=True)}
        for t in list(weights):
            for extra in EXPANSIONS.get(t, []):
                weights.setdefault(extra, EXPANSION_WEIGHT)
        return weights

    def coverage(self, question: str) -> Coverage:
        direct = list(dict.fromkeys(tokens(question, rewrite_phrases=True)))
        known = [t for t in direct if t in self.vocab or t in self._known_triggers]
        unknown = [t for t in direct if t not in known and not t.isdigit()]
        return Coverage(known, unknown)

    def search(self, question: str, k: int = 3) -> list[Hit]:
        q = self._query_weights(question)
        hits = []
        for pos, (section, sentence, toks, prev_toks) in enumerate(self.docs):
            own = sum(self.idf.get(t, 0) * w for t, w in q.items() if t in toks)
            ctx = CONTEXT_WEIGHT * sum(self.idf.get(t, 0) * w for t, w in q.items() if t in prev_toks)
            title = TITLE_BONUS * sum(
                self.idf.get(t, 1) * w for t, w in q.items() if t in self._title_tokens[section.number]
            )
            if own > 0:  # a sentence must match on its own words, not only via context
                dependent = len(sentence.split()) < 6 or re.match(r"^(It|This|They|These|That)\b", sentence)
                hits.append(Hit(round(own + ctx + title, 3), section.number, sentence, pos,
                                needs_previous=bool(ctx > 0 and dependent)))
        hits.sort(key=lambda h: (-h.score, h.position))
        return hits[:k]

    def matched_terms(self, question: str, position: int, with_previous: bool) -> set[str]:
        """Direct question words this sentence (optionally + previous) contains."""
        _, _, toks, prev = self.docs[position]
        pool = toks | (prev if with_previous else set())
        return {t for t in tokens(question, rewrite_phrases=True) if t in pool}

    def previous_sentence(self, hit: Hit) -> str | None:
        if hit.position == 0:
            return None
        section, sentence, _, _ = self.docs[hit.position - 1]
        return sentence if section.number == hit.section else None
