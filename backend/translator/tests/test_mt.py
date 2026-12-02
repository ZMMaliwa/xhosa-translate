from translator import mt


def test_split_sentences():
    assert mt.split_sentences("Molo! Unjani?\nNdiphilile.  ") == ["Molo!", "Unjani?", "Ndiphilile."]


def test_missing_models_are_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(mt, "MODELS_DIR", tmp_path)
    assert mt.is_available("xh-en") is False
