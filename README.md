# isiXhosa ⇄ English AI Translator

An AI translator that checks a curated **isiXhosa glossary** before every translation. It uses **vector search** to find the right glossary terms even when the words carry different prefixes and suffixes, and gives them to the model as approved vocabulary (retrieval-augmented generation, RAG).

**Live demo:** https://xhosa-translate.onrender.com (free hosting, so the first load after a quiet spell can take ~50 seconds)

![screenshot](docs/screenshot.png)

## Features

- **Translate both ways** between isiXhosa and English, with confidence levels and notes on ambiguous choices (e.g. singular vs plural "you")
- **Glossary-aware (RAG):** the matched glossary terms are put into the prompt, and the model must use them
- **Handles isiXhosa word changes:** *abantwana*, *bantwana* and *umntwana* all find each other, and the locative *esikolweni* ("at school") finds *isikolo*
- **Editable glossary:** add terms in the UI and they are used in the very next translation
- **Works without AI:** if no key is set, or the model fails, it shows the glossary matches instead of an error
- **Rate-limited public API** to protect the paid AI key

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.13, Django 6, Django REST Framework |
| Retrieval | Character n-gram TF-IDF vectors with cosine similarity, in pure Python |
| AI | Vercel AI Gateway (with model fallback), Anthropic or OpenAI; JSON output that is checked before use |
| Frontend | React 19, TypeScript, Vite |
| Database | SQLite locally, PostgreSQL in production (`DATABASE_URL`) |
| Testing / CI | pytest + pytest-django, GitHub Actions (backend tests, migrations check, frontend build) |
| Hosting | Render (one web service; Django serves the built React app through WhiteNoise) |

## How it works

```
React UI ──POST /api/translate/──► Django REST view
                                   │
                                   ├─ retrieval.py  split the text into words and word pairs,
                                   │                build character n-gram vectors,
                                   │                cosine-match them against the glossary
                                   ├─ services.py   prompt = rules + matched glossary terms + text
                                   │                → LLM → check the JSON → result
                                   │                (no key, or a bad reply → glossary-only result)
                                   └─ models.py     save the translation and the terms used
```

### Why character n-grams?

isiXhosa is **agglutinative**: one root takes many prefixes and suffixes, such as *umntwana* (child), *abantwana* (children) and *ngabantwana* (by the children). Matching whole words would miss most of these. Instead, each word is split into overlapping 3–5 character pieces (`<um`, `ntwa`, `twana>` …) and weighted with TF-IDF, so words that share a root score as similar.

Three refinements keep the matches accurate:
- **Each word is searched on its own**, as well as each two-word phrase. Searching the whole sentence as one vector would bury short terms.
- **A locative rule** turns *e-…-(w)eni* back into the noun, so *esikolweni* becomes *sikolo* and matches *isikolo*.
- **Filters:** English stopwords are ignored, two-word phrases must score at least 0.75, and for each word only matches close to its best match are kept.

I wrote it in plain Python rather than calling an embeddings API. A glossary of a few thousand terms fits easily in memory, and this way the search is free, fast, works offline and needs no other service. Each server process rebuilds its index when the glossary's signature (row count + latest edit time) changes.

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/translate/` | `{ "text": "...", "direction": "xh-en" \| "en-xh" }` → translation, mode, notes, confidence, matched terms |
| `GET` | `/api/glossary/?q=&domain=` | Search the glossary (paginated) |
| `POST` | `/api/glossary/` | Add a term `{ xhosa, english, part_of_speech, domain, notes }` |
| `GET` | `/api/history/` | Last 20 translations |
| `GET` | `/api/health/` | `{ ok, ai }` |

## Run it locally

```bash
git clone https://github.com/ZMMaliwa/xhosa-translate.git
cd xhosa-translate

# Backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
cd backend
export ANTHROPIC_API_KEY=...        # optional; without it you get glossary-only mode
python manage.py migrate            # creates the DB and loads the seed glossary
python manage.py runserver          # API on http://127.0.0.1:8000

# Frontend (second terminal)
cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api to Django
```

Run the tests with `cd backend && python -m pytest`.

To edit or delete glossary terms, create an admin user (`python manage.py createsuperuser`) and use `/admin/`.

## Deploy (Render)

`render.yaml` is a Render Blueprint. On Render, go to **New → Blueprint**, pick this repo, then add `AI_GATEWAY_API_KEY` (from Vercel → AI Gateway → API Keys), `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in the service's Environment tab. Set `DATABASE_URL` to a Postgres database so that added terms and history survive redeploys.

## About the glossary

The starter glossary (`backend/translator/seed_glossary.json`) holds about 50 common words and phrases (greetings, family, school, work, health). It's a starting point. Adding domain vocabulary, such as health, legal or tech terms, is where this tool becomes most useful.

## Ideas for what's next

- Bulk import of glossaries from CSV
- Use the corrections people make as feedback, to grow the glossary over time
- Add isiZulu and Sesotho with a separate glossary per language
- Compare the character n-gram search against multilingual embeddings on a small test set
