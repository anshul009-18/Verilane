"""Synthetic, hand-labelled cases. Not a held-out benchmark: do not tune rules against it."""
import pathlib, sys
root = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(root / "backend"))
from app import providers, services
from app.verify import supported

policy = [p for p in (root / "knowledge_base/sample_policy.txt").read_text().split("\n\n")[1:] if p.strip()]
docs = [("policy", p, None, v) for p, v in zip(policy, providers.embed(policy))]
print("Retrieval mode:", "hybrid" if docs[0][3] is not None else "keyword only")
# text | category | priority | policy section expected ('-' means abstain)
CASES = """My card payment failed|billing|high|Payments
I was charged twice for one order|billing|critical|Payments
There is an unfamiliar transaction on my statement|billing|critical|Payments
Please send me the invoice for March|billing|medium|-
Money left my bank but the order shows unpaid|billing|medium|Payments
My package delivery is delayed|delivery|medium|Delivery
The courier never arrived|delivery|medium|Delivery
Where is my parcel, it is urgent|delivery|high|Delivery
My account is locked|account access|high|Account
I cannot log in after changing my password|account access|medium|Account
Someone hacked my account|account access|critical|Account
The sign in code never reaches me|account access|medium|Account
I want a refund|refund|medium|Refunds
Please return my money for the damaged item|refund|medium|Refunds
How long do refunds take|refund|medium|Refunds
The app crashes with an error|technical issue|medium|-
My device is broken|technical issue|medium|-
The screen stays blank after the update|technical issue|medium|-
Just wondering what your opening hours are|general enquiry|low|-
Do you have a store in Pune|general enquiry|medium|-
Can you recommend a gift|general enquiry|medium|-
I have some feedback about your website|general enquiry|low|-"""
rows = [line.split("|") for line in CASES.splitlines()]
DRAFTS = [(policy[0].split(". ")[0] + ".", True),
          ("Refund requests are reviewed by a support agent within 3 business days.", True),
          ("Refund requests are reviewed by a support agent within 1 business day.", False),
          ("Your refund has been approved and sent.", False),
          ("The lock does not clear after 15 minutes.", False),
          ("After 15 minutes the lock is removed automatically.", True),
          ("We will give you a free replacement.", False)]

cat_ok = pri_ok = hits = answerable = abstained = 0
critical, pairs, misses = [], [], []
for text, category, priority, section in rows:
    got, level = services.classify(text)["category"], services.urgency(text)
    found = services.retrieve(text, docs)
    pairs.append((category, got)); cat_ok += got == category; pri_ok += level == priority
    if priority == "critical": critical.append(level == "critical")
    if section == "-": abstained += not found
    else:
        answerable += 1; hits += any(r["text"].startswith(section) for r in found)
    if got != category or level != priority: misses.append(f"- {text}: got {got} / {level}")
def f1(c):
    tp = sum(a == b == c for a, b in pairs); total = sum((a == c) + (b == c) for a, b in pairs)
    return 2 * tp / total if total else 0
labels = {a for a, _ in pairs}
report = f"""# Evaluation (mock rules, keyword retrieval, {len(rows)} tickets)
| Metric | Result |
|---|---|
| Category accuracy | {cat_ok}/{len(rows)} |
| Category macro F1 | {sum(map(f1, labels)) / len(labels):.2f} |
| Priority accuracy | {pri_ok}/{len(rows)} |
| Critical urgency recall | {sum(critical)}/{len(critical)} |
| Retrieval hit in top 3 | {hits}/{answerable} |
| Correct abstention | {abstained}/{len(rows) - answerable} |
| Citation check | {sum(supported(d, policy) == want for d, want in DRAFTS)}/{len(DRAFTS)} |

## Misclassified
""" + "\n".join(misses) + "\n"
(root / "evaluations/report.md").write_text(report); print(report)
