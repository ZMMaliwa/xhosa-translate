import json

import pytest
from rest_framework.test import APIClient

from translator import services
from translator.models import GlossaryTerm, Translation


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "AI_GATEWAY_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    services.invalidate_index()


@pytest.mark.django_db
def test_seed_glossary_is_loaded():
    assert GlossaryTerm.objects.filter(xhosa="enkosi", english="thank you").exists()


@pytest.mark.django_db
def test_translate_without_ai_returns_glossary_matches(client):
    r = client.post("/api/translate/", {"text": "Enkosi utitshala", "direction": "xh-en"}, format="json")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "glossary-only"
    assert {t["xhosa"] for t in body["terms"]} >= {"enkosi", "utitshala"}
    assert Translation.objects.count() == 1


@pytest.mark.django_db
def test_translate_with_ai_uses_glossary_in_prompt(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    seen = {}

    def fake_llm(system, user):
        seen["user"] = user
        return 'Sure: {"translation": "Thank you, teacher", "notes": [], "confidence": "high"}'

    monkeypatch.setattr(services, "_call_llm", fake_llm)
    r = client.post("/api/translate/", {"text": "Enkosi utitshala", "direction": "xh-en"}, format="json")
    body = r.json()
    assert body["mode"] == "ai"
    assert body["translation"] == "Thank you, teacher"
    assert "utitshala | English: teacher" in seen["user"]


@pytest.mark.django_db
def test_bad_ai_reply_falls_back_to_glossary(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(services, "_call_llm", lambda s, u: "not json")
    body = client.post("/api/translate/", {"text": "Enkosi", "direction": "xh-en"}, format="json").json()
    assert body["mode"] == "glossary-only"
    assert "AI translation failed" in body["notes"][0]


@pytest.mark.django_db
def test_validation(client):
    r = client.post("/api/translate/", {"text": "", "direction": "fr-en"}, format="json")
    assert r.status_code == 400
    assert set(r.json()) == {"text", "direction"}


@pytest.mark.django_db
def test_added_term_is_used_immediately(client):
    r = client.post(
        "/api/glossary/",
        {"xhosa": "iwebhusayithi", "english": "website", "domain": "tech"},
        format="json",
    )
    assert r.status_code == 201
    body = client.post("/api/translate/", {"text": "My website", "direction": "en-xh"}, format="json").json()
    assert "iwebhusayithi" in {t["xhosa"] for t in body["terms"]}


@pytest.mark.django_db
def test_glossary_search(client):
    results = client.get("/api/glossary/?q=school").json()["results"]
    assert [t["xhosa"] for t in results] == ["isikolo"]


def test_parse_model_json_normalises_fields():
    data = services.parse_model_json(json.dumps({"translation": "x", "notes": "one", "confidence": "?"}))
    assert data["notes"] == ["one"] and data["confidence"] == "medium"


@pytest.mark.django_db
def test_gateway_falls_back_to_next_model(client, monkeypatch):
    import httpx

    monkeypatch.setenv("AI_GATEWAY_API_KEY", "k")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        if len(calls) == 1:
            return httpx.Response(403, text="model not available")
        content = json.dumps({"translation": "Thank you", "notes": [], "confidence": "high"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    real_client = httpx.Client
    monkeypatch.setattr(
        services.httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler))
    )
    body = client.post("/api/translate/", {"text": "Enkosi", "direction": "xh-en"}, format="json").json()
    assert body["mode"] == "ai" and body["translation"] == "Thank you"
    assert len(calls) == 2 and calls[0] != calls[1]


@pytest.mark.django_db
def test_free_model_is_used_by_default(client, monkeypatch):
    from translator import mt

    monkeypatch.setattr(mt, "is_available", lambda direction=None: True)
    monkeypatch.setattr(mt, "translate", lambda text, direction: "Thank you, teacher.")
    body = client.post("/api/translate/", {"text": "Enkosi utitshala", "direction": "xh-en"}, format="json").json()
    assert body["mode"] == "mt"
    assert body["translation"] == "Thank you, teacher."
    assert body["notes"] == []  # both glossary words were used


@pytest.mark.django_db
def test_glossary_check_flags_unused_terms(client, monkeypatch):
    from translator import mt

    monkeypatch.setattr(mt, "is_available", lambda direction=None: True)
    monkeypatch.setattr(mt, "translate", lambda text, direction: "Thanks, educator.")
    body = client.post("/api/translate/", {"text": "Enkosi utitshala", "direction": "xh-en"}, format="json").json()
    assert body["mode"] == "mt"
    assert any('"utitshala" is usually "teacher"' in n for n in body["notes"])


@pytest.mark.django_db
def test_model_crash_falls_back_to_glossary(client, monkeypatch):
    from translator import mt

    def boom(text, direction):
        raise RuntimeError("bad model")

    monkeypatch.setattr(mt, "is_available", lambda direction=None: True)
    monkeypatch.setattr(mt, "translate", boom)
    body = client.post("/api/translate/", {"text": "Enkosi", "direction": "xh-en"}, format="json").json()
    assert body["mode"] == "glossary-only"
    assert "Translation model failed" in body["notes"][0]


def test_health_reports_engine(client):
    body = client.get("/api/health/").json()
    assert body["engine"] in ("ai", "opus-mt", "glossary")


def test_health_check_is_never_throttled(client):
    for _ in range(80):  # more than the 60/hour anonymous limit
        assert client.get("/api/health/").status_code == 200


@pytest.mark.django_db
def test_glossary_check_accepts_correct_inflections(client, monkeypatch):
    # Real OPUS-MT output: locative "esikolweni" and vocative "titshala" are correct forms.
    from translator import mt

    monkeypatch.setattr(mt, "is_available", lambda direction=None: True)
    monkeypatch.setattr(mt, "translate", lambda t, d: "Abantwana baya esikolweni. Enkosi, titshala.")
    body = client.post(
        "/api/translate/",
        {"text": "The children are going to school. Thank you, teacher.", "direction": "en-xh"},
        format="json",
    ).json()
    assert body["notes"] == []
