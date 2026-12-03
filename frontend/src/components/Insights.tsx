import { useEffect, useState } from "react";
import { api, type HistoryItem, type Term, type TranslateResult } from "../lib/api";
import { Icon, Extra } from "../ui/icons";

const DOMAINS = ["general", "greetings", "family", "education", "health", "work", "tech"];
const EMPTY = { xhosa: "", english: "", part_of_speech: "", domain: "general", notes: "" };
type Tab = "matches" | "glossary" | "history";

interface Props {
  result: TranslateResult | null;
  history: HistoryItem[];
  onPickHistory: (h: HistoryItem) => void;
  onToast: (m: string) => void;
}

export function Insights({ result, history, onPickHistory, onToast }: Props) {
  const [tab, setTab] = useState<Tab>("matches");
  useEffect(() => { if (result?.terms.length) setTab("matches"); }, [result]);
  const tabs: { id: Tab; label: string; icon: React.ReactNode; count?: number }[] = [
    { id: "matches", label: "Words it used", icon: <Icon.Target width={16} height={16} />, count: result?.terms.length },
    { id: "glossary", label: "Glossary", icon: <Extra.Book width={16} height={16} /> },
    { id: "history", label: "Recent", icon: <Icon.History width={16} height={16} />, count: history.length || undefined },
  ];
  return (
    <section className="card">
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} role="tab" className="tab" aria-selected={tab === t.id} aria-controls={`panel-${t.id}`} onClick={() => setTab(t.id)}>
            {t.icon} {t.label} {t.count != null && <span className="count tabular">{t.count}</span>}
          </button>
        ))}
      </div>
      <div id={`panel-${tab}`} role="tabpanel">
        {tab === "matches" && <Matches result={result} />}
        {tab === "glossary" && <Glossary onToast={onToast} />}
        {tab === "history" && <History items={history} onPick={onPickHistory} />}
      </div>
    </section>
  );
}

function Matches({ result }: { result: TranslateResult | null }) {
  if (!result) return <Empty icon={<Icon.Target />} title="No translation yet">After you translate, the glossary words it matched appear here, with how closely each one matched.</Empty>;
  if (!result.terms.length) return <Empty icon={<Icon.Target />} title="No glossary words matched">The model translated this on its own. Add missing words in the Glossary tab to improve future results.</Empty>;
  return (
    <>
      <p className="small muted" style={{ padding: "14px 20px 4px" }}>Found by vector search, so words still match with different prefixes and suffixes. 1.00 means an exact match.</p>
      <div>
        {result.terms.map((t) => (
          <div key={t.id} className="term-row">
            <div><div className="term-xh">{t.xhosa}</div>{t.notes && <div className="term-notes">{t.notes}</div>}</div>
            <div className="muted">{t.english}</div>
            <div className="match-bar" title="Similarity"><span><i style={{ width: `${Math.round((t.score ?? 0) * 100)}%` }} /></span><span>{(t.score ?? 0).toFixed(2)}</span></div>
          </div>
        ))}
      </div>
    </>
  );
}

function Glossary({ onToast }: { onToast: (m: string) => void }) {
  const [q, setQ] = useState("");
  const [terms, setTerms] = useState<Term[] | null>(null);
  const [count, setCount] = useState(0);
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => {
      api.glossary(q).then((d) => { setTerms(d.results); setCount(d.count); }).catch(() => setTerms([]));
    }, 200);
    return () => clearTimeout(t);
  }, [q, version]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setErr(null);
    try {
      const t = await api.addTerm(form);
      onToast(`Added “${t.xhosa}”`);
      setForm(EMPTY);
      setAdding(false);
      setVersion((v) => v + 1);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Couldn't add the term.");
    } finally {
      setSaving(false);
    }
  }
  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <div>
      <div className="row" style={{ padding: "14px 20px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ position: "relative", flex: "1 1 240px" }}>
          <Extra.Search width={16} height={16} style={{ position: "absolute", left: 12, top: 13, color: "var(--faint)" }} />
          <label htmlFor="gq" className="sr-only">Search the glossary</label>
          <input id="gq" className="input" style={{ paddingLeft: 36 }} placeholder="Search isiXhosa or English" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <span className="small faint tabular">{count} words</span>
        <button className={`btn ${adding ? "btn-ghost" : "btn-secondary"}`} onClick={() => setAdding((a) => !a)} aria-expanded={adding}>
          {adding ? <><Icon.X /> Cancel</> : <><Extra.Plus /> Add a word</>}
        </button>
      </div>

      {adding && (
        <form onSubmit={add} className="stack fade-in" style={{ padding: 20, borderBottom: "1px solid var(--border)", background: "var(--surface-2)" }}>
          <div className="form-grid">
            <div className="field"><label className="label" htmlFor="t-xh">isiXhosa</label><input id="t-xh" className="input" required maxLength={200} value={form.xhosa} onChange={set("xhosa")} placeholder="umntwana" /></div>
            <div className="field"><label className="label" htmlFor="t-en">English</label><input id="t-en" className="input" required maxLength={200} value={form.english} onChange={set("english")} placeholder="child" /></div>
            <div className="field"><label className="label" htmlFor="t-pos">Part of speech <span className="hint">optional</span></label><input id="t-pos" className="input" maxLength={30} value={form.part_of_speech} onChange={set("part_of_speech")} placeholder="noun" /></div>
            <div className="field"><label className="label" htmlFor="t-dom">Topic</label><select id="t-dom" className="select" value={form.domain} onChange={set("domain")}>{DOMAINS.map((d) => <option key={d} value={d}>{d[0].toUpperCase() + d.slice(1)}</option>)}</select></div>
          </div>
          <div className="field"><label className="label" htmlFor="t-notes">Notes <span className="hint">optional</span></label><input id="t-notes" className="input" maxLength={300} value={form.notes} onChange={set("notes")} placeholder="plural: abantwana" /></div>
          {err && <div className="notice error"><Icon.Alert /> {err}</div>}
          <div className="row"><button className="btn btn-primary" disabled={saving || !form.xhosa.trim() || !form.english.trim()}>{saving && <span className="spinner" />} Save word</button><span className="small faint">It&apos;s used from the next translation.</span></div>
        </form>
      )}

      {terms === null ? (
        <div style={{ padding: 20 }} className="stack">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton" style={{ height: 18 }} />)}</div>
      ) : terms.length ? (
        <div className="scroll-list">
          {terms.map((t) => (
            <div key={t.id} className="term-row">
              <div><div className="term-xh">{t.xhosa}</div>{t.notes && <div className="term-notes">{t.notes}</div>}</div>
              <div className="muted">{t.english}</div>
              <span className="chip" style={{ fontSize: 12 }}>{t.domain}</span>
            </div>
          ))}
        </div>
      ) : (
        <Empty icon={<Extra.Search />} title="No words match">Try another spelling, or add it as a new word.</Empty>
      )}
    </div>
  );
}

function History({ items, onPick }: { items: HistoryItem[]; onPick: (h: HistoryItem) => void }) {
  if (!items.length) return <Empty icon={<Icon.History />} title="Nothing here yet">Recent translations from everyone using the app appear here.</Empty>;
  return (
    <div className="scroll-list">
      {items.map((h) => (
        <button key={h.id} className="hist" style={{ width: "100%", textAlign: "left", border: 0, borderBottom: "1px solid var(--border)", background: "none", font: "inherit", color: "inherit" }} onClick={() => onPick(h)} title="Translate this again">
          <span className="lang-flag" style={{ flex: "none", marginTop: 2 }}>{h.direction === "xh-en" ? "XH → EN" : "EN → XH"}</span>
          <span style={{ minWidth: 0 }}>
            <span style={{ display: "block", fontWeight: 550 }}>{h.source_text}</span>
            <span className="small muted">{h.mode === "glossary-only" ? "Glossary matches only" : h.translated_text}</span>
          </span>
        </button>
      ))}
    </div>
  );
}

function Empty({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return <div className="empty"><div className="empty-icon">{icon}</div><h3>{title}</h3><p className="small" style={{ maxWidth: 380, margin: "0 auto" }}>{children}</p></div>;
}
