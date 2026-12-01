import { useCallback, useEffect, useState } from "react";
import { Translator } from "./components/Translator";
import { Glossary } from "./components/Glossary";
import { api, type HistoryItem } from "./lib/api";

export default function App() {
  const [aiEnabled, setAiEnabled] = useState<boolean | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);

  const loadHistory = useCallback(() => {
    api.history().then(setHistory).catch(() => setHistory([]));
  }, []);

  useEffect(() => {
    api.health().then((h) => setAiEnabled(h.ai)).catch(() => setAiEnabled(false));
    loadHistory();
  }, [loadHistory]);

  return (
    <main>
      <header>
        <h1>isiXhosa ⇄ English AI Translator</h1>
        <p className="muted">
          An AI translator that checks a curated isiXhosa glossary first, so it uses the right words even when they
          appear with different prefixes and suffixes.
        </p>
      </header>

      <Translator aiEnabled={aiEnabled} onTranslated={loadHistory} />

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
                  <div className="muted small">{h.mode === "ai" ? h.translated_text : "(glossary only)"}</div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <footer className="muted small">
        Built by Zukisa Maliwa with Django REST Framework, React, TypeScript and an LLM API.{" "}
        <a href="https://github.com/ZMMaliwa/xhosa-translate">Source on GitHub</a>
      </footer>
    </main>
  );
}
