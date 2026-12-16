"""Die "neus" van die radar: besluit of 'n item interessant is en gee dit 'n telling.

Telling = beste onderwerp-treffer
        + 1 per ekstra sleutelwoord binne daardie onderwerp (maks +3)
        + 1 per ekstra onderwerp (maks +3)
        + versterkers ("handtekening", "brief", "NGC" ...; maks +8)
        + 1 as 'n ou jaartal (1600-1910) voorkom
        + strafpunte ("replika", "reproduction", "paperback" ...)

Sleutelwoorde word geskryf as "woord" of "woord = punte". 'n Sterretjie is 'n
wildkaart: "zar shilling*" vang "ZAR shillings". Woorde met meer as een deel mag tot
twee ander woorde tussen-in hê: "zar penny" vang ook "ZAR proof penny".
Afrikaans/Nederlands: "ij" en "y" word as dieselfde gesien (Bijbel = Bybel) en
klemtone word weggelaat (seël = seel).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

YEAR_RE = re.compile(r"(?<![0-9])(1[6-8][0-9]{2}|190[0-9]|1910)(?![0-9])")
MAX_GAP_WORDS = 2


def normalise(text: str, keep_star: bool = False) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("ij", "y").replace("’", "'")
    allowed = r"[^a-z0-9*]+" if keep_star else r"[^a-z0-9]+"
    text = re.sub(allowed, " ", text)
    return " ".join(text.split())


def parse_entry(entry: str, default_points: int) -> tuple[str, int]:
    """"woord = 5" -> ("woord", 5). "woord" -> ("woord", default_points)."""
    entry = str(entry).strip()
    points = default_points
    m = re.match(r"^(.*?)\s*=\s*(-?\d+)\s*$", entry)
    if m:
        entry, points = m.group(1).strip(), int(m.group(2))
    return entry, points


def compile_term(term: str, allow_gaps: bool = True) -> re.Pattern | None:
    norm = normalise(term, keep_star=True)
    tokens = [t for t in norm.split(" ") if t and t != "*"]
    if not tokens:
        return None
    parts = [re.escape(t).replace(r"\*", "[a-z0-9]*") for t in tokens]
    gaps_ok = allow_gaps and len(tokens) > 1 and all(len(t.replace("*", "")) >= 2 for t in tokens)
    joiner = r"(?: [a-z0-9]+){0,%d} " % MAX_GAP_WORDS if gaps_ok else " "
    return re.compile(r"(?<![a-z0-9])" + joiner.join(parts) + r"(?![a-z0-9])")


@dataclass
class Term:
    label: str
    points: int
    pattern: re.Pattern


@dataclass
class Topic:
    id: str
    naam: str
    terms: list[Term]
    excludes: list[re.Pattern]


@dataclass
class Result:
    telling: int
    onderwerpe: list[str] = field(default_factory=list)
    onderwerp_ids: list[str] = field(default_factory=list)
    terme: list[str] = field(default_factory=list)


def _terms(entries, default_points: int, allow_gaps: bool = True) -> list[Term]:
    out = []
    for entry in entries or []:
        label, points = parse_entry(entry, default_points)
        pattern = compile_term(label, allow_gaps=allow_gaps)
        if pattern is not None:
            out.append(Term(label=label, points=points, pattern=pattern))
    return out


class Matcher:
    def __init__(self, soeklys: dict):
        self.minimum = int(soeklys.get("minimum_telling", 4))
        self.topics: list[Topic] = []
        for t in soeklys.get("onderwerpe", []):
            if not t.get("aktief", True):
                continue
            excludes = [p for p in (compile_term(x, allow_gaps=False) for x in t.get("uitsluit", [])) if p]
            self.topics.append(
                Topic(
                    id=t.get("id", ""),
                    naam=t.get("naam", t.get("id", "")),
                    terms=_terms(t.get("sleutelwoorde", []), int(t.get("punte", 3))),
                    excludes=excludes,
                )
            )
        self.boosters = _terms(soeklys.get("versterkers", []), 2)
        self.penalties = _terms(soeklys.get("strafwoorde", []), -4, allow_gaps=False)
        self.never = [p for p in (compile_term(x, allow_gaps=False) for x in soeklys.get("nooit", [])) if p]
        self.booster_cap = int(soeklys.get("versterker_maksimum", 8))

    def score(self, *texts: str) -> Result | None:
        text = normalise(" ".join(t for t in texts if t))
        if not text:
            return None
        if any(p.search(text) for p in self.never):
            return None

        topic_hits = []  # (best_points, topic, [labels])
        for topic in self.topics:
            if any(p.search(text) for p in topic.excludes):
                continue
            hits = [term for term in topic.terms if term.pattern.search(text)]
            if not hits:
                continue
            hits.sort(key=lambda h: h.points, reverse=True)
            topic_score = hits[0].points + min(len(hits) - 1, 3)
            topic_hits.append((topic_score, topic, [h.label for h in hits]))

        if not topic_hits:
            return None

        topic_hits.sort(key=lambda th: th[0], reverse=True)
        total = topic_hits[0][0] + min(len(topic_hits) - 1, 3)
        labels: list[str] = []
        for _, _, lbls in topic_hits:
            labels.extend(lbls)

        boost = 0
        for term in self.boosters:
            if term.pattern.search(text):
                boost += term.points
                labels.append(term.label)
        total += min(boost, self.booster_cap)

        if YEAR_RE.search(text):
            total += 1

        for term in self.penalties:
            if term.pattern.search(text):
                total += term.points
                labels.append(f"−{term.label}")

        if total < self.minimum:
            return None
        seen = set()
        uniq = [x for x in labels if not (x in seen or seen.add(x))]
        return Result(
            telling=total,
            onderwerpe=[t.naam for _, t, _ in topic_hits],
            onderwerp_ids=[t.id for _, t, _ in topic_hits],
            terme=uniq,
        )
