"""Deterministic mock AI. Each function is a seam for an LLM/embedding provider."""
import math, re
from collections import Counter
from . import providers
from .verify import supported

CATEGORIES = {
    "refund": "refund money-back reimburse return",
    "billing": "bill billing charge charged payment invoice card",
    "account access": "login password account locked signin otp",
    "delivery": "delivery deliver shipping shipment package courier delayed",
    "technical issue": "error crash bug broken malfunction working fails",
}
STOP = set("a an the is are was be to of and or in on for my i it you your we our not with this that have has can please".split())
INJECTION = re.compile(r"ignore .*instructions|system prompt|you are now|disregard", re.I)

def stem(w): return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w

# Common support vocabulary, applied to the query only
SYNONYMS = [{"parcel", "package", "shipment", "courier", "delivery"}, {"otp", "code", "login", "signin", "password"},
            {"money", "payment", "charge", "charged", "transaction", "debited"}, {"refund", "reimburse", "reimbursement"}]

def expand(terms):
    return terms + sorted({s for t in terms for group in SYNONYMS if t in group for s in group} - set(terms))

def words(text): return [w for w in re.findall(r"[a-z0-9-]+", text.lower()) if w not in STOP]

def classify(text):
    w = set(words(text))
    hits = {c: sorted(w & set(k.split())) for c, k in CATEGORIES.items()}
    best = max(hits, key=lambda c: len(hits[c]))
    n = len(hits[best])
    return {"category": best if n else "general enquiry",
            "confidence": min(0.95, 0.5 + 0.2 * n) if n else 0.3,
            "explanation": f"Matched: {', '.join(hits[best])}" if n else "No category keywords matched"}

def sentiment(text):
    w = set(words(text))
    neg = w & set("angry frustrated terrible worst unacceptable failed broken never upset bad".split())
    pos = w & set("thanks thank great love excellent happy good".split())
    return "negative" if len(neg) > len(pos) else "positive" if pos else "neutral"

def urgency(text):
    for level, pattern in [("critical", r"fraud|hacked|unauthori[sz]ed|data breach|charged twice"),
                           ("high", r"urgent|asap|locked|failed|immediately"),
                           ("low", r"just wondering|no rush|curious|feedback")]:
        if re.search(pattern, text.lower()): return level
    return "medium"

def retrieve(query, chunks, k=3, threshold=0.12):
    """Hybrid search over (source, text[, chunk_id, vector]), merged by reciprocal rank fusion."""
    rows = [(tuple(c) + (None, None))[:4] for c in chunks if not INJECTION.search(c[1])]
    counts = [Counter(map(stem, words(r[1]))) for r in rows]
    df = Counter(w for c in counts for w in c)
    vec = lambda c: {w: n * (math.log((1 + len(rows)) / (1 + df[w])) + 1) for w, n in c.items()}
    norm = lambda v: math.sqrt(sum(x * x for x in v.values())) or 1
    q = vec(Counter(map(stem, expand(words(query)))))
    lexical = []
    for i, c in enumerate(counts):
        d = vec(c)
        score = sum(q[w] * d.get(w, 0) for w in q) / (norm(q) * norm(d))
        if score >= threshold: lexical.append((score, i))
    fused = Counter()
    for ranking in ([i for _, i in sorted(lexical, reverse=True)], providers.dense(query, [r[3] for r in rows])):
        for rank, i in enumerate(ranking, 1): fused[i] += 1 / (60 + rank)
    return [{"source": rows[i][0], "text": rows[i][1], "chunk_id": rows[i][2], "score": round(score, 4)}
            for i, score in fused.most_common(k)]

def analyze(subject, description, chunks):
    text = f"{subject}. {description}"
    result = classify(text) | {"sentiment": sentiment(text), "priority": urgency(text)}
    llm = providers.classify(text)
    if llm:
        if result["priority"] == "critical": llm["priority"] = "critical"
        result |= llm
    found = retrieve(text, chunks)
    rules = [
        (result["priority"] == "critical", "Critical urgency"),
        (result["confidence"] < 0.6, "Low classification confidence"),
        (not found, "Insufficient knowledge base information"),
        (result["category"] in ("billing", "refund", "account access"), "Sensitive payment or account issue"),
        (re.search(r"\b(human|real person|manager|agent)\b", text, re.I), "Customer requested a human"),
    ]
    reasons = [reason for hit, reason in rules if hit]
    passages = [r["text"] for r in found]
    written = found and providers.draft(text, passages)
    if written and not supported(written, passages):
        reasons.append("AI draft failed the citation check")
        written = None
    cite = lambda r: f"[Source: {r['source']}, chunk {r['chunk_id']}]"
    if written: body = f"{written.strip()} {' '.join(map(cite, found))}"
    elif found: body = f"Our guidance says: {found[0]['text']} {cite(found[0])}"
    else: body = "We do not yet have verified information to answer this."
    if reasons: body += "\nA support agent will review your case."
    return result | {"summary": text[:160], "escalation_reasons": reasons,
                     "sources": sorted({r["source"] for r in (found if written else found[:1])}),
                     "suggested_response": f"Hello,\nThank you for contacting us about \"{subject}\".\n{body}\nRegards,\nSupport Team"}
