"use client";
import { createContext, FormEvent, ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";

export type Ticket = {
  id: number; subject: string; description: string; customer_name: string; customer_email: string;
  category: string; priority: string; sentiment: string; status: string; approved: boolean;
  suggested_response: string; sources: string[]; escalation_reasons: string[]; tags: string[];
  assignee_id: number | null; created_at: string; due_at: string; overdue: boolean;
  history?: { action: string; at: string }[]; notes?: { id: number; author: string; body: string; at: string }[];
};
export type Me = { id: number; email: string; role: string; name: string; organisation: string };
export type Member = { id: number; email: string; name: string; role: string; assigned: number; resolved: number };
export type Api = <T>(path: string, method?: string, body?: unknown) => Promise<T>;

export const PRIORITIES = ["critical", "high", "medium", "low"];
export const CATEGORIES = ["refund", "billing", "account access", "delivery", "technical issue", "general enquiry"];

export const fields = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; };
// The API stores UTC without a zone suffix
export const when = (s: string) => new Date(s.endsWith("Z") ? s : `${s}Z`).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

type Ctx = { api: Api; me: Me; token: string; toast: (text: string, bad?: boolean) => void;
  act: (work: () => Promise<unknown>, done?: string) => Promise<boolean>; confirm: (question: string, yes: string) => Promise<boolean> };
export const AppContext = createContext<Ctx>(null!);
export const useApp = () => useContext(AppContext);

/** Loads on mount and whenever `path` changes. A slower, older response never replaces a newer one. */
export function useLoad<T>(path: string | null) {
  const { api, toast } = useApp();
  const [data, setData] = useState<T | null>(null);
  const latest = useRef(0);
  const reload = useCallback(async () => {
    if (!path) return;
    const mine = ++latest.current;
    try { const next = await api<T>(path); if (mine === latest.current) setData(next); }
    catch (e) { toast((e as Error).message, true); }
  }, [api, toast, path]);
  useEffect(() => { setData(null); reload(); }, [reload]);
  return [data, reload] as const;
}

export async function download(path: string, token: string, name: string) {
  const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error("Download failed");
  const url = URL.createObjectURL(await res.blob());
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const PATHS: Record<string, string> = {
  overview: "M4 4h7v7H4zM13 4h7v4h-7zM13 11h7v9h-7zM4 14h7v6H4z",
  inbox: "M4 13l3-8h10l3 8v6H4zM4 13h5l1 3h4l1-3h5",
  customers: "M9 11a3 3 0 100-6 3 3 0 000 6zM3 20a6 6 0 0112 0M16 6a3 3 0 010 6M17 14a5 5 0 014 5",
  knowledge: "M5 4h9l5 5v11H5zM14 4v5h5M8 13h8M8 16h6",
  team: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4",
  settings: "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4",
  menu: "M4 6h16M4 12h16M4 18h16",
};
export const Icon = ({ name }: { name: string }) => <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>;

export const Loading = () => <div className="skeleton" role="status" aria-label="Loading"><i /><i /><i /></div>;
export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => <div className="empty"><h3>{title}</h3>{children}</div>;
export const Head = ({ title, children }: { title: string; children?: ReactNode }) => <header className="head"><h1>{title}</h1>{children}</header>;
