"use client";
import { useEffect, useState } from "react";
import { Password } from "../auth";
import { Empty, fields, Head, Loading, Member, Ticket, useApp, useLoad, when } from "../lib";

type Customer = { id: number; name: string; email: string; tickets: number; last_at: string | null };

export function Customers() {
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState<Customer | null>(null);
  const [rows] = useLoad<Customer[]>(`/customers?q=${encodeURIComponent(q)}`);
  const [tickets] = useLoad<Ticket[]>(picked ? `/tickets?customer=${picked.id}` : null);
  return <>
    <Head title="Customers" />
    <input className="search" aria-label="Search customers" placeholder="Search by name or email" value={q} onChange={e => setQ(e.target.value)} />
    {picked && <section className="card"><h2>{picked.name}</h2><p className="muted">{picked.email}</p>
      {!tickets ? <Loading /> : <ul className="feed">{tickets.map(t => <li key={t.id}><a href={`#inbox/${t.id}`}>#{t.id} {t.subject}</a><span>{t.priority}, {t.status}</span><time>{when(t.created_at)}</time></li>)}</ul>}
      <button onClick={() => setPicked(null)}>Close</button></section>}
    {!rows ? <Loading /> : !rows.length ? <Empty title="No customers found"><p>Customers appear when you create tickets for them.</p></Empty> :
      <div className="card scroll"><table><thead><tr><th>Name</th><th>Email</th><th>Tickets</th><th>Latest</th></tr></thead>
        <tbody>{rows.map(c => <tr key={c.id}><td><button className="link" onClick={() => { setPicked(c); scrollTo(0, 0); }}>{c.name}</button></td><td>{c.email}</td><td>{c.tickets}</td><td>{c.last_at ? when(c.last_at) : ""}</td></tr>)}</tbody></table></div>}
  </>;
}

type Doc = { id: number; name: string; chunks: number; added: string | null };

export function Knowledge() {
  const { api, act, me, token, confirm } = useApp();
  const [docs, reload] = useLoad<Doc[]>("/knowledge");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [doc] = useLoad<{ name: string; passages: { id: number; text: string }[] }>(open ? `/knowledge/${open}` : null);
  const [busy, setBusy] = useState(false);
  const upload = async (file: File) => {
    setBusy(true);
    await act(async () => {
      const body = new FormData(); body.set("file", file);
      const res = await fetch("/api/knowledge/upload", { method: "POST", body, headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? "Upload failed");
    }, `${file.name} uploaded`);
    setBusy(false); reload();
  };
  const shown = docs?.filter(d => d.name.toLowerCase().includes(q.toLowerCase()));
  return <>
    <Head title="Knowledge base">{me.role === "admin" && <label className="button primary file">{busy ? "Uploading…" : "Upload document"}
      <input type="file" accept=".txt,.pdf,.docx" disabled={busy} onChange={e => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} /></label>}</Head>
    <p className="muted">Replies are grounded in these documents. TXT, PDF or DOCX, up to 1 MB.</p>
    <input className="search" aria-label="Search documents" placeholder="Search documents" value={q} onChange={e => setQ(e.target.value)} />
    {!shown ? <Loading /> : !shown.length ? <Empty title={q ? "No documents match" : "No documents yet"}><p>Upload a policy to get cited replies.</p></Empty> :
      <div className="card scroll"><table><thead><tr><th>Document</th><th>Passages</th><th>Added</th><th /></tr></thead><tbody>{shown.map(d => <tr key={d.id}>
        <td><button className="link" onClick={() => setOpen(d.id)}>{d.name}</button></td><td>{d.chunks}</td><td>{d.added ? when(d.added) : "Earlier"}</td>
        <td>{me.role === "admin" && <button className="danger" onClick={async () => { if (await confirm(`Delete ${d.name}? Replies can no longer cite it.`, "Delete document")) { if (await act(() => api(`/knowledge/${d.id}`, "DELETE"), "Document deleted")) { setOpen(null); reload(); } } }}>Delete</button>}</td></tr>)}</tbody></table></div>}
    {open && doc && <section className="card"><h2>{doc.name}</h2>{doc.passages.map(p => <p key={p.id} className="quote"><small>Passage {p.id}</small>{p.text}</p>)}<button onClick={() => setOpen(null)}>Close preview</button></section>}
  </>;
}

type Audit = { at: string; actor: string; action: string; target: string };

export function Team() {
  const { api, act, me, confirm } = useApp();
  const [members, reload] = useLoad<Member[]>("/users");
  const [log, relog] = useLoad<Audit[]>(me.role === "admin" ? "/audit" : null);
  const [invite, setInvite] = useState("");
  const admin = me.role === "admin";
  const done = () => { reload(); relog(); };
  return <>
    <Head title="Team" />
    {admin && <form className="card inline" onSubmit={async e => { const form = e.currentTarget, body = fields(e); setInvite("");
      if (await act(async () => setInvite((await api<{ invite_link: string }>("/users", "POST", body)).invite_link), "Member invited")) { form.reset(); done(); } }}>
      <label>Name<input name="name" required maxLength={100} /></label><label>Work email<input name="email" type="email" required maxLength={200} /></label>
      <label>Role<select name="role"><option value="agent">Agent</option><option value="admin">Admin</option></select></label>
      <button className="primary">Invite member</button></form>}
    {invite && <div className="notice"><p>Send this link to the new member. It works once and expires in 3 days.</p><code>{invite}</code>
      <button onClick={() => act(() => navigator.clipboard.writeText(invite), "Link copied")}>Copy link</button></div>}
    {!members ? <Loading /> : <div className="card scroll"><table><thead><tr><th>Member</th><th>Role</th><th>Open</th><th>Resolved</th><th /></tr></thead><tbody>{members.map(m => <tr key={m.id}>
      <td>{m.name || m.email}<small>{m.email}</small></td>
      <td>{admin && m.id !== me.id ? <select aria-label={`Role of ${m.email}`} value={m.role} onChange={async e => { await act(() => api(`/users/${m.id}`, "PATCH", { role: e.target.value }), "Role changed"); done(); }}><option value="agent">Agent</option><option value="admin">Admin</option></select> : m.role}</td>
      <td>{m.assigned}</td><td>{m.resolved}</td>
      <td>{admin && m.id !== me.id && <button className="danger" onClick={async () => { if (await confirm(`Remove ${m.email}? Their tickets become unassigned.`, "Remove member") && await act(() => api(`/users/${m.id}`, "DELETE"), "Member removed")) done(); }}>Remove</button>}</td></tr>)}</tbody></table></div>}
    {admin && log && <section className="card"><h2>Audit log</h2><ul className="feed scroll tall">{log.map((r, i) => <li key={i}><span><b>{r.actor}</b> {r.action}: {r.target}</span><time>{when(r.at)}</time></li>)}</ul></section>}
  </>;
}

export function Settings({ refreshMe, signOut }: { refreshMe: () => Promise<void>; signOut: () => void }) {
  const { api, act, me, confirm } = useApp();
  const [activity] = useLoad<{ at: string; action: string }[]>("/auth/activity");
  const [theme, setTheme] = useState("light");
  useEffect(() => setTheme(localStorage.getItem("theme") ?? "light"), []);
  const pick = (t: string) => { setTheme(t); localStorage.setItem("theme", t); document.documentElement.dataset.theme = t; };
  return <>
    <Head title="Settings" />
    <div className="grid">
      <form className="card" onSubmit={async e => { const body = fields(e); if (await act(() => api("/auth/profile", "PUT", body), "Profile saved")) refreshMe(); }}>
        <h2>Profile</h2><p className="muted">{me.email}, {me.role}</p><label>Your name<input name="name" defaultValue={me.name} required maxLength={100} /></label><button className="primary">Save profile</button></form>
      <section className="card"><h2>Appearance</h2><div className="actions">{["light", "dark"].map(t => <button key={t} aria-pressed={theme === t} onClick={() => pick(t)}>{t === "light" ? "Light" : "Dark"}</button>)}</div>
        {me.role === "admin" && <form onSubmit={async e => { const body = fields(e); if (await act(() => api("/organisation", "PUT", body), "Organisation saved")) refreshMe(); }}>
          <h2>Organisation</h2><label>Name<input name="name" defaultValue={me.organisation} required minLength={2} maxLength={100} /></label><button>Save organisation</button></form>}</section>
      <form className="card" onSubmit={async e => { const { confirm: again, ...body } = fields(e);
        if (again !== body.password) { await act(async () => { throw new Error("The two new passwords do not match."); }); return; }
        if (await act(() => api("/auth/password", "POST", body), "Password changed. Sign in again.")) signOut(); }}>
        <h2>Change password</h2><Password name="current" label="Current password" /><Password label="New password" fresh /><Password name="confirm" label="Confirm new password" fresh /><button className="primary">Change password</button></form>
      <section className="card"><h2>Security</h2><ul className="feed">{activity?.map((a, i) => <li key={i}><span>{a.action}</span><time>{when(a.at)}</time></li>)}</ul>
        <button className="danger" onClick={async () => { if (await confirm("Sign out of every device, including this one?", "Sign out everywhere") && await act(() => api("/auth/logout-all", "POST"))) signOut(); }}>Sign out everywhere</button></section>
    </div>
  </>;
}
