import { useEffect, useState } from "react";
import { api, type Term } from "../lib/api";

const DOMAINS = ["general", "greetings", "family", "education", "health", "work", "tech"];
const EMPTY = { xhosa: "", english: "", part_of_speech: "", domain: "general", notes: "" };

export function Glossary() {
  const [q, setQ] = useState("");
  const [terms, setTerms] = useState<Term[]>([]);
  const [count, setCount] = useState(0);
  const [form, setForm] = useState(EMPTY);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      api
        .glossary(q)
        .then((d) => {
          setTerms(d.results);
          setCount(d.count);
        })
        .catch(() => setTerms([]));
    }, 250);
    return () => clearTimeout(t);
  }, [q, msg]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    try {
      const t = await api.addTerm(form);
      setMsg({ ok: true, text: `Added "${t.xhosa} = ${t.english}". It will be used in the next translation.` });
      setForm(EMPTY);
    } catch (err) {
      setMsg({ ok: false, text: err instanceof Error ? err.message : "Could not add term" });
    }
  }

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <section className="card">
      <div className="row-between">
        <h2>Glossary</h2>
        <span className="muted small">{count} terms</span>
      </div>
      <input className="search" placeholder="Search isiXhosa or English…" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="glossary-list">
        {terms.map((t) => (
          <div key={t.id} className="term">
            <strong>{t.xhosa}</strong> <span className="muted">=</span> {t.english}
            {t.notes && <span className="muted small"> · {t.notes}</span>}
            <span className="tag">{t.domain}</span>
          </div>
        ))}
        {terms.length === 0 && <p className="muted">No terms match.</p>}
      </div>

      <form className="add" onSubmit={add}>
        <h3>Add a term</h3>
        <div className="grid">
          <input required placeholder="isiXhosa" value={form.xhosa} onChange={set("xhosa")} maxLength={200} />
          <input required placeholder="English" value={form.english} onChange={set("english")} maxLength={200} />
          <input placeholder="Part of speech (noun, verb…)" value={form.part_of_speech} onChange={set("part_of_speech")} maxLength={30} />
          <select value={form.domain} onChange={set("domain")}>
            {DOMAINS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
        <input placeholder="Notes (e.g. plural: abantwana)" value={form.notes} onChange={set("notes")} maxLength={300} />
        <button className="primary" type="submit">
          Add term
        </button>
        {msg && <p className={msg.ok ? "success" : "error"}>{msg.text}</p>}
      </form>
    </section>
  );
}
