"""Claim-level proof plus a rule-based critic. Deterministic word checks, not a second LLM and not semantic entailment."""
import re
from .services import retrieve
from .verify import COURTESY, NEGATION, sentences, supported, tokens

PROCESS = re.compile(r"support agent will review|do not yet have verified information", re.I)
BOILER = re.compile(r"^(hello|regards|support team|thank you for contacting us)", re.I)
PROMISE = re.compile(r"\b(we will|we'll|we have|has been|have been)\b.*\b(refund|replace|compensat|credit|approv|issued|sent)", re.I)

def claims_of(draft):
    text = re.sub(r"\[Source:[^\]]*\]", "", draft).replace("Our guidance says:", "")
    found = [re.sub(r"^[A-Z][A-Za-z ]+:\s*", "", s) for s in sentences(text)]
    return [s for s in found if s and not BOILER.match(s) and not COURTESY.fullmatch(s)]

def conflicts_in(relevant, chunks):
    """Near-identical sentences from different chunks that differ in a number or a negation."""
    found, seen = [], set()
    for a in relevant:
        for source, text, cid, *_ in chunks:
            if cid == a["chunk_id"]: continue
            for x in sentences(a["text"]):
                for y in sentences(text):
                    p, q = tokens(x), tokens(y)
                    np, nq = {w for w in p if w.isdigit()}, {w for w in q if w.isdigit()}
                    same = len((p - np) & (q - nq)) / max(1, len((p - np) | (q - nq)))
                    key = frozenset((x, y))
                    if same >= 0.7 and key not in seen and (np != nq or bool(NEGATION.search(x)) != bool(NEGATION.search(y))):
                        seen.add(key)
                        found.append({"a": x, "a_source": f"{a['source']}, chunk {a['chunk_id']}", "b": y, "b_source": f"{source}, chunk {cid}"})
    return found

def assess(subject, description, category, priority, draft, chunks):
    ticket = f"{subject}. {description}"
    relevant = retrieve(ticket, chunks)
    claims = []
    for claim in claims_of(draft):
        if PROCESS.search(claim):
            claims.append({"text": claim, "status": "process", "source": None}); continue
        hit = next((c for c in chunks if supported(claim, [c[1]])), None)
        claims.append({"text": claim, "status": "supported" if hit else "unsupported", "source": f"{hit[0]}, chunk {hit[2]}" if hit else None})
    conflicts = conflicts_in(retrieve(ticket, chunks, k=5, threshold=0.02), chunks)
    money = category in ("billing", "refund")
    missing = []
    if money and not re.search(r"\b(txn|transaction|utr|reference)\W*(id|no|number)?\W*[A-Z0-9]*\d{4,}", ticket, re.I):
        missing += ["Transaction reference", "Payment gateway confirmation"]
    if category in ("delivery", "refund") and not re.search(r"order\W*(id|no|number)?\W*\d{3,}", ticket, re.I):
        missing.append("Order number")
    promises = [c["text"] for c in claims if c["status"] == "unsupported" and PROMISE.search(c["text"])]
    blockers = (["Policies contradict each other"] if conflicts else []) + [f"Unsupported promise: {p}" for p in promises]
    warnings = [f"No policy supports: {c['text']}" for c in claims if c["status"] == "unsupported" and c["text"] not in promises]
    if not relevant: warnings.append("No relevant policy found")
    if blockers or money or priority == "critical" or not relevant: decision = "Escalate for verification"
    elif missing: decision = "Request more information"
    else: decision = "Ready for human approval"
    checkable = [c for c in claims if c["status"] != "process"]
    return {"claims": claims, "supported": sum(c["status"] == "supported" for c in checkable), "checkable": len(checkable),
            "conflicts": conflicts, "missing": missing, "blockers": blockers, "warnings": warnings, "decision": decision,
            "action": "Do not issue a refund until the payment is verified." if money else None}
