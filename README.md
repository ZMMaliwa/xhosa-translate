# isiXhosa ⇄ English AI Translator

A **free, open-source** isiXhosa ⇄ English translator. It runs the Helsinki-NLP **OPUS-MT** neural translation models inside the app (no paid API) and checks every translation against a curated **isiXhosa glossary**. A **vector search** finds the right glossary words even when they carry different prefixes and suffixes.

**Live demo:** https://xhosa-translate.onrender.com (free hosting, so the first load after a quiet spell can take ~50 seconds)

![screenshot](docs/screenshot.png)

## Features

- **Translate both ways** between isiXhosa and English with neural machine translation that costs nothing to run
- **Glossary checking:** if the model doesn't use an approved glossary word, the app points it out (e.g. *"utitshala" is usually "teacher"*)
- **Handles isiXhosa word changes:** *abantwana*, *bantwana* and *umntwana* all find each other, and the locative *esikolweni* ("at school") finds *isikolo*
- **Editable glossary:** add terms in the UI and they are used in the very next translation
- **Keeps working:** if the model fails, it shows the glossary matches instead of an error
- **Optional LLM:** add an Anthropic, OpenAI or AI Gateway key to translate with a large language model instead (glossary put into the prompt, RAG)
- **Rate-limited public API**

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.13, Django 6, Django REST Framework |
| Retrieval | Character n-gram TF-IDF vectors with cosine similarity, in pure Python |
| Translation | Helsinki-NLP OPUS-MT (MarianMT) models, quantised to int8 and run with CTranslate2 + SentencePiece |
| Optional LLM | Anthropic, OpenAI or Vercel AI Gateway; JSON output that is checked before use |
| Frontend | React 19, TypeScript, Vite |
| Database | SQLite locally, PostgreSQL in production (`DATABASE_URL`) |
| Testing / CI | pytest + pytest-django; GitHub Actions for tests and the frontend build, plus a workflow that converts the models and publishes them as a release |
| Hosting | Render (one web service; Django serves the built React app through WhiteNoise) |

## How it works

```
React UI ──POST /api/translate/──► Django REST view
                                   │
                                   ├─ retrieval.py  split the text into words and word pairs,
                                   │                build character n-gram vectors,
                                   │                cosine-match them against the glossary
                                   ├─ mt.py         split into sentences → SentencePiece → OPUS-MT
                                   │                (CTranslate2, int8) → detokenise
                                   ├─ services.py   check the translation against the glossary terms
                                   │                (paid LLM only if a key is set; glossary-only if the model fails)
                                   └─ models.py     save the translation and the terms used
```

### Why character n-grams?

isiXhosa is **agglutinative**: one root takes many prefixes and suffixes, such as *umntwana* (child), *abantwana* (children) and *ngabantwana* (by the children). Matching whole words would miss most of these. Instead, each word is split into overlapping 3–5 character pieces (`<um`, `ntwa`, `twana>` …) and weighted with TF-IDF, so words that share a root score as similar.

Three refinements keep the matches accurate:
- **Each word is searched on its own**, as well as each two-word phrase. Searching the whole sentence as one vector would bury short terms.
- **A locative rule** turns *e-…-(w)eni* back into the noun, so *esikolweni* becomes *sikolo* and matches *isikolo*.
- **Filters:** English stopwords are ignored, two-word phrases must score at least 0.75, and for each word only matches close to its best match are kept.

I wrote it in plain Python rather than calling an embeddings API. A glossary of a few thousand terms fits easily in memory, and this way the search is free, fast, works offline and needs no other service. Each server process rebuilds its index when the glossary's signature (row count + latest edit time) changes.

### Why OPUS-MT + CTranslate2?

- **Free and open:** the OPUS-MT models (CC-BY 4.0) are trained on public parallel text, so there are no per-request costs or API keys.
- **Fits a free server:** CTranslate2 with int8 quantisation makes each model about 4x smaller and faster than the original PyTorch version. Both directions fit in Render's free 512 MB of memory, and the app needs neither PyTorch nor Transformers at runtime.
- **Converted once, in CI:** the `Build translation models` GitHub Actions workflow downloads the models from Hugging Face, converts them, runs a quick test translation, and publishes them as a GitHub Release asset. At deploy time `scripts/fetch_models.py` downloads that file using the standard library only.

The trade-off: OPUS-MT is weaker than a large language model on informal or very long text, which is why the glossary check and the optional LLM mode exist.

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
python scripts/fetch_models.py      # downloads the free translation models (~160 MB)
python manage.py migrate            # creates the DB and loads the seed glossary
python manage.py runserver          # API on http://127.0.0.1:8000

# Frontend (second terminal)
cd frontend && npm install && npm run dev   # http://localhost:5173, proxies /api to Django
```

Run the tests with `cd backend && python -m pytest`.

To edit or delete glossary terms, create an admin user (`python manage.py createsuperuser`) and use `/admin/`.

## Deploy (Render)

`render.yaml` is a Render Blueprint. On Render, go to **New → Blueprint** and pick this repo. The build downloads the translation models, and nothing needs to be paid for. To use an LLM instead, add `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `AI_GATEWAY_API_KEY` in the service's Environment tab. Set `DATABASE_URL` to a Postgres database so that added terms and history survive redeploys.

## About the glossary

The starter glossary (`backend/translator/seed_glossary.json`) holds about 50 common words and phrases (greetings, family, school, work, health). It's a starting point. Adding domain vocabulary, such as health, legal or tech terms, is where this tool becomes most useful.

## Ideas for what's next

- Bulk import of glossaries from CSV
- Use the corrections people make as feedback, to grow the glossary over time
- Add isiZulu and Sesotho with a separate glossary per language
- Compare the character n-gram search against multilingual embeddings on a small test set

## Credits

Translation models: [Helsinki-NLP/opus-mt-xh-en](https://huggingface.co/Helsinki-NLP/opus-mt-xh-en) and [opus-mt-en-xh](https://huggingface.co/Helsinki-NLP/opus-mt-en-xh) by the Language Technology Research Group at the University of Helsinki (CC-BY 4.0).
