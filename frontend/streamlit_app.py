import os
import httpx, pandas as pd, streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000") + "/api"
BADGE = {"open": "🔵", "escalated": "🟠", "resolved": "🟢"}
st.set_page_config(page_title="Verilane", layout="wide")
st.logo("web/public/logo.png", size="large")

def call(method, path, **kw):
    try:
        r = httpx.request(method, API + path, timeout=90, headers={"Authorization": f"Bearer {st.session_state.get('token', '')}"}, **kw)
        r.raise_for_status()
        return r.json() if r.content else True
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401 and st.session_state.pop("token", None): st.rerun()
        st.error(f"Request rejected: {e.response.json().get('detail')}")
    except httpx.HTTPError: st.error("Cannot reach the API. Start the backend and reload.")
    st.stop()

def tickets(**params): return call("GET", "/tickets", params=params)

def all_tickets(**params):
    rows = []
    while True:
        batch = tickets(limit=500, offset=len(rows), **params)
        rows += batch
        if len(batch) < 500: return rows

def table(rows):
    if not rows: return st.info("No tickets yet. Add one from Create ticket.")
    df = pd.DataFrame(rows)
    df["status"] = df.status.map(lambda s: f"{BADGE[s]} {s}")
    st.dataframe(df[["id", "subject", "customer_name", "category", "priority", "sentiment", "status", "created_at"]],
                 hide_index=True)

def pick(rows):
    by_id = {t["id"]: t for t in rows}
    return by_id[st.selectbox("Ticket", by_id, format_func=lambda i: f"#{i} {by_id[i]['subject']}")]

def review(t):
    if t["escalation_reasons"]: st.warning("Escalated: " + "; ".join(t["escalation_reasons"]))
    st.write(t["description"])
    st.caption(f"Sources: {', '.join(t['sources']) or 'none'}. Response {'approved' if t['approved'] else 'not approved'}.")
    text = st.text_area("Suggested response", t["suggested_response"], height=180, key=f"r{t['id']}")
    states, levels = list(BADGE), ["critical", "high", "medium", "low"]
    status = st.selectbox("Status", states, states.index(t["status"]), key=f"s{t['id']}")
    priority = st.selectbox("Priority", levels, levels.index(t["priority"]), key=f"p{t['id']}")
    save, approve = st.columns(2)
    changes = {"status": status, "priority": priority, "suggested_response": text}
    if save.button("Save changes"):
        call("PUT", f"/tickets/{t['id']}", json=changes); st.rerun()
    if approve.button("Save and approve response", type="primary"):
        call("PUT", f"/tickets/{t['id']}", json={"priority": priority, "suggested_response": text})
        call("POST", f"/tickets/{t['id']}/approve"); call("PUT", f"/tickets/{t['id']}", json={"status": status}); st.rerun()

if "token" not in st.session_state:
    st.title("Sign in to Verilane")
    with st.form("login"):
        creds = {"email": st.text_input("Username"), "password": st.text_input("Password", type="password")}
        if st.form_submit_button("Sign in"):
            st.session_state.token = None
            st.session_state.token = call("POST", "/auth/login", json=creds)["token"]
            st.rerun()
    st.stop()
me = call("GET", "/auth/me")
admin = me["role"] == "admin"
if st.sidebar.button("Sign out"):
    call("POST", "/auth/logout"); st.session_state.clear(); st.rerun()
page = st.sidebar.radio("Verilane", (["Team and audit"] if admin else []) + ["Overview", "All tickets", "Create ticket", "AI analysis",
                        "Knowledge base", "Human review", "Analytics", "Settings"], index=1 if admin else 0)
st.title(page)

if page == "Team and audit":
    with st.form("user", clear_on_submit=True):
        new = {"email": st.text_input("New user email"), "password": st.text_input("Password (12+ characters)", type="password"),
               "role": st.selectbox("Role", ["agent", "admin"])}
        if st.form_submit_button("Add user"):
            call("POST", "/users", json=new); st.success("User added")
    st.dataframe(call("GET", "/users"), hide_index=True)
    st.subheader("Audit log"); st.dataframe(call("GET", "/audit"), hide_index=True)
elif page == "Overview":
    a = call("GET", "/analytics/overview")
    for c, k in zip(st.columns(4), ["total", "open", "escalated", "resolved"]): c.metric(k.title(), a[k])
    table(tickets(limit=10))
elif page == "All tickets":
    a, b, c = st.columns(3)
    params = {"q": a.text_input("Search")}
    if s := b.selectbox("Filter by status", ["all", *BADGE]) :
        if s != "all": params["status"] = s
    p = c.selectbox("Filter by priority", ["all", "critical", "high", "medium", "low"])
    if p != "all": params["priority"] = p
    number = st.number_input("Page (50 tickets each)", min_value=1, step=1)
    rows = tickets(limit=50, offset=(number - 1) * 50, **params)
    table(rows)
    if rows:
        t = pick(rows)
        review(t)
        with st.expander("History"): st.table(call("GET", f"/tickets/{t['id']}")["history"])
        sure = st.checkbox("I want to permanently delete this ticket", key=f"d{t['id']}")
        if st.button("Delete ticket", disabled=not (sure and admin)):
            call("DELETE", f"/tickets/{t['id']}", params={"confirm": True}); st.rerun()
elif page in ("Create ticket", "AI analysis"):
    create = page == "Create ticket"
    with st.form("f"):
        body = {}
        if create: body = {"customer_name": st.text_input("Customer name"), "customer_email": st.text_input("Customer email")}
        body |= {"subject": st.text_input("Subject"), "description": st.text_area("Description")}
        sent = st.form_submit_button("Create ticket" if create else "Analyse")
    if sent:
        with st.spinner("Analysing"):
            result = call("POST", "/tickets" if create else "/ai/analyze", json=body)
        if create: st.success(f"Ticket #{result['id']} created as {result['status']}")
        st.json(result)
elif page == "Knowledge base":
    f = st.file_uploader("Add a policy document (TXT or PDF, up to 1 MB)", type=["txt", "pdf"])
    if f and st.button("Upload document", disabled=not admin):
        call("POST", "/knowledge/upload", files={"file": (f.name, f.getvalue())}); st.success("Uploaded")
    docs = call("GET", "/knowledge")
    if docs: st.dataframe(docs, hide_index=True)
    else: st.info("No documents yet. Upload a policy to ground replies.")
    if docs and admin:
        gone = st.selectbox("Remove a document", docs, format_func=lambda d: f"{d['id']}: {d['name']}")
        if st.button("Delete document"):
            call("DELETE", f"/knowledge/{gone['id']}"); st.rerun()
    if q := st.text_input("Search the knowledge base"):
        hits = call("POST", "/knowledge/search", params={"query": q})
        for h in hits: st.markdown(f"**{h['source']}** ({h['score']})"); st.text(h["text"])
        if not hits: st.info("No relevant passage found.")
elif page == "Human review":
    rows = all_tickets(status="escalated")
    if rows: review(pick(rows))
    else: st.info("Nothing is waiting for review.")
elif page == "Analytics":
    rows = all_tickets()
    if not rows: st.info("No data yet. Create a ticket first.")
    else:
        df = pd.DataFrame(rows)
        df = df[df.category.isin(st.multiselect("Categories", sorted(df.category.unique()), sorted(df.category.unique())))]
        for col, label in [("category", "Category"), ("priority", "Urgency"), ("sentiment", "Sentiment")]:
            st.subheader(label); st.bar_chart(df[col].value_counts())
        hours = call("GET", "/analytics/overview")["avg_resolution_hours"]
        st.metric("Average resolution time, all tickets", "n/a" if hours is None else f"{hours:.1f} h")
else:
    st.json(call("GET", "/health"))
    st.write("Set LLM_API_KEY, LLM_MODEL, LLM_BASE_URL and EMBEDDINGS=1 on the backend, then restart it.")
