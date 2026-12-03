import { useEffect, useRef, useState } from "react";
import { api, type Direction, type TranslateResult } from "../lib/api";
import { Icon, Extra } from "../ui/icons";
import type { Engine } from "../App";

const EXAMPLES: Record<Direction, string[]> = {
  "xh-en": ["Molweni, ninjani?", "Abantwana baya esikolweni.", "Utata usebenza esibhedlele.", "Enkosi kakhulu"],
  "en-xh": ["Thank you, teacher.", "The children are going to school.", "Where is the shop?", "Good morning"],
};
const LANG: Record<Direction, [string, string, string, string]> = {
  "xh-en": ["isiXhosa", "XH", "English", "EN"],
  "en-xh": ["English", "EN", "isiXhosa", "XH"],
};
const MODE_LABEL = { ai: "AI + glossary", mt: "OPUS-MT model", "glossary-only": "Glossary only" } as const;
const MAX = 2000;

interface Props {
  engine: Engine;
  preset: { text: string; direction: Direction; n: number } | null;
  onResult: (r: TranslateResult) => void;
  onCopy: () => void;
}

export function Translator({ engine, preset, onResult, onCopy }: Props) {
  const [direction, setDirection] = useState<Direction>("xh-en");
  const [text, setText] = useState("");
  const [result, setResult] = useState<TranslateResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [slow, setSlow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const [from, fromCode, to, toCode] = LANG[direction];

  useEffect(() => {
    if (!preset) return;
    setDirection(preset.direction);
    setText(preset.text);
    setResult(null);
    input.current?.focus();
  }, [preset]);

  async function run(value = text, dir = direction) {
    if (!value.trim() || loading) return;
    setLoading(true);
    setError(null);
    const slowTimer = setTimeout(() => setSlow(true), 2500);
    try {
      const r = await api.translate(value, dir);
      setResult(r);
      onResult(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't translate. Check your connection and try again.");
    } finally {
      clearTimeout(slowTimer);
      setSlow(false);
      setLoading(false);
    }
  }

  function swap() {
    const nextDir: Direction = direction === "xh-en" ? "en-xh" : "xh-en";
    setDirection(nextDir);
    if (result && result.mode !== "glossary-only") setText(result.translation);
    setResult(null);
    input.current?.focus();
  }

  async function copy() {
    if (!result) return;
    try { await navigator.clipboard.writeText(result.translation); onCopy(); } catch { /* ignore */ }
  }

  function speak() {
    if (!result || !("speechSynthesis" in window)) return;
    const u = new SpeechSynthesisUtterance(result.translation);
    u.lang = "en-ZA";
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  }

  const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window && direction === "xh-en" && result?.mode !== "glossary-only";

  return (
    <div className="stack">
      <section className="card" aria-label="Translator">
        <div className="lang-bar">
          <div className="lang"><span className="lang-flag">{fromCode}</span> {from}</div>
          <button className="btn btn-secondary btn-icon swap" onClick={swap} aria-label={`Swap: translate ${to} to ${from}`} title="Swap languages"><Extra.Swap /></button>
          <div className="lang">{to} <span className="lang-flag">{toCode}</span></div>
        </div>

        <div className="panes">
          <div className="pane">
            <label htmlFor="src" className="sr-only">{from} text</label>
            <textarea
              id="src"
              ref={input}
              value={text}
              maxLength={MAX}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); run(); } }}
              placeholder={`Type in ${from}…`}
              autoFocus
            />
            <div className="pane-foot">
              {text && <button className="btn btn-ghost btn-sm" onClick={() => { setText(""); setResult(null); input.current?.focus(); }}><Icon.X /> Clear</button>}
              <span className="spacer" />
              <span className="small faint tabular hide-sm">{text.length}/{MAX}</span>
              <button className="btn btn-primary" onClick={() => run()} disabled={loading || !text.trim()}>
                {loading ? <><span className="spinner" /> Translating</> : <>Translate <Icon.Arrow /></>}
              </button>
            </div>
          </div>

          <div className="pane" aria-live="polite" aria-busy={loading}>
            {loading ? (
              <div className="output-text stack" style={{ gap: 10 }}>
                <div className="skeleton" style={{ height: 22, width: "80%" }} />
                <div className="skeleton" style={{ height: 22, width: "55%" }} />
                {slow && <p className="small faint" style={{ marginTop: 6 }}>Waking up the translation model. The first one can take up to 20 seconds…</p>}
              </div>
            ) : result ? (
              <p className={`output-text ${result.mode === "glossary-only" ? "glossary" : ""}`}>{result.translation}</p>
            ) : (
              <p className="output-text placeholder">Translation</p>
            )}
            {result && !loading && (
              <div className="pane-foot">
                <span className={`chip ${result.mode === "glossary-only" ? "warn" : "accent"}`}>{MODE_LABEL[result.mode]}</span>
                {result.confidence && <span className={`chip ${result.confidence === "high" ? "good" : result.confidence === "medium" ? "warn" : "bad"}`}>{result.confidence} confidence</span>}
                <span className="spacer" />
                {canSpeak && <button className="btn btn-ghost btn-icon btn-sm" onClick={speak} aria-label="Listen" title="Listen"><Extra.Volume /></button>}
                {result.mode !== "glossary-only" && <button className="btn btn-ghost btn-sm" onClick={copy}><Icon.Copy /> Copy</button>}
              </div>
            )}
          </div>
        </div>
      </section>

      {error && <div className="notice error" role="alert"><Icon.Alert /> {error}</div>}
      {result && result.notes.length > 0 && (
        <div className="notice info"><Icon.Alert /><div>{result.notes.map((n) => <p key={n}>{n}</p>)}</div></div>
      )}
      {engine === "glossary" && !result && <div className="notice"><Icon.Alert /> The translation model isn&apos;t running right now, so you&apos;ll see glossary matches instead of full sentences.</div>}

      <div className="examples">
        <span className="small faint" style={{ marginRight: 4 }}>Try:</span>
        {EXAMPLES[direction].map((ex) => (
          <button key={ex} className="example" onClick={() => { setText(ex); run(ex); }}>{ex}</button>
        ))}
        <span className="spacer" />
        <span className="small faint hide-sm"><span className="kbd">Ctrl</span> + <span className="kbd">Enter</span> to translate</span>
      </div>
    </div>
  );
}
