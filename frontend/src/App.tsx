import { useCallback, useEffect, useState } from "react";
import { Translator } from "./components/Translator";
import { Glossary } from "./components/Glossary";
import { api, type HistoryItem } from "./lib/api";

export default function App() {
  const [engine, setEngine] = useState<"ai" | "opus-mt" | "glossary" | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const loadHistory = useCallback(() => {
    api.history().then(setHistory).catch(() => setHistory([]));
  }, []);

  useEffect(() => {
    api.health().then((h) => setEngine(h.engine)).catch(() => setEngine("glossary"));
    loadHistory();
  }, [loadHistory]);

  return (
    <main>
      <header>
        <h1>isiXhosa ⇄ English AI Translator</h1>
        <p className="muted">
          Free, open-source machine translation (Helsinki-NLP OPUS-MT) checked against a curated isiXhosa glossary.
          Vector search finds the right glossary words even when they appear with different prefixes and suffixes.
        </p>
      </header>

      <Translator engine={engine} onTranslated={loadHistory} />

      <div className="two-col">
        <Glossary />
        <section className="card">
          <h2>Recent translations</h2>
          {history.length === 0 && <p className="muted">Nothing yet.</p>}
          <ul className="history">
            {history.map((h) => (
              <li key={h.id}>
                <span className="tag">{h.direction === "xh-en" ? "XH → EN" : "EN → XH"}</span>
                <div>
                  <div>{h.source_text}</div>
                  <div className="muted small">{h.mode === "glossary-only" ? "(glossary only)" : h.translated_text}</div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <footer className="muted small">
        Built by Zukisa Maliwa with Django REST Framework, React, TypeScript, CTranslate2 and OPUS-MT.{" "}
        <a href="https://github.com/ZMMaliwa/xhosa-translate">Source on GitHub</a>
      </footer>
    </main>
  );
}
