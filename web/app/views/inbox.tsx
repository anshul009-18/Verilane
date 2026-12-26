"use client";
import { useEffect, useState } from "react";
import { CATEGORIES, Empty, fields, Head, Loading, Member, PRIORITIES, Ticket, useApp, useLoad, when } from "../lib";

function gates(t: Ticket) {
  return [
    ["Triage", `${t.category}, ${t.priority}`, "ok"],
    ["Evidence", t.sources.length ? "Policy cited" : "None found", t.sources.length ? "ok" : "warn"],
    ["Risk check", t.escalation_reasons.length ? "Needs a person" : "Clear", t.escalation_reasons.length ? "warn" : "ok"],
    ["Human approval", t.approved ? "Approved" : "Waiting", t.approved ? "ok" : ""],
    ["Resolution", t.status === "resolved" ? "Closed" : "Not closed", t.status === "resolved" ? "ok" : ""]];
}
const Trail = ({ t }: { t: Ticket }) => <ol className="trail" aria-label="Trust trail">{gates(t).map(([n, v, s]) => <li key={n} className={s}><b>{n}</b><span>{v}</span></li>)}</ol>;
const Mini = ({ t }: { t: Ticket }) => <span className="mini" role="img" aria-label={gates(t).map(([n, v]) => `${n}: ${v}`).join("; ")}>{gates(t).map(([n, v, s]) => <i key={n} className={s} title={`${n}: ${v}`} />)}</span>;

export default function Inbox({ selected }: { selected: number | "new" | null }) {
  const { api, act, me } = useApp();
  const [filter, setFilter] = useState({ q: "", status: "", priority: "", category: "", assignee: "", sort: "newest" });
  const [page, setPage] = useState(0);
  const [picked, setPicked] = useState<number[]>([]);
  const params = new URLSearchParams({ limit: "25", offset: String(page * 25) });
  Object.entries(filter).forEach(([k, v]) => v && params.set(k, v));
  const [rows, reload] = useLoad<Ticket[]>(`/tickets?${params}`);
  const [team] = useLoad<Member[]>("/users");
  const set = (k: string, v: string) => { setFilter({ ...filter, [k]: v }); setPage(0); setPicked([]); };
  useEffect(() => setPicked([]), [page]);
  const bulk = async (change: object) => {
    if (await act(() => api("/tickets/bulk", "POST", { ids: picked, ...change }), `Updated ${picked.length} tickets`)) { setPicked([]); reload(); }
  };
  const select = (name: string, label: string, options: [string, string][]) =>
    <select aria-label={label} value={filter[name as keyof typeof filter]} onChange={e => set(name, e.target.value)}>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>;

  return <>
    <Head title="Inbox"><a className="button primary" href="#inbox/new">New ticket</a></Head>
    <div className={`inbox${selected ? " picked" : ""}`}>
      <section className="list card" aria-label="Tickets">
        <input aria-label="Search tickets" placeholder="Search tickets" value={filter.q} onChange={e => set("q", e.target.value)} />
        <div className="filters">
          {select("status", "Status", [["", "All statuses"], ["open", "Open"], ["escalated", "Escalated"], ["resolved", "Resolved"]])}
          {select("priority", "Priority", [["", "All priorities"], ...PRIORITIES.map(p => [p, p] as [string, string])])}
          {select("category", "Category", [["", "All categories"], ...CATEGORIES.map(p => [p, p] as [string, string])])}
          {select("assignee", "Assignee", [["", "Anyone"], [String(me.id), "Assigned to me"], ["0", "Unassigned"]])}
          {select("sort", "Sort", [["newest", "Newest first"], ["oldest", "Oldest first"], ["priority", "By priority"]])}
        </div>
        {picked.length > 0 && <div className="bulk"><b>{picked.length} selected</b>
          <select aria-label="Set priority" value="" onChange={e => bulk({ priority: e.target.value })}><option value="" disabled>Set priority</option>{PRIORITIES.map(p => <option key={p}>{p}</option>)}</select>
          <select aria-label="Assign to" value="" onChange={e => bulk({ assignee_id: Number(e.target.value) })}><option value="" disabled>Assign to</option><option value="0">Nobody</option>{team?.map(m => <option key={m.id} value={m.id}>{m.name || m.email}</option>)}</select></div>}
        {!rows ? <Loading /> : !rows.length ? <Empty title="No tickets match"><p>Change the filters or create a ticket.</p></Empty> :
          <ul className="rows">{rows.map(t => <li key={t.id} className={t.priority}>
            <input type="checkbox" aria-label={`Select ticket ${t.id}`} checked={picked.includes(t.id)} onChange={e => setPicked(e.target.checked ? [...picked, t.id] : picked.filter(i => i !== t.id))} />
            <a href={`#inbox/${t.id}`} aria-current={t.id === selected ? "true" : undefined}><b>{t.subject}</b>
              <small>#{t.id} · {t.customer_name} · {t.priority}, {t.status}{t.overdue && t.status !== "resolved" && <em> · past due</em>}</small>
              <Mini t={t} /></a></li>)}</ul>}
        <div className="pager"><button disabled={!page} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page + 1}</span><button disabled={(rows?.length ?? 0) < 25} onClick={() => setPage(page + 1)}>Next</button></div>
      </section>
      <div className="detail">
        {selected && <a className="back" href="#inbox">Back to all tickets</a>}
        {selected === "new" ? <NewTicket done={reload} /> : selected ? <Detail key={selected} id={selected} team={team ?? []} changed={reload} />
          : <Empty title="Follow a reply from question to proof"><p>Pick a ticket. The five stops show what was checked and what still needs you.</p></Empty>}
      </div>
    </div>
  </>;
}

function NewTicket({ done }: { done: () => void }) {
  const { api, act } = useApp();
  const [busy, setBusy] = useState(false);
  return <form className="card" onSubmit={async e => { const body = fields(e); setBusy(true);
    await act(async () => { const t = await api<Ticket>("/tickets", "POST", body); done(); location.hash = `inbox/${t.id}`; }, "Ticket created"); setBusy(false); }}>
    <h2>New ticket</h2>
    <label>Customer name<input name="customer_name" required maxLength={100} /></label>
    <label>Customer email<input name="customer_email" type="email" required maxLength={200} /></label>
    <label>Subject<input name="subject" required minLength={3} maxLength={200} /></label>
    <label>Description<textarea name="description" rows={6} required minLength={10} maxLength={5000} /></label>
    <div className="actions"><a className="button" href="#inbox">Cancel</a><button className="primary" disabled={busy}>Create ticket</button></div>
  </form>;
}

type Proof = { claims: { text: string; status: string; source: string | null }[]; supported: number; checkable: number;
  conflicts: { a: string; a_source: string; b: string; b_source: string }[]; missing: string[]; blockers: string[]; decision: string; action: string | null };

function Detail({ id, team, changed }: { id: number; team: Member[]; changed: () => void }) {
  const { api, act, me, confirm } = useApp();
  const [t, reload] = useLoad<Ticket>(`/tickets/${id}`);
  const [proof, reproof] = useLoad<Proof>(`/tickets/${id}/proof`);
  const [shown, setShown] = useState<Ticket | null>(null);
  const [draft, setDraft] = useState("");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  // Keep the last ticket on screen while reloading, and keep unsaved reply text
  useEffect(() => { if (!t) return; setDraft(d => !shown || d === shown.suggested_response ? t.suggested_response : d); setShown(t); }, [t]);
  if (!shown) return <Loading />;
  const s = shown, dirty = draft !== s.suggested_response;
  const run = async (work: () => Promise<unknown>, done: string) => {
    setBusy(true);
    const ok = await act(work, done);
    if (ok) { const next = await api<Ticket>(`/tickets/${id}`); setShown(next); setDraft(next.suggested_response); reproof(); changed(); }
    setBusy(false); return ok;
  };
  const put = (body: object, done: string) => run(() => api(`/tickets/${id}`, "PUT", body), done);

  return <article className="card">
    {editing ? <form onSubmit={async e => { if (await put(fields(e), "Ticket updated")) setEditing(false); }}>
      <label>Subject<input name="subject" defaultValue={s.subject} required minLength={3} maxLength={200} /></label>
      <label>Description<textarea name="description" rows={5} defaultValue={s.description} required minLength={10} maxLength={5000} /></label>
      <div className="actions"><button type="button" onClick={() => setEditing(false)}>Cancel</button><button className="primary">Save ticket</button></div>
    </form> : <>
      <h2>{s.subject}</h2>
      <p className="muted">{s.customer_name} ({s.customer_email}), opened {when(s.created_at)}. {s.status === "resolved" ? "" : s.overdue ? <b className="late">Past due since {when(s.due_at)}</b> : `Due ${when(s.due_at)}`}</p>
      <p className="quote">{s.description}</p></>}
    <Trail t={s} />
    <div className="filters">
      <label>Assignee<select value={s.assignee_id ?? 0} disabled={busy} onChange={e => put({ assignee_id: Number(e.target.value) }, "Assignee updated")}><option value={0}>Unassigned</option>{team.map(m => <option key={m.id} value={m.id}>{m.name || m.email}</option>)}</select></label>
      <label>Priority<select value={s.priority} disabled={busy} onChange={e => put({ priority: e.target.value }, "Priority updated")}>{PRIORITIES.map(p => <option key={p}>{p}</option>)}</select></label>
      <label>Add a tag<input maxLength={30} placeholder="Type, then press Enter" onKeyDown={async e => {
        const box = e.currentTarget, tag = box.value.trim();
        if (e.key === "Enter" && tag) { e.preventDefault(); if (await put({ tags: [...new Set([...s.tags, tag])] }, "Tag added")) box.value = ""; } }} /></label>
    </div>
    {s.tags.length > 0 && <p>{s.tags.map(g => <button key={g} className="tag" aria-label={`Remove tag ${g}`} onClick={() => put({ tags: s.tags.filter(x => x !== g) }, "Tag removed")}>{g} ×</button>)}</p>}

    {proof && <div className={`proof${proof.blockers.length ? " blocked" : ""}`}>
      <h3>{proof.decision}</h3>
      {proof.action && <p><b>{proof.action}</b></p>}
      <p>Evidence coverage: {proof.supported} of {proof.checkable} claims supported</p>
      <ul>{proof.claims.filter(c => c.status !== "process").map((c, i) => <li key={i} className={c.status}>{c.text}<small>{c.source ?? "No supporting policy"}</small></li>)}</ul>
      {proof.conflicts.map((c, i) => <p key={i} className="late">Conflict: “{c.a}” ({c.a_source}) against “{c.b}” ({c.b_source})</p>)}
      {proof.blockers.map(b => <p key={b} className="late">{b}</p>)}
      {proof.missing.length > 0 && <p>Missing: {proof.missing.join(", ")}</p>}
    </div>}
    <label>Reply draft<textarea rows={10} value={draft} onChange={e => setDraft(e.target.value)} /></label>
    <div className="actions">
      <button disabled={busy || !dirty || !draft.trim()} onClick={() => put({ suggested_response: draft }, "Draft saved")}>Save draft</button>
      <button className="primary" disabled={busy || dirty || s.approved || !proof || !!proof.blockers.length} onClick={() => run(() => api(`/tickets/${id}/approve`, "POST"), "Reply approved")}>{s.approved ? "Approved" : "Approve reply"}</button>
      <button disabled={busy || dirty || !s.approved || s.status === "resolved"} onClick={() => put({ status: "resolved" }, "Ticket resolved")}>Resolve ticket</button>
      {s.status === "resolved" && <button disabled={busy} onClick={() => put({ status: "open" }, "Ticket reopened")}>Reopen</button>}
      <button onClick={() => setEditing(true)}>Edit ticket</button>
      {me.role === "admin" && <button className="danger" onClick={async () => {
        if (await confirm(`Delete ticket #${id}? This cannot be undone.`, "Delete ticket") && await act(() => api(`/tickets/${id}?confirm=true`, "DELETE"), "Ticket deleted")) { changed(); location.hash = "inbox"; } }}>Delete</button>}
    </div>
    <p className="muted">Save, approve, then resolve. Nothing is sent to the customer.</p>

    <h3>Internal notes</h3>
    {s.notes?.map(n => <p key={n.id} className="note">{n.body}<small>{n.author}, {when(n.at)}</small></p>)}
    <form onSubmit={async e => { const form = e.currentTarget, body = fields(e); if (await run(() => api(`/tickets/${id}/notes`, "POST", body), "Note added")) form.reset(); }}>
      <textarea name="body" aria-label="New note" rows={2} placeholder="Only your team sees this" required maxLength={2000} /><button>Add note</button></form>

    <details><summary>AI analysis and history</summary>
      <p>{s.category}, {s.priority} priority, {s.sentiment} sentiment</p>
      <p><b>Escalation:</b> {s.escalation_reasons.join(", ") || "Not escalated"}</p>
      <p><b>Sources:</b> {s.sources.join(", ") || "None"}</p>
      <ul className="feed">{s.history?.map((h, i) => <li key={i}><span>{h.action}</span><time>{when(h.at)}</time></li>)}</ul></details>
  </article>;
}
