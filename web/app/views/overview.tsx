"use client";
import { download, Empty, Head, Loading, PRIORITIES, useApp, useLoad, when } from "../lib";

type Stats = { total: number; open: number; escalated: number; resolved: number; overdue: number; avg_resolution_hours: number | null;
  by_category: Record<string, number>; by_urgency: Record<string, number>;
  trend: { days: string[]; created: number[]; resolved: number[] };
  activity: { ticket_id: number; subject: string; action: string; at: string }[] };

function Bars({ rows }: { rows: [string, number][] }) {
  const top = Math.max(1, ...rows.map(r => r[1]));
  return <ul className="bars">{rows.map(([name, n]) => <li key={name}><span>{name}</span><i><b className={name} style={{ width: `${(n / top) * 100}%` }} /></i><em>{n}</em></li>)}</ul>;
}

export default function Overview() {
  const { me, act, token } = useApp();
  const [s] = useLoad<Stats>("/analytics/overview");
  const top = s ? Math.max(1, ...s.trend.created, ...s.trend.resolved) : 1;
  return <>
    <Head title="Overview">
      {me.role === "admin" && <button onClick={() => act(() => download("/tickets/export.csv", token, "tickets.csv"), "Tickets exported")}>Export CSV</button>}
      <a className="button primary" href="#inbox/new">New ticket</a>
    </Head>
    {!s ? <Loading /> : !s.total ? <Empty title="No tickets yet"><p>Upload a policy first so replies can cite it, then create a ticket.</p><a className="button" href="#knowledge">Upload a policy</a></Empty> : <>
      <dl className="pulse">{([["All tickets", s.total], ["Need a person", s.escalated], ["Open", s.open], ["Resolved", s.resolved], ["Past due", s.overdue],
        ["Average time to resolve", s.avg_resolution_hours === null ? "n/a" : `${s.avg_resolution_hours.toFixed(1)} h`]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <div className="grid">
        <section className="card span"><h2>Last 14 days</h2><p className="key"><i className="made" />Created<i className="done" />Resolved</p>
          <div className="trend">{s.trend.days.map((d, i) => <div key={d} role="img" aria-label={`${d}: ${s.trend.created[i]} created, ${s.trend.resolved[i]} resolved`} title={`${d}: ${s.trend.created[i]} created, ${s.trend.resolved[i]} resolved`}>
            <span><i className="made" style={{ height: `${(s.trend.created[i] / top) * 100}%` }} /><i className="done" style={{ height: `${(s.trend.resolved[i] / top) * 100}%` }} /></span><small>{Number(d.slice(8))}</small></div>)}</div></section>
        <section className="card"><h2>Priority</h2><Bars rows={PRIORITIES.map(p => [p, s.by_urgency[p] ?? 0])} /></section>
        <section className="card"><h2>Category</h2><Bars rows={Object.entries(s.by_category).sort((a, b) => b[1] - a[1])} /></section>
        <section className="card span"><h2>Recent activity</h2><ul className="feed">{s.activity.map((a, i) => <li key={i}><a href={`#inbox/${a.ticket_id}`}>#{a.ticket_id} {a.subject}</a><span>{a.action}</span><time>{when(a.at)}</time></li>)}</ul></section>
      </div></>}
  </>;
}
