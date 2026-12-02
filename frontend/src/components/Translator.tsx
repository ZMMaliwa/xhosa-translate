import { useState } from "react";
import { api, type Direction, type TranslateResult } from "../lib/api";

const EXAMPLES: Record<Direction, string[]> = {
  "xh-en": ["Molweni, ninjani?", "Abantwana baya esikolweni.", "Utata usebenza esibhedlele."],
  "en-xh": ["Thank you, teacher.", "The children are going to school.", "Where is the shop?"],
};

const LABEL: Record<Direction, [string, string]> = {
  "xh-en": ["isiXhosa", "English"],
  "en-xh": ["English", "isiXhosa"],
};

type Engine = "ai" | "opus-mt" | "glossary" | null;

const MODE_LABEL = { ai: "AI + glossary", mt: "Free model (OPUS-MT)", "glossary-only": "Glossary only" } as const;

export function Translator({ engine, onTranslated }: { engine: Engine; onTranslated: () => void }) {
  const [direction, setDirection] = useState<Direction>("xh-en");
  const [text, setText] = useState("");
  const [result, setResult] = useState<TranslateResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [from, to] = LABEL[direction];

  async function run(input = text) {
    if (!input.trim()) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await api.translate(input, direction));
      onTranslated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  function swap() {
    setDirection((d) => (d === "xh-en" ? "en-xh" : "xh-en"));
    if (result && result.mode !== "glossary-only") setText(result.translation);
    setResult(null);
  }

  async function copy() {
    if (!result) return;
    await navigator.clipboard.writeText(result.translation);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <section className="card">
      <div className="direction">
        <span className="lang">{from}</span>
        <button className="icon" onClick={swap} aria-label="Swap languages" title="Swap languages">
          ⇄
        </button>
        <span className="lang">{to}</span>
      </div>

      <div className="panes">
        <div className="pane">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run();
            }}
            placeholder={`Type ${from} text…`}
            maxLength={2000}
            rows={6}
          />
          <div className="examples">
            {EXAMPLES[direction].map((ex) => (
              <button
                key={ex}
                className="chip-btn"
                onClick={() => {
                  setText(ex);
                  run(ex);
                }}
              >
                {ex}
              </button>
            ))}
          </div>
        </div>

        <div className="pane output" aria-live="polite">
          {loading && <p className="muted">Translating…</p>}
          {!loading && !result && <p className="muted">The {to} translation will appear here.</p>}
          {!loading && result && (
            <>
              {result.mode !== "glossary-only" ? (
                <p className="translation">{result.translation}</p>
              ) : (
                <pre className="glossary-only">{result.translation}</pre>
              )}
              <div className="meta">
                <span className={`badge ${result.mode === "glossary-only" ? "plain" : "ai"}`}>{MODE_LABEL[result.mode]}</span>
                {result.confidence && <span className={`badge conf-${result.confidence}`}>{result.confidence} confidence</span>}
                {result.mode !== "glossary-only" && (
                  <button className="link" onClick={copy}>
                    {copied ? "Copied" : "Copy"}
                  </button>
                )}
              </div>
              {result.notes.length > 0 && (
                <ul className="notes">
                  {result.notes.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
      </div>

      <div className="actions">
        <button className="primary" onClick={() => run()} disabled={loading || !text.trim()}>
          {loading ? "Translating…" : "Translate"}
        </button>
        <span className="muted small">
          Ctrl + Enter to translate
          {engine === "glossary" && " · translation model not loaded, so only glossary matches are shown"}
          {engine === "opus-mt" && " · the first translation after a quiet spell takes a few seconds while the model loads"}
        </span>
      </div>
      {error && <p className="error">{error}</p>}

      {result && result.terms.length > 0 && (
        <div className="terms">
          <h3>Glossary terms found</h3>
          <p className="muted small">
            Found by vector search over the glossary and used to check the translation. The score is cosine
            similarity (1.0 = exact).
          </p>
          <table>
            <thead>
              <tr>
                <th>isiXhosa</th>
                <th>English</th>
                <th>Notes</th>
                <th>Match</th>
              </tr>
            </thead>
            <tbody>
              {result.terms.map((t) => (
                <tr key={t.id}>
                  <td>
                    <strong>{t.xhosa}</strong>
                  </td>
                  <td>{t.english}</td>
                  <td className="muted">{t.notes}</td>
                  <td>
                    <span className="score" style={{ ["--w" as string]: `${Math.round((t.score ?? 0) * 100)}%` }}>
                      {(t.score ?? 0).toFixed(2)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
