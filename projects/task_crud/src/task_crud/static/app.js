const state = {
  token: localStorage.getItem("task-crud-token"),
  role: localStorage.getItem("task-crud-role"),
  authMode: "login",
  view: "all",
  listId: null,
  lists: [],
  page: 1,
  pageSize: 10,
  status: "",
  totalPages: 0,
  editingId: null
};

const API_BASE = window.location.pathname === "/tasks"
  || window.location.pathname.startsWith("/tasks/")
  ? "/tasks"
  : "";

const byId = (id) => document.getElementById(id);
const VIEW_TITLES = {
  all: "All tasks",
  my_day: "My Day",
  important: "Important",
  planned: "Planned",
  completed: "Completed"
};

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.token) headers.set("Authorization", `Bearer ${state.token}`);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_BASE}${path}`, {...options, headers});

  if (response.status === 401 && state.token) {
    signOut();
    throw new Error("Your session expired. Sign in again.");
  }
  if (!response.ok) {
    let detail = "Request failed.";
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      // Keep a useful message when a response has no JSON body.
    }
    throw new Error(detail);
  }
  if (response.status === 204) return null;
  return response.json();
}

function showMessage(message, isError = false) {
  const element = byId("app-message");
  element.textContent = message;
  element.classList.toggle("error", isError);
}

function setAuthenticated(isAuthenticated) {
  byId("login-view").hidden = isAuthenticated;
  byId("workspace").hidden = !isAuthenticated;
  byId("account").hidden = !isAuthenticated;
  if (isAuthenticated) {
    byId("account-name").textContent = `Signed in as ${state.role}`;
    byId("role-badge").textContent = `${state.role} access`;
  }
}

function setAuthMode(mode) {
  state.authMode = mode;
  const registering = mode === "register";
  byId("login-title").textContent = registering ? "Create your account" : "Sign in";
  byId("auth-submit").textContent = registering ? "Create account" : "Sign in";
  byId("auth-switch").textContent = registering ? "Back to sign in" : "Create account";
  byId("login-hint").textContent = registering
    ? "The first account becomes the admin. Account creation must be enabled by the owner."
    : "Sign in with your Task CRUD account.";
  byId("password").autocomplete = registering ? "new-password" : "current-password";
  byId("login-error").textContent = "";
}

function updateThemeButton() {
  const isDark = document.documentElement.dataset.theme === "dark";
  const button = byId("theme-toggle");
  button.textContent = isDark ? "Light mode" : "Dark mode";
  button.setAttribute("aria-pressed", String(isDark));
}

byId("theme-toggle").addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = nextTheme;
  localStorage.setItem("task-crud-theme", nextTheme);
  updateThemeButton();
});
updateThemeButton();

function signOut() {
  state.token = null;
  state.role = null;
  state.view = "all";
  state.listId = null;
  state.lists = [];
  state.page = 1;
  localStorage.removeItem("task-crud-token");
  localStorage.removeItem("task-crud-role");
  setAuthenticated(false);
  resetEditor();
}

function statusLabel(status) {
  return {todo: "To do", in_progress: "In progress", done: "Completed"}[status] || status;
}

function selectedListName(listId) {
  return state.lists.find((item) => item.id === listId)?.name || "Tasks";
}

function addButton(container, label, className, handler, ariaLabel = label) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `button ${className}`;
  button.textContent = label;
  button.setAttribute("aria-label", ariaLabel);
  button.addEventListener("click", handler);
  container.appendChild(button);
}

async function loadLists() {
  state.lists = await request("/lists/");
  renderLists();
  renderTaskListOptions();
}

function renderLists() {
  const container = byId("user-lists");
  container.replaceChildren();
  for (const list of state.lists) {
    const row = document.createElement("div");
    row.className = "list-nav-row";
    const button = document.createElement("button");
    button.type = "button";
    button.className = `list-nav-item${state.listId === list.id ? " selected" : ""}`;
    const icon = document.createElement("span");
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "▤";
    const label = document.createElement("span");
    label.className = "list-label";
    label.textContent = list.name;
    button.append(icon, label);
    button.addEventListener("click", () => {
      state.view = "all";
      state.listId = list.id;
      state.page = 1;
      updateNavigation();
      loadTasks();
    });
    row.appendChild(button);
    if (!list.is_default) {
      addButton(row, "Rename", "list-action", async () => {
        const name = window.prompt("Rename list", list.name);
        if (!name || !name.trim()) return;
        try {
          await request(`/lists/${list.id}`, {
            method: "PUT",
            body: JSON.stringify({name: name.trim()})
          });
          await loadLists();
          updateNavigation();
        } catch (error) {
          showMessage(error.message, true);
        }
      });
      addButton(row, "×", "list-action list-delete", async () => {
        if (!window.confirm(`Delete the empty list "${list.name}"?`)) return;
        try {
          await request(`/lists/${list.id}`, {method: "DELETE"});
          if (state.listId === list.id) {
            state.listId = null;
            state.view = "all";
          }
          await loadLists();
          updateNavigation();
          await loadTasks();
        } catch (error) {
          showMessage(error.message, true);
        }
      }, `Delete list ${list.name}`);
    }
    container.appendChild(row);
  }
}

function renderTaskListOptions() {
  const select = byId("task-list");
  const previous = select.value;
  select.replaceChildren();
  for (const list of state.lists) {
    const option = document.createElement("option");
    option.value = String(list.id);
    option.textContent = list.name;
    select.appendChild(option);
  }
  if (state.listId && state.lists.some((list) => list.id === state.listId)) {
    select.value = String(state.listId);
  } else if (previous && state.lists.some((list) => list.id === previous)) {
    select.value = previous;
  }
}

function updateNavigation() {
  document.querySelectorAll("#smart-views [data-view]").forEach((button) => {
    button.classList.toggle("selected", button.dataset.view === state.view && state.listId === null);
  });
  renderLists();
  byId("list-title").textContent = state.listId
    ? selectedListName(state.listId)
    : VIEW_TITLES[state.view];
  byId("page-title").textContent = state.view === "my_day" ? "My Day" : "My tasks";
}

function renderSubtasks(task, cell) {
  const section = document.createElement("div");
  section.className = "subtask-section";
  const disclosure = document.createElement("details");
  disclosure.className = "subtask-details";
  const summary = document.createElement("summary");
  summary.textContent = task.subtasks.length
    ? `Steps (${task.subtasks.length})`
    : "Add steps";
  disclosure.appendChild(summary);
  const list = document.createElement("div");
  list.className = "subtask-items";
  for (const subtask of task.subtasks) {
    const item = document.createElement("label");
    item.className = `subtask-item${subtask.completed ? " completed" : ""}`;
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = subtask.completed;
    checkbox.addEventListener("change", async () => {
      try {
        await request(`/tasks/${task.id}/subtasks/${subtask.id}`, {
          method: "PATCH",
          body: JSON.stringify({completed: checkbox.checked})
        });
        await loadTasks();
      } catch (error) {
        showMessage(error.message, true);
      }
    });
    const text = document.createElement("span");
    text.textContent = subtask.title;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "subtask-remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Remove subtask ${subtask.title}`);
    remove.addEventListener("click", async () => {
      try {
        await request(`/tasks/${task.id}/subtasks/${subtask.id}`, {method: "DELETE"});
        await loadTasks();
      } catch (error) {
        showMessage(error.message, true);
      }
    });
    item.append(checkbox, text, remove);
    list.appendChild(item);
  }
  const form = document.createElement("form");
  form.className = "subtask-form";
  const input = document.createElement("input");
  input.maxLength = 160;
  input.placeholder = "Add a step...";
  input.required = true;
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.textContent = "+ Add step";
  form.append(input, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await request(`/tasks/${task.id}/subtasks`, {
        method: "POST",
        body: JSON.stringify({title: input.value.trim()})
      });
      await loadTasks();
    } catch (error) {
      showMessage(error.message, true);
    }
  });
  const content = document.createElement("div");
  content.className = "subtask-content";
  content.append(list, form);
  disclosure.appendChild(content);
  section.appendChild(disclosure);
  cell.appendChild(section);
}

function renderTasks(tasks) {
  const rows = byId("task-rows");
  rows.replaceChildren();
  if (tasks.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 3;
    cell.className = "empty-cell";
    cell.textContent = "Nothing here yet. Add a task to get started.";
    row.appendChild(cell);
    rows.appendChild(row);
    return;
  }

  for (const task of tasks) {
    const row = document.createElement("tr");
    const details = document.createElement("td");
    details.className = "task-details";
    const title = document.createElement("span");
    title.className = `task-name${task.status === "done" ? " task-completed" : ""}`;
    const completed = document.createElement("input");
    completed.type = "checkbox";
    completed.className = "complete-check";
    completed.checked = task.status === "done";
    completed.setAttribute("aria-label", `Mark ${task.title} completed`);
    completed.addEventListener("change", async () => {
      try {
        await request(`/tasks/${task.id}`, {
          method: "PUT",
          body: JSON.stringify({status: completed.checked ? "done" : "todo"})
        });
        await loadTasks();
      } catch (error) {
        showMessage(error.message, true);
      }
    });
    const titleText = document.createElement("span");
    titleText.textContent = task.title;
    title.append(completed, titleText);
    details.appendChild(title);

    const meta = document.createElement("span");
    meta.className = "task-description task-meta";
    const metaParts = [selectedListName(task.list_id)];
    if (task.due_date) metaParts.push(`Due ${task.due_date}`);
    meta.textContent = `${task.description ? `${task.description} · ` : ""}${metaParts.join(" · ")}`;
    details.appendChild(meta);
    renderSubtasks(task, details);

    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `status status-${task.status}`;
    badge.textContent = statusLabel(task.status);
    statusCell.appendChild(badge);

    const actions = document.createElement("td");
    const actionGroup = document.createElement("div");
    actionGroup.className = "row-actions";
    addButton(
      actionGroup,
      task.important ? "★" : "☆",
      "button-icon",
      async () => updateTask(task, {important: !task.important}),
      task.important ? "Remove from Important" : "Mark important"
    );
    addButton(
      actionGroup,
      task.my_day ? "Today ✓" : "Today +",
      "button-quiet",
      async () => updateTask(task, {my_day: !task.my_day}),
      task.my_day ? "Remove from My Day" : "Add to My Day"
    );
    addButton(actionGroup, "Edit", "button-quiet", () => beginEdit(task));
    if (state.role === "admin") {
      addButton(actionGroup, "Delete", "button-danger", () => removeTask(task));
    }
    actions.appendChild(actionGroup);

    row.append(details, statusCell, actions);
    rows.appendChild(row);
  }
}

async function updateTask(task, changes) {
  try {
    await request(`/tasks/${task.id}`, {
      method: "PUT",
      body: JSON.stringify(changes)
    });
    await loadTasks();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function loadTasks() {
  showMessage("");
  const params = new URLSearchParams({
    page: String(state.page),
    page_size: String(state.pageSize),
    view: state.view
  });
  if (state.status) params.set("status", state.status);
  if (state.listId) params.set("list_id", String(state.listId));
  byId("task-count").textContent = "Loading...";

  try {
    const result = await request(`/tasks/?${params}`);
    renderTasks(result.items);
    state.totalPages = result.total_pages;
    byId("task-count").textContent = `${result.total} task${result.total === 1 ? "" : "s"}`;
    byId("page-info").textContent =
      `Page ${result.total_pages === 0 ? 1 : result.page} of ${Math.max(result.total_pages, 1)}`;
    byId("previous-page").disabled = state.page <= 1;
    byId("next-page").disabled =
      result.total_pages === 0 || state.page >= result.total_pages;
  } catch (error) {
    byId("task-count").textContent = "Could not load tasks";
    showMessage(error.message, true);
  }
}

function resetEditor() {
  state.editingId = null;
  byId("task-form").reset();
  byId("form-eyebrow").textContent = "NEW TASK";
  byId("form-title").textContent = "Add a task";
  byId("save-task").textContent = "Add task";
  byId("cancel-edit").hidden = true;
  renderTaskListOptions();
}

function beginEdit(task) {
  state.editingId = task.id;
  byId("task-title").value = task.title;
  byId("task-description").value = task.description;
  byId("task-list").value = String(task.list_id);
  byId("task-status").value = task.status;
  byId("task-due-date").value = task.due_date || "";
  byId("task-important").checked = task.important;
  byId("task-my-day").checked = task.my_day;
  byId("form-eyebrow").textContent = `EDIT TASK · #${task.id}`;
  byId("form-title").textContent = "Update task";
  byId("save-task").textContent = "Save changes";
  byId("cancel-edit").hidden = false;
  byId("task-title").focus();
  window.scrollTo({top: 0, behavior: "smooth"});
}

async function removeTask(task) {
  if (!window.confirm(`Delete "${task.title}"? This cannot be undone.`)) return;
  try {
    await request(`/tasks/${task.id}`, {method: "DELETE"});
    showMessage("Task deleted.");
    if (state.page > 1 && state.page > state.totalPages) state.page -= 1;
    await loadTasks();
  } catch (error) {
    showMessage(error.message, true);
  }
}

async function initializeWorkspace() {
  try {
    await loadLists();
    updateNavigation();
    await loadTasks();
  } catch (error) {
    showMessage(error.message, true);
  }
}

byId("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  byId("login-error").textContent = "";
  const button = event.currentTarget.querySelector('button[type="submit"]');
  button.disabled = true;
  try {
    const result = await request(state.authMode === "register" ? "/auth/register" : "/auth/login", {
      method: "POST",
      body: JSON.stringify({
        username: byId("username").value.trim(),
        password: byId("password").value
      })
    });
    state.token = result.access_token;
    state.role = result.role;
    localStorage.setItem("task-crud-token", state.token);
    localStorage.setItem("task-crud-role", state.role);
    state.page = 1;
    setAuthenticated(true);
    await initializeWorkspace();
  } catch (error) {
    byId("login-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

byId("auth-switch").addEventListener("click", () => {
  setAuthMode(state.authMode === "register" ? "login" : "register");
});
setAuthMode(state.authMode);

byId("task-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    title: byId("task-title").value.trim(),
    description: byId("task-description").value.trim(),
    list_id: byId("task-list").value,
    status: byId("task-status").value,
    due_date: byId("task-due-date").value || null,
    important: byId("task-important").checked,
    my_day: byId("task-my-day").checked
  };
  const isEditing = state.editingId !== null;
  try {
    await request(isEditing ? `/tasks/${state.editingId}` : "/tasks/", {
      method: isEditing ? "PUT" : "POST",
      body: JSON.stringify(payload)
    });
    showMessage(isEditing ? "Task updated." : "Task added.");
    resetEditor();
    state.page = 1;
    await loadTasks();
  } catch (error) {
    showMessage(error.message, true);
  }
});

byId("new-list-toggle").addEventListener("click", () => {
  byId("new-list-form").hidden = !byId("new-list-form").hidden;
  if (!byId("new-list-form").hidden) byId("new-list-name").focus();
});
byId("new-list-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    const list = await request("/lists/", {
      method: "POST",
      body: JSON.stringify({name: byId("new-list-name").value.trim()})
    });
    state.lists.push(list);
    state.view = "all";
    state.listId = list.id;
    state.page = 1;
    byId("new-list-form").reset();
    byId("new-list-form").hidden = true;
    updateNavigation();
    renderTaskListOptions();
    byId("task-list").value = String(list.id);
    await loadTasks();
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelectorAll("#smart-views [data-view]").forEach((button) => {
  button.addEventListener("click", () => {
    state.view = button.dataset.view;
    state.listId = null;
    state.page = 1;
    updateNavigation();
    loadTasks();
  });
});
byId("cancel-edit").addEventListener("click", resetEditor);
byId("logout").addEventListener("click", signOut);
byId("new-task-button").addEventListener("click", () => {
  resetEditor();
  byId("task-form").scrollIntoView({behavior: "smooth", block: "center"});
  byId("task-title").focus({preventScroll: true});
});
byId("status-filter").addEventListener("change", (event) => {
  state.status = event.target.value;
  state.page = 1;
  loadTasks();
});
byId("page-size").addEventListener("change", (event) => {
  state.pageSize = Number(event.target.value);
  state.page = 1;
  loadTasks();
});
byId("previous-page").addEventListener("click", () => {
  if (state.page > 1) {
    state.page -= 1;
    loadTasks();
  }
});
byId("next-page").addEventListener("click", () => {
  if (state.page < state.totalPages) {
    state.page += 1;
    loadTasks();
  }
});

if (state.token && state.role) {
  setAuthenticated(true);
  initializeWorkspace();
} else {
  setAuthenticated(false);
}
