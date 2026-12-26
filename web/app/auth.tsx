"use client";
import { FormEvent, useEffect, useState } from "react";
import { Api, fields } from "./lib";

function strength(v: string) {
  if (v.length < 12) return [1, `${12 - v.length} more characters needed`] as const;
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter(r => r.test(v)).length;
  return v.length >= 16 || kinds >= 3 ? [3, "Strong password"] as const : [2, "Fair. A longer phrase is stronger"] as const;
}

export function Password({ name = "password", label = "Password", fresh = false, auto }: { name?: string; label?: string; fresh?: boolean; auto?: string }) {
  const [show, setShow] = useState(false);
  const [value, setValue] = useState("");
  const [score, text] = strength(value);
  return <label>{label}<span className="pw">
    <input name={name} type={show ? "text" : "password"} required minLength={fresh ? 12 : 1} maxLength={200} autoComplete={auto ?? (fresh ? "new-password" : "current-password")} value={value} onChange={e => setValue(e.target.value)} />
    <button type="button" aria-pressed={show} onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button></span>
    {fresh && value && name !== "confirm" && <span className={`meter s${score}`}><i /><i /><i /><small>{text}</small></span>}</label>;
}

type Mode = "login" | "register" | "forgot" | "reset";

export default function Auth({ api, onToken }: { api: Api; onToken: (token: string, remember: boolean) => void }) {
  const [mode, setMode] = useState<Mode>("login");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reset, setReset] = useState("");
  useEffect(() => {
    const read = () => { const m = location.hash.match(/^#reset=(.+)/); if (m) { setReset(m[1]); setMode("reset"); } };
    read(); addEventListener("hashchange", read); return () => removeEventListener("hashchange", read);
  }, []);
  const go = (m: Mode) => { setMode(m); setNote(""); setError(""); };

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    const { confirm, remember, ...body } = fields(e);
    setError(""); setNote("");
    if (confirm !== undefined && confirm !== body.password) return setError("The two passwords do not match.");
    setBusy(true);
    try {
      if (mode === "login") onToken((await api<{ token: string }>("/auth/login", "POST", { ...body, remember: !!remember })).token, !!remember);
      else if (mode === "register") onToken((await api<{ token: string }>("/auth/register", "POST", body)).token, false);
      else if (mode === "forgot") { await api("/auth/forgot", "POST", body); setNote("If that account exists, we have created a reset link. It expires in 15 minutes."); }
      else { await api("/auth/reset", "POST", { token: reset, password: body.password }); history.replaceState(null, "", "/"); setMode("login"); setNote("Password saved. Sign in with it."); }
    } catch (err) { setError((err as Error).message); } finally { setBusy(false); }
  };

  const title = { login: "Sign in", register: "Create your workspace", forgot: "Reset your password", reset: "Set your password" }[mode];
  const action = { login: "Sign in", register: "Create workspace", forgot: "Send reset link", reset: "Save password" }[mode];
  return <div className="auth">
    <aside>
      <b className="brand"><img src="/logo.png" alt="" />Verilane</b>
      <div><h2>Every reply shows its proof.</h2>
        <ol className="lane">{["Triage", "Evidence", "Risk check", "Human approval", "Resolution"].map(s => <li key={s}>{s}</li>)}</ol></div>
      <p>A support desk where a person approves every answer before a ticket can close.</p>
    </aside>
    <main>
      <form key={mode} onSubmit={submit}>
        <h1>{title}</h1>
        {error && <p className="alert" role="alert">{error}</p>}
        {note && <p className="notice" role="status">{note}</p>}
        {mode === "register" && <><label>Your name<input name="name" autoComplete="name" required maxLength={100} /></label>
          <label>Organisation name<input name="organisation" autoComplete="organization" required minLength={2} maxLength={100} /></label></>}
        {mode !== "reset" && <label>{mode === "register" ? "Work email" : "Email or username"}<input name="email" type={mode === "register" ? "email" : "text"} autoComplete="username" required maxLength={200} /></label>}
        {mode !== "forgot" && <Password fresh={mode !== "login"} />}
        {(mode === "register" || mode === "reset") && <Password name="confirm" label="Confirm password" fresh />}
        {mode === "login" && <div className="between"><label className="check"><input type="checkbox" name="remember" />Remember me for 30 days</label>
          <button type="button" className="link" onClick={() => go("forgot")}>Forgot password?</button></div>}
        <button className="primary wide" disabled={busy}>{busy ? "Please wait…" : action}</button>
        <p className="swap">{mode === "login" ? <>New to Verilane? <button type="button" className="link" onClick={() => go("register")}>Create account</button></>
          : <button type="button" className="link" onClick={() => go("login")}>Back to sign in</button>}</p>
      </form>
    </main>
  </div>;
}
