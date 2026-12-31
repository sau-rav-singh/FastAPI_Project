async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Request failed");
  }
  return response.json();
}

function currentPollId() {
  return window.location.pathname.split("/").filter(Boolean).pop();
}

function setupCreatePage() {
  const form = document.querySelector("#create-form");
  if (!form) return;

  document.querySelector("#add-option").addEventListener("click", () => {
    const inputs = document.querySelectorAll("#options input");
    if (inputs.length >= 10) return;
    const row = document.createElement("div");
    row.className = "option-row";
    const input = document.createElement("input");
    input.name = "option";
    input.required = true;
    input.maxLength = 80;
    input.placeholder = `Option ${inputs.length + 1}`;
    row.appendChild(input);
    document.querySelector("#options").appendChild(row);
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = document.querySelector("#title").value.trim();
    const labels = [...document.querySelectorAll("#options input")]
      .map((input) => input.value.trim())
      .filter(Boolean);
    if (labels.length < 2) return;

    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      const poll = await api("/polls/", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          title,
          options: labels.map((label) => ({label}))
        })
      });
      document.querySelector("#vote-link").href = `/poll/${poll.id}`;
      document.querySelector("#results-link").href = `/results/${poll.id}`;
      document.querySelector("#created").hidden = false;
    } catch (error) {
      alert(error.message);
    } finally {
      submit.disabled = false;
    }
  });
}

async function setupVotePage() {
  const pollId = currentPollId();
  const container = document.querySelector("#options");
  try {
    const poll = await api(`/polls/${pollId}`);
    document.querySelector("#title").textContent = poll.title;
    const votedKey = `live-poll-voted:${pollId}`;
    const votedOption = localStorage.getItem(votedKey);

    for (const option of poll.options) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "option-button";
      button.textContent = `${option.label} — ${option.votes} votes`;
      if (votedOption === option.id) button.classList.add("selected");
      button.disabled = Boolean(votedOption);
      button.addEventListener("click", async () => {
        try {
          const updated = await api(`/polls/${pollId}/vote`, {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({option_id: option.id})
          });
          localStorage.setItem(votedKey, option.id);
          document.querySelector("#status").textContent = "Vote recorded";
          [...container.children].forEach((item) => item.disabled = true);
          button.classList.add("selected");
          for (const item of updated.options) {
            if (item.id === option.id) {
              button.textContent = `${item.label} — ${item.votes} votes`;
            }
          }
        } catch (error) {
          document.querySelector("#status").textContent = error.message;
        }
      });
      container.appendChild(button);
    }
    document.querySelector("#status").textContent = votedOption
      ? "You have already voted in this poll."
      : "Choose one option.";
  } catch (error) {
    document.querySelector("#title").textContent = "Poll unavailable";
    document.querySelector("#status").textContent = error.message;
  }
}

function renderResults(poll) {
  document.querySelector("#title").textContent = poll.title;
  document.querySelector("#status").textContent =
    `${poll.total_votes} total vote${poll.total_votes === 1 ? "" : "s"}`;
  const bars = document.querySelector("#bars");
  bars.replaceChildren();
  for (const option of poll.options) {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <div class="bar-label">
        <strong>${escapeHtml(option.label)}</strong>
        <span>${option.votes} · ${option.percentage}%</span>
      </div>
      <div class="bar"><div class="bar-fill"></div></div>
    `;
    bars.appendChild(row);
    requestAnimationFrame(() => {
      row.querySelector(".bar-fill").style.width = `${option.percentage}%`;
    });
  }
}

function escapeHtml(value) {
  const node = document.createElement("span");
  node.textContent = value;
  return node.innerHTML;
}

function setupResultsPage() {
  const pollId = currentPollId();
  let reconnectTimer;

  async function connect() {
    try {
      const poll = await api(`/polls/${pollId}`);
      renderResults(poll);
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const socket = new WebSocket(
        `${protocol}//${window.location.host}/ws/polls/${pollId}`
      );
      socket.onopen = () => {
        document.querySelector("#status").textContent =
          `${poll.total_votes} total vote${poll.total_votes === 1 ? "" : "s"} · Live`;
      };
      socket.onmessage = (event) => {
        const update = JSON.parse(event.data);
        if (!update.error) renderResults(update);
      };
      socket.onclose = () => {
        document.querySelector("#status").textContent = "Disconnected · reconnecting...";
        clearTimeout(reconnectTimer);
        reconnectTimer = setTimeout(connect, 2000);
      };
      socket.onerror = () => socket.close();
    } catch (error) {
      document.querySelector("#title").textContent = "Poll unavailable";
      document.querySelector("#status").textContent = error.message;
    }
  }

  connect();
}

setupCreatePage();
if (document.body.dataset.page === "vote") setupVotePage();
if (document.body.dataset.page === "results") setupResultsPage();
