const COLORS = ["yellow", "pink", "blue", "green", "lavender"];
const state = {
  token: localStorage.getItem("quick-notes-token"),
  username: localStorage.getItem("quick-notes-username") || "",
  theme: localStorage.getItem("quick-notes-theme-v2") === "light" ? "light" : "dark",
  authMode: "register",
  view: "notes",
  notes: [],
  archivedCount: 0,
  activeNote: null,
  saveTimer: null,
  toastTimer: null
};

const $ = (selector) => document.querySelector(selector);
const authScreen = $("#auth-screen");
const appShell = $("#app-shell");
const editorBackdrop = $("#editor-backdrop");
const notesGrid = $("#notes-grid");

function applyTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = state.theme;
  document.querySelector('meta[name="theme-color"]').content = state.theme === "dark" ? "#19181e" : "#f8f7f4";
  localStorage.setItem("quick-notes-theme-v2", state.theme);
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    const nextTheme = state.theme === "dark" ? "light" : "dark";
    button.textContent = state.theme === "dark" ? "☼" : "☾";
    button.setAttribute("aria-label", `Switch to ${nextTheme} mode`);
    button.title = `Switch to ${nextTheme} mode`;
    button.setAttribute("aria-pressed", String(state.theme === "dark"));
  });
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.token) headers.set("Authorization", `Bearer ${state.token}`);
  if (options.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, {...options, headers});
  if (response.status === 401 && state.token) {
    signOut();
    throw new Error("Your session expired. Sign in again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Something went wrong. Please try again.");
  }
  return response.status === 204 ? null : response.json();
}

function setAuthMode(mode) {
  state.authMode = mode;
  $("#auth-submit").innerHTML = mode === "register"
    ? 'Create your space <span aria-hidden="true">→</span>'
    : 'Welcome back <span aria-hidden="true">→</span>';
  $("#auth-switch-copy").textContent = mode === "register"
    ? "Already have a space?"
    : "New to Quick Notes?";
  $("#auth-switch").textContent = mode === "register" ? "Sign in" : "Create an account";
  $("#password").autocomplete = mode === "register" ? "new-password" : "current-password";
  $("#auth-error").textContent = "";
}

function showWorkspace() {
  authScreen.hidden = true;
  appShell.hidden = false;
  $("#account-name").textContent = state.username;
  $("#avatar").textContent = state.username.charAt(0).toUpperCase();
  loadNotes();
  loadArchiveCount();
}

function signOut() {
  localStorage.removeItem("quick-notes-token");
  localStorage.removeItem("quick-notes-username");
  state.token = null;
  state.username = "";
  state.notes = [];
  state.activeNote = null;
  appShell.hidden = true;
  authScreen.hidden = false;
  editorBackdrop.hidden = true;
  $("#password").value = "";
}

function notify(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.remove("visible"), 2500);
}

function displayDate(value) {
  const date = new Date(value);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return "Today";
  return new Intl.DateTimeFormat(undefined, {month: "short", day: "numeric"}).format(date);
}

function updateViewLabels() {
  const labels = {
    notes: ["All notes", "Your thoughts,", "A little place for everything on your mind.", "at a glance."],
    pinned: ["Pinned", "Keep close,", "The things you want to find in a heartbeat.", "the good stuff."],
    archive: ["Archive", "Tucked away,", "A quiet corner for notes you may need again.", "not forgotten."]
  };
  const [label, heading, subtitle, secondLine] = labels[state.view];
  $("#view-label").textContent = label;
  $("#page-title").innerHTML = `${escapeHtml(heading)}<br><em>${escapeHtml(secondLine)}</em>`;
  $("#page-subtitle").textContent = subtitle;
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.view === state.view);
  });
}

async function loadNotes() {
  if (!state.token) return;
  try {
    state.notes = await api(`/api/notes/?archived=${state.view === "archive"}`);
    renderNotes();
  } catch (error) {
    notify(error.message);
  }
}

async function loadArchiveCount() {
  try {
    const archived = await api("/api/notes/?archived=true");
    state.archivedCount = archived.length;
    renderCounts();
  } catch (error) {
    notify(error.message);
  }
}

function renderCounts() {
  const active = state.view === "archive" ? state.archivedCount : state.notes.length;
  $("#all-count").textContent = state.view === "archive" ? "—" : state.notes.length;
  $("#pinned-count").textContent = state.notes.filter((note) => note.pinned).length;
  $("#archive-count").textContent = state.archivedCount;
  $("#footer-count").textContent = `${active} ${active === 1 ? "note" : "notes"}`;
}

function renderNotes() {
  updateViewLabels();
  renderCounts();
  const query = $("#search").value.trim().toLowerCase();
  const visible = state.notes.filter((note) => {
    const matchesText = `${note.title}\n${note.content}`.toLowerCase().includes(query);
    return matchesText && (state.view !== "pinned" || note.pinned);
  });
  notesGrid.innerHTML = visible.map((note) => `
    <article class="note-card note-${note.color}" data-note-id="${note.id}" tabindex="0" role="button" aria-label="Open note ${escapeHtml(note.title || "Untitled note")}">
      <div class="note-card-head">
        <span class="note-date">${escapeHtml(displayDate(note.updated_at))}</span>
        <div class="note-card-actions">
          ${state.view === "archive" ? "" : `<button class="card-action card-pin ${note.pinned ? "is-pinned" : ""}" type="button" data-action="pin" aria-label="${note.pinned ? "Unpin" : "Pin"} note" title="${note.pinned ? "Unpin" : "Pin"} note">⌖</button>`}
          ${state.view === "archive" ? "" : `<button class="card-action" type="button" data-action="archive" aria-label="Archive note" title="Archive note">▱</button>`}
        </div>
      </div>
      <h2>${escapeHtml(note.title || "Untitled note")}</h2>
      <p class="note-preview">${escapeHtml(note.content || "A little space for a new thought...")}</p>
      <div class="note-card-foot"><span>${note.pinned && state.view !== "archive" ? "Pinned · " : ""}Edited ${escapeHtml(displayDate(note.updated_at).toLowerCase())}</span><span aria-hidden="true">↗</span></div>
    </article>`).join("");
  const empty = visible.length === 0;
  $("#empty-state").hidden = !empty;
  notesGrid.hidden = empty;
  $("#empty-title").textContent = query
    ? "No notes found."
    : state.view === "archive" ? "Nothing tucked away yet." : state.view === "pinned" ? "Pin a note to keep it close." : "A fresh page, just for you.";
  $("#empty-copy").textContent = query
    ? "Try another search or a different little word."
    : state.view === "archive" ? "Archived notes will be waiting here whenever you need them." : "Start with a thought, a tiny plan, or anything you want to remember.";
  $("#empty-create").hidden = state.view === "archive" || state.view === "pinned" || Boolean(query);
}

async function createNote() {
  try {
    const note = await api("/api/notes/", {
      method: "POST",
      body: JSON.stringify({color: COLORS[Math.floor(Math.random() * COLORS.length)]})
    });
    state.notes.unshift(note);
    renderNotes();
    openEditor(note);
  } catch (error) {
    notify(error.message);
  }
}

function openEditor(note) {
  state.activeNote = {...note};
  editorBackdrop.hidden = false;
  document.body.style.overflow = "hidden";
  $("#editor-title").value = note.title;
  $("#editor-content").value = note.content;
  $("#save-state").textContent = "Saved";
  setEditorColor(note.color);
  $("#editor-pin").classList.toggle("is-active", note.pinned);
  $("#editor-pin").innerHTML = `<span>⌖</span> ${note.pinned ? "Pinned" : "Pin"}`;
  $("#editor-archive").innerHTML = `<span>▱</span> ${note.archived ? "Unarchive" : "Archive"}`;
  setTimeout(() => $("#editor-title").focus(), 20);
}

function closeEditor() {
  if (state.saveTimer) {
    clearTimeout(state.saveTimer);
    state.saveTimer = null;
    saveActiveNote();
  }
  editorBackdrop.hidden = true;
  document.body.style.overflow = "";
  state.activeNote = null;
}

function setEditorColor(color) {
  if (!COLORS.includes(color)) return;
  state.activeNote.color = color;
  $(".note-editor").style.setProperty("--editor-color", `var(--note-${color})`);
  document.querySelectorAll(".color-choice").forEach((button) => {
    button.classList.toggle("selected", button.dataset.color === color);
  });
}

function scheduleSave() {
  if (!state.activeNote) return;
  state.activeNote.title = $("#editor-title").value;
  state.activeNote.content = $("#editor-content").value;
  $("#save-state").textContent = "Saving…";
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(() => saveActiveNote(), 450);
}

async function saveActiveNote() {
  if (!state.activeNote) return;
  const draft = {...state.activeNote};
  try {
    const saved = await api(`/api/notes/${draft.id}`, {
      method: "PUT",
      body: JSON.stringify({
        title: draft.title,
        content: draft.content,
        color: draft.color,
        pinned: draft.pinned,
        archived: draft.archived
      })
    });
    state.notes = state.notes.map((note) => note.id === saved.id ? saved : note);
    if (state.activeNote && state.activeNote.id === saved.id) $("#save-state").textContent = "Saved";
    renderNotes();
  } catch (error) {
    $("#save-state").textContent = "Not saved";
    notify(error.message);
  }
}

async function updateNote(note, changes) {
  try {
    const updated = await api(`/api/notes/${note.id}`, {
      method: "PUT",
      body: JSON.stringify(changes)
    });
    state.notes = state.notes.map((item) => item.id === updated.id ? updated : item);
    if (state.activeNote && state.activeNote.id === updated.id) {
      state.activeNote = {...state.activeNote, ...updated};
      $("#editor-pin").classList.toggle("is-active", updated.pinned);
      $("#editor-pin").innerHTML = `<span>⌖</span> ${updated.pinned ? "Pinned" : "Pin"}`;
      $("#editor-archive").innerHTML = `<span>▱</span> ${updated.archived ? "Unarchive" : "Archive"}`;
    }
    renderNotes();
    if (changes.archived !== undefined) {
      await loadNotes();
      loadArchiveCount();
    }
    return updated;
  } catch (error) {
    notify(error.message);
    return null;
  }
}

async function deleteActiveNote() {
  if (!state.activeNote || !window.confirm("Delete this note for good?")) return;
  const id = state.activeNote.id;
  clearTimeout(state.saveTimer);
  state.saveTimer = null;
  try {
    await api(`/api/notes/${id}`, {method: "DELETE"});
    state.notes = state.notes.filter((note) => note.id !== id);
    closeEditor();
    renderNotes();
    notify("Note deleted.");
  } catch (error) {
    notify(error.message);
  }
}

$("#auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("#auth-error").textContent = "";
  const credentials = {
    username: $("#username").value.trim().toLowerCase(),
    password: $("#password").value
  };
  try {
    const result = await fetch(`/auth/${state.authMode === "register" ? "register" : "login"}`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(credentials)
    });
    const body = await result.json();
    if (!result.ok) throw new Error(body.detail || "Unable to sign in.");
    state.token = body.access_token;
    state.username = body.username;
    localStorage.setItem("quick-notes-token", state.token);
    localStorage.setItem("quick-notes-username", state.username);
    showWorkspace();
  } catch (error) {
    $("#auth-error").textContent = error.message;
  }
});

$("#auth-switch").addEventListener("click", () => {
  setAuthMode(state.authMode === "register" ? "login" : "register");
});
document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
  button.addEventListener("click", () => {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });
});
$("#new-note-side").addEventListener("click", createNote);
$("#new-note-top").addEventListener("click", createNote);
$("#empty-create").addEventListener("click", createNote);
$("#sign-out").addEventListener("click", signOut);
$("#mobile-sign-out").addEventListener("click", signOut);
$("#search").addEventListener("input", renderNotes);
$("#close-editor").addEventListener("click", closeEditor);
$("#editor-title").addEventListener("input", scheduleSave);
$("#editor-content").addEventListener("input", scheduleSave);

document.querySelectorAll(".nav-item").forEach((item) => {
  item.addEventListener("click", () => {
    state.view = item.dataset.view;
    $("#search").value = "";
    updateViewLabels();
    loadNotes();
  });
});

document.querySelectorAll(".color-choice").forEach((button) => {
  button.addEventListener("click", () => {
    setEditorColor(button.dataset.color);
    scheduleSave();
  });
});

$("#editor-pin").addEventListener("click", () => {
  if (!state.activeNote) return;
  const pinned = !state.activeNote.pinned;
  state.activeNote.pinned = pinned;
  $("#editor-pin").classList.toggle("is-active", pinned);
  $("#editor-pin").innerHTML = `<span>⌖</span> ${pinned ? "Pinned" : "Pin"}`;
  scheduleSave();
});

$("#editor-archive").addEventListener("click", async () => {
  if (!state.activeNote) return;
  const archived = !state.activeNote.archived;
  state.activeNote.archived = archived;
  state.activeNote.title = $("#editor-title").value;
  state.activeNote.content = $("#editor-content").value;
  clearTimeout(state.saveTimer);
  state.saveTimer = null;
  const updated = await updateNote(state.activeNote, {
    title: state.activeNote.title,
    content: state.activeNote.content,
    color: state.activeNote.color,
    pinned: state.activeNote.pinned,
    archived
  });
  if (updated) closeEditor();
});
$("#editor-delete").addEventListener("click", deleteActiveNote);

notesGrid.addEventListener("click", async (event) => {
  const card = event.target.closest(".note-card");
  if (!card) return;
  const note = state.notes.find((item) => String(item.id) === card.dataset.noteId);
  if (!note) return;
  const action = event.target.closest("[data-action]")?.dataset.action;
  if (action === "pin") {
    await updateNote(note, {pinned: !note.pinned});
    return;
  }
  if (action === "archive") {
    await updateNote(note, {archived: true});
    return;
  }
  openEditor(note);
});
notesGrid.addEventListener("keydown", (event) => {
  if ((event.key === "Enter" || event.key === " ") && event.target.matches(".note-card")) {
    event.preventDefault();
    const note = state.notes.find((item) => String(item.id) === event.target.dataset.noteId);
    if (note) openEditor(note);
  }
});

editorBackdrop.addEventListener("click", (event) => {
  if (event.target === editorBackdrop) closeEditor();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !editorBackdrop.hidden) closeEditor();
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    $("#search").focus();
  }
  if (!state.token && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)
    && event.key.toLowerCase() === "n") createNote();
  if (state.token && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)
    && event.key.toLowerCase() === "n") createNote();
});

$("#date-label").textContent = new Intl.DateTimeFormat(undefined, {
  weekday: "long", month: "long", day: "numeric"
}).format(new Date()).toUpperCase();
applyTheme(state.theme);
window.addEventListener("focus", () => {
  if (state.token && editorBackdrop.hidden) {
    loadNotes();
    loadArchiveCount();
  }
});
setAuthMode("register");
if (state.token) showWorkspace();
