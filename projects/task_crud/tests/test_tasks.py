import sqlite3

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient
from task_crud import auth as task_auth
from task_crud import database as mongo_database
from task_crud import routes, store
from task_crud.app import app


@pytest.fixture
def bare_client(tmp_path, monkeypatch):
    mongo_client = AsyncMongoMockClient()
    monkeypatch.setattr(task_auth, "JWT_SECRET", "unit-test-task-crud-secret-value-32")
    monkeypatch.setattr(task_auth, "REGISTRATION_ENABLED", True)
    monkeypatch.setattr(mongo_database, "database", mongo_client["task_crud_test"])
    monkeypatch.setattr(routes, "database", mongo_database.database)
    monkeypatch.setattr(mongo_database, "_indexes_initialized", False)
    monkeypatch.setattr(store, "LEGACY_DB_PATH", tmp_path / "no_legacy_db.sqlite3")
    monkeypatch.setattr(store, "_legacy_migration_checked", False)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(bare_client: TestClient):
    register(bare_client, "admin", "test-admin-password")
    register(bare_client, "user", "test-user-password")
    return bare_client


def register(client: TestClient, username: str, password: str) -> dict:
    response = client.post(
        "/auth/register",
        json={"username": username, "password": password},
    )
    assert response.status_code == 201
    return response.json()


def login(client: TestClient, username: str, password: str) -> str:
    response = client.post(
        "/auth/login",
        json={"username": username, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_tasks_require_auth_and_only_admin_can_delete(client: TestClient):
    assert client.get("/tasks/").status_code == 401
    user_token = login(client, "user", "test-user-password")
    admin_token = login(client, "admin", "test-admin-password")

    created = client.post(
        "/tasks/",
        json={"title": "Write tests"},
        headers=auth(user_token),
    )
    assert created.status_code == 201
    user_task_id = created.json()["id"]

    assert client.delete(f"/tasks/{user_task_id}", headers=auth(user_token)).status_code == 403
    admin_task = client.post(
        "/tasks/",
        json={"title": "Admin task"},
        headers=auth(admin_token),
    ).json()
    assert client.delete(
        f"/tasks/{admin_task['id']}",
        headers=auth(admin_token),
    ).status_code == 204


def test_web_ui_and_static_assets_are_served(client: TestClient):
    assert client.get("/health").json() == {"service": "task-crud", "status": "healthy"}
    homepage = client.get("/")
    script = client.get("/static/app.js")
    favicon = client.get("/static/favicon.svg")

    assert homepage.status_code == 200
    assert "To Do" in homepage.text
    assert 'name="viewport"' in homepage.text
    assert 'localStorage.getItem("task-crud-theme") || "dark"' in homepage.text
    assert 'href="./"' in homepage.text
    assert script.status_code == 200
    assert "loadTasks" in script.text
    assert 'window.location.pathname === "/tasks"' in script.text
    assert 'window.location.pathname.startsWith("/tasks/")' in script.text
    assert 'fetch(`${API_BASE}${path}`' in script.text
    assert favicon.status_code == 200
    assert "<svg" in favicon.text


def test_vanilla_ui_dark_theme_and_react_ui_removal(client: TestClient):
    homepage = client.get("/")
    styles = client.get("/static/styles.css")

    assert homepage.status_code == 200
    assert "To Do" in homepage.text
    assert 'name="viewport"' in homepage.text
    assert "/react/" not in homepage.text
    assert client.get("/react/").status_code == 404
    assert styles.status_code == 200
    assert ':root[data-theme="dark"]' in styles.text
    assert "@media (max-width: 620px)" in styles.text


def test_login_response_includes_role(client: TestClient):
    response = client.post(
        "/auth/login",
        json={"username": "admin", "password": "test-admin-password"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "admin"


def test_missing_production_auth_settings_fail_closed(client: TestClient, monkeypatch):
    monkeypatch.setattr(task_auth, "JWT_SECRET", "")
    with pytest.raises(RuntimeError, match="TASK_CRUD_JWT_SECRET"):
        task_auth.validate_auth_configuration()


def test_registration_stores_passwords_in_mongo_and_assigns_first_admin(
    bare_client: TestClient,
):
    first = register(bare_client, "owner", "strong-owner-password")
    second = register(bare_client, "reader", "strong-reader-password")

    assert first["role"] == "admin"
    assert second["role"] == "user"
    assert login(bare_client, "owner", "strong-owner-password")
    assert login(bare_client, "reader", "strong-reader-password")
    assert bare_client.post(
        "/auth/login",
        json={"username": "owner", "password": "wrong-owner-password"},
    ).status_code == 401


def test_registration_can_be_disabled_after_initial_setup(
    client: TestClient,
    monkeypatch,
):
    monkeypatch.setattr(task_auth, "REGISTRATION_ENABLED", False)
    response = client.post(
        "/auth/register",
        json={"username": "new-user", "password": "another-strong-password"},
    )
    assert response.status_code == 403


def test_old_demo_credentials_are_rejected(client: TestClient):
    response = client.post(
        "/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert response.status_code == 401


def test_task_list_filters_before_paginating(client: TestClient):
    token = login(client, "user", "test-user-password")
    headers = auth(token)
    for title, task_status in [
        ("one", "todo"),
        ("two", "done"),
        ("three", "todo"),
    ]:
        response = client.post(
            "/tasks/",
            json={"title": title, "status": task_status},
            headers=headers,
        )
        assert response.status_code == 201

    response = client.get(
        "/tasks/?status=todo&page=2&page_size=1",
        headers=headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert data["total_pages"] == 2
    assert [task["title"] for task in data["items"]] == ["three"]


def test_task_lists_smart_views_due_dates_and_subtasks(client: TestClient):
    token = login(client, "user", "test-user-password")
    headers = auth(token)
    task_list = client.post(
        "/lists/",
        json={"name": "Weekend"},
        headers=headers,
    )
    assert task_list.status_code == 201
    list_id = task_list.json()["id"]

    created = client.post(
        "/tasks/",
        json={
            "title": "Plan a hike",
            "description": "Check the weather",
            "list_id": list_id,
            "due_date": "2027-01-03",
            "important": True,
            "my_day": True,
        },
        headers=headers,
    )
    assert created.status_code == 201
    task = created.json()
    assert task["due_date"] == "2027-01-03"
    assert task["important"] is True
    assert task["my_day"] is True

    for smart_view in ("my_day", "important", "planned"):
        response = client.get(
            f"/tasks/?view={smart_view}",
            headers=headers,
        )
        assert response.status_code == 200
        assert [item["id"] for item in response.json()["items"]] == [task["id"]]

    subtask = client.post(
        f"/tasks/{task['id']}/subtasks",
        json={"title": "Check the forecast"},
        headers=headers,
    )
    assert subtask.status_code == 201
    subtask_id = subtask.json()["id"]
    updated = client.patch(
        f"/tasks/{task['id']}/subtasks/{subtask_id}",
        json={"completed": True},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["completed"] is True

    persisted = client.get(f"/tasks/{task['id']}", headers=headers)
    assert persisted.status_code == 200
    assert persisted.json()["subtasks"][0]["completed"] is True


def test_existing_sqlite_tasks_are_migrated_once_to_mongodb(client: TestClient, tmp_path):
    legacy_db = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(legacy_db)
    connection.executescript(
        """
        CREATE TABLE task_lists (
            id INTEGER PRIMARY KEY, owner TEXT, name TEXT, is_default INTEGER
        );
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY, owner TEXT, list_id INTEGER, title TEXT,
            description TEXT, status TEXT, due_date TEXT, important INTEGER,
            my_day_date TEXT, created_at TEXT
        );
        CREATE TABLE subtasks (
            id INTEGER PRIMARY KEY, task_id INTEGER, title TEXT, completed INTEGER
        );
        INSERT INTO task_lists VALUES (1, 'user', 'Tasks', 1);
        INSERT INTO tasks VALUES (
            1, 'user', 1, 'Keep this task', 'Migrated from SQLite', 'todo',
            NULL, 1, NULL, '2026-03-01 10:00:00'
        );
        INSERT INTO subtasks VALUES (1, 1, 'Keep this step', 0);
        """
    )
    connection.close()
    store.LEGACY_DB_PATH = legacy_db
    store._legacy_migration_checked = False

    token = login(client, "user", "test-user-password")
    headers = auth(token)
    first_page = client.get("/tasks/", headers=headers).json()
    second_page = client.get("/tasks/", headers=headers).json()

    assert first_page["total"] == 1
    assert first_page == second_page
    task = first_page["items"][0]
    assert task["title"] == "Keep this task"
    assert task["important"] is True
    assert task["subtasks"][0]["title"] == "Keep this step"


def test_lists_and_tasks_are_private_to_the_authenticated_account(client: TestClient):
    user_token = login(client, "user", "test-user-password")
    admin_token = login(client, "admin", "test-admin-password")
    created = client.post(
        "/tasks/",
        json={"title": "Private user task"},
        headers=auth(user_token),
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    admin_tasks = client.get("/tasks/", headers=auth(admin_token)).json()
    assert admin_tasks["total"] == 0
    assert client.get(f"/tasks/{task_id}", headers=auth(admin_token)).status_code == 404


def test_custom_lists_can_be_renamed_and_only_empty_lists_deleted(client: TestClient):
    token = login(client, "user", "test-user-password")
    headers = auth(token)
    created = client.post("/lists/", json={"name": "Personal"}, headers=headers)
    list_id = created.json()["id"]
    renamed = client.put(
        f"/lists/{list_id}",
        json={"name": "Home"},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Home"

    task = client.post(
        "/tasks/",
        json={"title": "Call the dentist", "list_id": list_id},
        headers=headers,
    )
    assert task.status_code == 201
    assert client.delete(f"/lists/{list_id}", headers=headers).status_code == 409
    default_list = next(item for item in client.get("/lists/", headers=headers).json() if item["is_default"])
    assert client.delete(f"/lists/{default_list['id']}", headers=headers).status_code == 404

    empty_list = client.post("/lists/", json={"name": "Empty"}, headers=headers).json()
    assert client.delete(f"/lists/{empty_list['id']}", headers=headers).status_code == 204


@pytest.mark.parametrize("query", ["?page=0", "?page_size=0", "?page_size=101", "?status=invalid"])
def test_task_list_rejects_invalid_query_parameters(client: TestClient, query: str):
    token = login(client, "user", "test-user-password")
    assert client.get(f"/tasks/{query}", headers=auth(token)).status_code == 422
