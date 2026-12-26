"""Deterministic support check: conservative word-level test, not semantic entailment."""
import re

COURTESY = re.compile(r"(thank you for (contacting us|reaching out)|(we are |we're )?sorry for (the|any) (trouble|inconvenience))[.!]?", re.I)
NEGATION = re.compile(r"\b(no|not|never|cannot|without)\b|n't\b", re.I)
FILLER = set("a an the is are was be to of and or in on for your you we our it this that will can may please if".split())

def tokens(text): return set(re.findall(r"[a-z0-9]+", text.lower())) - FILLER
def sentences(text): return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

def supported(draft, passages):
    evidence = [s for p in passages for s in sentences(p)]
    def backed(claim):
        words = tokens(claim)
        for source in evidence:
            known = tokens(source)
            if (words and len(words & known) / len(words) >= 0.7
                    and all(w in known for w in words if w.isdigit())
                    and bool(NEGATION.search(claim)) == bool(NEGATION.search(source))):
                return True
        return False
    claims = [s for s in sentences(draft) if not COURTESY.fullmatch(s)]
    return bool(claims) and all(backed(c) for c in claims)
