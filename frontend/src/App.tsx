import { useCallback, useEffect, useState } from "react";
import { Translator } from "./components/Translator";
import { Insights } from "./components/Insights";
import { api, type Direction, type HistoryItem, type TranslateResult } from "./lib/api";
import { Icon, Extra } from "./ui/icons";
import { ThemeToggle, useToast } from "./ui/theme";

export type Engine = "ai" | "opus-mt" | "glossary" | null;

export default function App() {
  const [engine, setEngine] = useState<Engine>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [result, setResult] = useState<TranslateResult | null>(null);
  const [preset, setPreset] = useState<{ text: string; direction: Direction; n: number } | null>(null);
  const toast = useToast();

  const loadHistory = useCallback(() => {
    api.history().then(setHistory).catch(() => setHistory([]));
  }, []);

  useEffect(() => {
    api.health().then((h) => setEngine(h.engine)).catch(() => setEngine("glossary"));
    loadHistory();
  }, [loadHistory]);

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <a className="brand" href="/">
            <span className="brand-mark"><Extra.Languages /></span>
            <span>Translate<small>isiXhosa ⇄ English</small></span>
          </a>
          <div className="topbar-actions">
            <EngineStatus engine={engine} />
            <a className="btn btn-ghost btn-sm" href="https://github.com/ZMMaliwa/xhosa-translate" target="_blank" rel="noreferrer"><Icon.Github /><span className="hide-sm">Source</span></a>
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="container">
        <section className="hero" style={{ paddingBottom: 22 }}>
          <span className="eyebrow">Free · open-source model · glossary-checked</span>
          <h1>Translate between isiXhosa and English</h1>
          <p>Type or tap an example. Each translation is checked against a curated isiXhosa glossary, so you can see which words it relied on.</p>
        </section>

        <div className="stack-lg page" style={{ paddingTop: 0 }}>
          <Translator
            engine={engine}
            preset={preset}
            onResult={(r) => { setResult(r); loadHistory(); }}
            onCopy={() => toast.show("Translation copied")}
          />
          <Insights
            result={result}
            history={history}
            onPickHistory={(h) => { setPreset({ text: h.source_text, direction: h.direction, n: Date.now() }); window.scrollTo({ top: 0, behavior: "smooth" }); }}
            onToast={toast.show}
          />
        </div>
      </main>

      <footer className="footer">
        <div className="container">
          <span>Built by Zukisa Maliwa · Django REST Framework, React, TypeScript, CTranslate2, OPUS-MT</span>
          <span>Machine translation can be wrong. Check important text with a fluent speaker.</span>
        </div>
      </footer>
      {toast.node}
    </>
  );
}

function EngineStatus({ engine }: { engine: Engine }) {
  if (!engine) return null;
  const [label, tone, title] =
    engine === "glossary"
      ? ["Glossary only", "warn", "The translation model isn't loaded, so only glossary matches are shown."]
      : engine === "ai"
        ? ["AI + glossary", "good", "Using an AI model checked against the glossary."]
        : ["Model ready", "good", "Free OPUS-MT model. The first translation after a quiet spell takes a few seconds."];
  return <span className={`chip ${tone} hide-sm`} title={title} style={{ marginRight: 6 }}><span className="dot" /> {label}</span>;
}
