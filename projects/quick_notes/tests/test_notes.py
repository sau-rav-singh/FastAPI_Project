from copy import deepcopy
from types import SimpleNamespace

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError
from quick_notes import auth, store
from quick_notes.app import app


class MemoryCursor:
    def __init__(self, documents: list[dict]):
        self.documents = documents

    def sort(self, fields: list[tuple[str, int]]):
        for field, direction in reversed(fields):
            self.documents.sort(
                key=lambda item: str(item[field]) if field == "_id" else item[field],
                reverse=direction < 0,
            )
        return self

    async def to_list(self, length: int | None = None) -> list[dict]:
        return deepcopy(self.documents if length is None else self.documents[:length])


class MemoryCollection:
    def __init__(self, *, unique_field: str | None = None):
        self.documents: list[dict] = []
        self.unique_field = unique_field

    async def create_index(self, keys, unique: bool = False):
        return "index"

    async def insert_one(self, document: dict):
        if self.unique_field and any(
            item[self.unique_field] == document[self.unique_field]
            for item in self.documents
        ):
            raise DuplicateKeyError("duplicate key")
        inserted = deepcopy(document)
        inserted["_id"] = ObjectId()
        self.documents.append(inserted)
        return SimpleNamespace(inserted_id=inserted["_id"])

    async def find_one(self, query: dict, projection: dict | None = None):
        for document in self.documents:
            if all(document.get(field) == value for field, value in query.items()):
                result = deepcopy(document)
                if projection and projection.get("_id") == 0:
                    result.pop("_id", None)
                return result
        return None

    def find(self, query: dict):
        documents = [
            deepcopy(document)
            for document in self.documents
            if all(document.get(field) == value for field, value in query.items())
        ]
        return MemoryCursor(documents)

    async def find_one_and_update(self, query: dict, update: dict, return_document):
        for document in self.documents:
            if all(document.get(field) == value for field, value in query.items()):
                document.update(deepcopy(update["$set"]))
                return deepcopy(document)
        return None

    async def delete_one(self, query: dict):
        for index, document in enumerate(self.documents):
            if all(document.get(field) == value for field, value in query.items()):
                self.documents.pop(index)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


@pytest.fixture
def client(monkeypatch):
    users = MemoryCollection(unique_field="username")
    notes = MemoryCollection()
    monkeypatch.setattr(auth, "JWT_SECRET", "unit-test-quick-notes-secret-value-32")
    monkeypatch.setattr(auth, "REGISTRATION_ENABLED", True)

    async def initialize_fake_database():
        return None

    monkeypatch.setattr(store, "users_collection", lambda: users)
    monkeypatch.setattr(store, "notes_collection", lambda: notes)
    monkeypatch.setattr(store, "initialize_database", initialize_fake_database)
    with TestClient(app) as test_client:
        yield test_client


def register(client: TestClient, username: str) -> str:
    response = client.post(
        "/auth/register",
        json={"username": username, "password": "thoughtful-pass-1"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_accounts_notes_and_views_are_private_and_persistent(client: TestClient):
    token = register(client, "alex")
    other_token = register(client, "sam")
    user_headers = headers(token)

    created = client.post(
        "/api/notes/",
        json={"title": "Weekend ideas", "content": "Go for a walk", "color": "lavender"},
        headers=user_headers,
    )
    assert created.status_code == 201
    note = created.json()
    assert note["pinned"] is False
    assert note["archived"] is False

    updated = client.put(
        f"/api/notes/{note['id']}",
        json={"pinned": True},
        headers=user_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["pinned"] is True
    assert client.get("/api/notes/", headers=headers(other_token)).json() == []
    assert client.get("/api/notes/").status_code == 401

    archived = client.put(
        f"/api/notes/{note['id']}",
        json={"archived": True},
        headers=user_headers,
    )
    assert archived.status_code == 200
    assert client.get("/api/notes/", headers=user_headers).json() == []
    assert client.get("/api/notes/?archived=true", headers=user_headers).json()[0]["id"] == note["id"]
    assert client.delete(f"/api/notes/{note['id']}", headers=headers(other_token)).status_code == 404


def test_registration_validation_and_duplicate_username(client: TestClient):
    assert client.post(
        "/auth/register",
        json={"username": "ab", "password": "thoughtful-pass-1"},
    ).status_code == 422
    assert client.post(
        "/auth/register",
        json={"username": "alex", "password": "short"},
    ).status_code == 422
    register(client, "alex")
    authenticated = client.post(
        "/auth/login",
        json={"username": "alex", "password": "thoughtful-pass-1"},
    )
    assert authenticated.status_code == 200
    assert authenticated.json()["username"] == "alex"
    assert client.post(
        "/auth/register",
        json={"username": "alex", "password": "thoughtful-pass-1"},
    ).status_code == 409
    assert client.post(
        "/auth/login",
        json={"username": "alex", "password": "wrong-password"},
    ).status_code == 401
    note = client.post(
        "/api/notes/",
        json={"title": "Keep this"},
        headers=headers(authenticated.json()["access_token"]),
    ).json()
    assert client.put(
        f"/api/notes/{note['id']}",
        json={"title": None},
        headers=headers(authenticated.json()["access_token"]),
    ).status_code == 422


def test_registration_is_disabled_when_not_explicitly_enabled(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(auth, "REGISTRATION_ENABLED", False)
    response = client.post(
        "/auth/register",
        json={"username": "alex", "password": "thoughtful-pass-1"},
    )
    assert response.status_code == 403


def test_missing_jwt_secret_fails_closed(client: TestClient, monkeypatch):
    monkeypatch.setattr(auth, "JWT_SECRET", "")
    with pytest.raises(RuntimeError, match="QUICK_NOTES_JWT_SECRET"):
        auth.validate_auth_configuration()


def test_homepage_and_static_ui_are_served(client: TestClient):
    homepage = client.get("/")
    script = client.get("/static/app.js")
    styles = client.get("/static/styles.css")
    favicon = client.get("/static/favicon.svg")
    assert homepage.status_code == 200
    assert "Quick Notes" in homepage.text
    assert 'localStorage.getItem("quick-notes-theme-v2") === "light" ? "light" : "dark"' in homepage.text
    assert "data-theme-toggle" in homepage.text
    assert script.status_code == 200
    assert "loadNotes" in script.text
    assert "applyTheme" in script.text
    assert styles.status_code == 200
    assert "@media (max-width: 760px)" in styles.text
    assert ':root[data-theme="dark"]' in styles.text
    assert favicon.status_code == 200
    assert "<svg" in favicon.text
