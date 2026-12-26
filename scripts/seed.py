"""Loads SYNTHETIC demo tickets into a running server."""
import getpass
import httpx
login = {"email": input("Email: "), "password": getpass.getpass()}
r = httpx.post("http://127.0.0.1:8000/api/auth/login", json=login)
r.raise_for_status()
auth = {"Authorization": "Bearer " + r.json()["token"]}
for subject, text in [("Payment failure", "My card payment failed twice today."),
    ("Delayed delivery", "My package delivery is delayed by a week."),
    ("Login issue", "My account is locked and the password reset fails."),
    ("Refund request", "I would like a refund for my last order."),
    ("Product malfunction", "The device is broken and shows an error."),
    ("General enquiry", "Just wondering what your opening hours are.")]:
    httpx.post("http://127.0.0.1:8000/api/tickets", headers=auth, json={"customer_name": "Synthetic User",
        "customer_email": "demo@example.com", "subject": "[SYNTHETIC] " + subject, "description": text}).raise_for_status()
