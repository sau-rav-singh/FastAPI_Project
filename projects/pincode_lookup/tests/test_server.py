from pincode_lookup import server


def test_reloader_is_disabled_by_default(monkeypatch):
    options = {}
    monkeypatch.delenv("RELOAD", raising=False)
    monkeypatch.setattr(server.uvicorn, "run", lambda *args, **kwargs: options.update(kwargs))

    server.main()

    assert options["reload"] is False


def test_reloader_can_be_enabled_for_development(monkeypatch):
    options = {}
    monkeypatch.setenv("RELOAD", "true")
    monkeypatch.setattr(server.uvicorn, "run", lambda *args, **kwargs: options.update(kwargs))

    server.main()

    assert options["reload"] is True
