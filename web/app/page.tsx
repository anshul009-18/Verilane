"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Auth from "./auth";
import { Api, AppContext, Icon, Loading, Me } from "./lib";
import Overview from "./views/overview";
import Inbox from "./views/inbox";
import { Customers, Knowledge, Settings, Team } from "./views/manage";

const PAGES = [["overview", "Overview"], ["inbox", "Inbox"], ["customers", "Customers"], ["knowledge", "Knowledge base"], ["team", "Team"], ["settings", "Settings"]];

export default function App() {
  const [token, setToken] = useState<string | null | undefined>(undefined);
  useEffect(() => setToken(sessionStorage.getItem("token") ?? localStorage.getItem("token")), []);
  const signOut = useCallback(() => { sessionStorage.removeItem("token"); localStorage.removeItem("token"); setToken(null); }, []);
  const api: Api = useCallback(async (path, method = "GET", body) => {
    const res = await fetch(`/api${path}`, { method, body: body ? JSON.stringify(body) : undefined,
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token ?? ""}` } });
    if (res.status === 401 && token) signOut();
    const data = res.status === 204 ? null : await res.json().catch(() => null);
    if (!res.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `Request failed (${res.status}). Check the fields and that the API is running.`);
    return data;
  }, [token, signOut]);

  // An invite or reset link opens the password form even if someone is signed in here
  useEffect(() => {
    const check = () => { if (location.hash.startsWith("#reset=")) { sessionStorage.removeItem("token"); localStorage.removeItem("token"); setToken(null); } };
    if (token) check();
    addEventListener("hashchange", check); return () => removeEventListener("hashchange", check);
  }, [token]);

  if (token === undefined) return null;
  if (!token) return <Auth api={api} onToken={(t, remember) => { (remember ? localStorage : sessionStorage).setItem("token", t); history.replaceState(null, "", "/#overview"); setToken(t); }} />;
  return <Shell api={api} token={token} signOut={signOut} />;
}

function Shell({ api, token, signOut }: { api: Api; token: string; signOut: () => void }) {
  const [me, setMe] = useState<Me | null>(null);
  const [route, setRoute] = useState("overview");
  const [open, setOpen] = useState(false);
  const [slim, setSlim] = useState(false);
  const [toasts, setToasts] = useState<{ id: number; text: string; bad: boolean }[]>([]);
  const [ask, setAsk] = useState<{ question: string; yes: string; done: (ok: boolean) => void } | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const count = useRef(0);

  const toast = useCallback((text: string, bad = false) => {
    const id = ++count.current;
    setToasts(t => [...t.slice(-2), { id, text, bad }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), bad ? 7000 : 3500);
  }, []);
  const act = useCallback(async (work: () => Promise<unknown>, done?: string) => {
    try { await work(); if (done) toast(done); return true; } catch (e) { toast((e as Error).message, true); return false; }
  }, [toast]);
  const confirm = useCallback((question: string, yes: string) => new Promise<boolean>(done => setAsk({ question, yes, done })), []);
  useEffect(() => { if (ask) dialog.current?.showModal(); }, [ask]);
  const answer = (ok: boolean) => { dialog.current?.close(); ask?.done(ok); setAsk(null); };

  const refreshMe = useCallback(async () => { await act(async () => setMe(await api<Me>("/auth/me"))); }, [act, api]);
  useEffect(() => { refreshMe(); }, [refreshMe]);
  useEffect(() => {
    const read = () => { setRoute(location.hash.slice(1) || "overview"); setOpen(false); };
    read(); addEventListener("hashchange", read); return () => removeEventListener("hashchange", read);
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = localStorage.getItem("theme") ?? "light"; setSlim(localStorage.getItem("slim") === "1"); }, []);

  const value = useMemo(() => me && { api, me, token, toast, act, confirm }, [api, me, token, toast, act, confirm]);
  if (!value) return <><Loading />{toasts.map(t => <p key={t.id} className="alert" role="alert">{t.text}</p>)}
    {toasts.length > 0 && <button onClick={signOut}>Sign out</button>}</>;
  const [page, id] = route.split("/");
  const current = PAGES.some(p => p[0] === page) ? page : "overview";

  return <AppContext.Provider value={value}>
    <div className={`shell${slim ? " slim" : ""}`}>
      <nav className={open ? "open" : ""}>
        <b className="brand"><img src="/logo.png" alt="" /><span>Verilane</span></b>
        <button className="menu" aria-expanded={open} aria-label="Menu" onClick={() => setOpen(!open)}><Icon name="menu" /></button>
        <div className="links">
          {PAGES.map(([key, label]) => <a key={key} href={`#${key}`} title={label} aria-current={current === key ? "page" : undefined}><Icon name={key} /><span>{label}</span></a>)}
          <div className="who"><span><b>{value.me.name || value.me.email}</b><small>{value.me.organisation}, {value.me.role}</small></span>
            <button onClick={async () => { await act(() => api("/auth/logout", "POST")); signOut(); }}>Sign out</button>
            <button className="collapse" onClick={() => { localStorage.setItem("slim", slim ? "0" : "1"); setSlim(!slim); }}>{slim ? "»" : "Collapse"}</button></div>
        </div>
      </nav>
      <div className="content">
        {current === "overview" && <Overview />}
        {current === "inbox" && <Inbox selected={id === "new" ? "new" : Number(id) || null} />}
        {current === "customers" && <Customers />}
        {current === "knowledge" && <Knowledge />}
        {current === "team" && <Team />}
        {current === "settings" && <Settings refreshMe={refreshMe} signOut={signOut} />}
      </div>
    </div>
    <div className="toasts" aria-live="polite">{toasts.map(t => <p key={t.id} className={t.bad ? "bad" : ""}>{t.text}</p>)}</div>
    <dialog ref={dialog} onCancel={e => { e.preventDefault(); answer(false); }}>
      <p>{ask?.question}</p>
      <div className="actions"><button onClick={() => answer(false)}>Cancel</button><button className="danger" onClick={() => answer(true)}>{ask?.yes}</button></div>
    </dialog>
  </AppContext.Provider>;
}
