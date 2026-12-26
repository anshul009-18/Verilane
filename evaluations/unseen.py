"""Extra queries to check that retrieval changes generalise. Self-written, so still not independent."""
import pathlib, sys
root = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(root / "backend"))
from app import providers, services

policy = [p.strip() for p in (root / "knowledge_base/sample_policy.txt").read_text().split("\n\n")[1:] if p.strip()]
docs = [("policy", p, None, v) for p, v in zip(policy, providers.embed(policy))]
CASES = [("Money was debited but checkout did not finish", "Payments"), ("My transaction did not go through", "Payments"),
         ("The shipment has not reached me", "Delivery"), ("No update from the courier company", "Delivery"),
         ("I am not receiving the OTP", "Account"), ("The app will not let me sign in", "Account"),
         ("Can I get reimbursed for this", "Refunds"), ("I would like my cash back", "Refunds"),
         ("Do you sell gift cards", None), ("What is the dress code at your store", None),
         ("Is there a student discount", None), ("Are you hiring developers", None)]
hits = quiet = 0
for query, section in CASES:
    found = services.retrieve(query, docs)
    if section: hits += any(r["text"].startswith(section) for r in found)
    else: quiet += not found
print("Retrieval mode:", "hybrid" if docs[0][3] is not None else "keyword only")
print(f"Hit in top 3: {hits}/8\nCorrect abstention: {quiet}/4")
