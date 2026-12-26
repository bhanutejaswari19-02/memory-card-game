const welcomeScreen = document.querySelector("#welcome-screen");
const gameScreen = document.querySelector("#game-screen");
const startForm = document.querySelector("#start-form");
const nameInput = document.querySelector("#player-name");
const formError = document.querySelector("#form-error");
const board = document.querySelector("#game-board");
const boardHint = document.querySelector("#board-hint");
const winOverlay = document.querySelector("#win-overlay");
const difficultyButtons = document.querySelectorAll(".difficulty-option");
const startButton = document.querySelector("#start-button");
const startButtonLabel = document.querySelector("#start-button-label");
let selectedDifficulty = "Easy";
let gameState = null;
let requestInProgress = false;
let clockInterval = null;
let mismatchTimeout = null;

function startClock() {
  clearInterval(clockInterval);
  clockInterval = window.setInterval(() => {
    if (gameState && !gameState.won) {
      gameState.elapsed_seconds += 1;
      document.querySelector("#time-stat").textContent = formatTime(gameState.elapsed_seconds);
    }
  }, 1000);
}

function formatTime(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60).toString().padStart(2, "0");
  const seconds = (totalSeconds % 60).toString().padStart(2, "0");
  return `${minutes}:${seconds}`;
}

async function sendRequest(url, payload) {
  const options = { method: payload ? "POST" : "GET", headers: {} };
  if (payload) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(payload);
  }
  const response = await fetch(url, options);
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an unexpected response.");
  }
  if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

function showError(message) {
  formError.textContent = message;
}

function renderGame(state) {
  gameState = state;
  welcomeScreen.hidden = true;
  gameScreen.hidden = false;
  board.style.setProperty("--columns", state.board.columns);
  if (board.childElementCount !== state.cards.length || board.dataset.columns !== String(state.board.columns)) {
    board.replaceChildren();
    board.dataset.columns = String(state.board.columns);
    state.cards.forEach((card) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "memory-card";
      button.innerHTML = `
        <span class="memory-card-inner">
          <span class="memory-card-face card-back" aria-hidden="true">✦</span>
          <span class="memory-card-face card-front" aria-hidden="true"></span>
        </span>`;
      button.addEventListener("click", () => flipCard(card.index));
      board.append(button);
    });
  }
  document.querySelector("#greeting-name").textContent = state.player.toUpperCase();
  document.querySelector("#difficulty-badge").textContent =
    `${state.difficulty === "Easy" ? "🌱" : state.difficulty === "Medium" ? "🌼" : "🌻"} ${state.difficulty.toUpperCase()}`;
  document.querySelector("#moves-stat").textContent = state.moves;
  document.querySelector("#time-stat").textContent = formatTime(state.elapsed_seconds);
  document.querySelector("#pairs-stat").textContent = `${state.matched_pairs} / ${state.total_pairs}`;
  document.querySelector("#score-stat").textContent = state.score;

  state.cards.forEach((card) => {
    const button = board.children[card.index];
    button.classList.toggle("is-face-up", card.revealed);
    button.classList.toggle("is-matched", card.matched);
    button.disabled = card.matched || state.pending_mismatch || state.won || requestInProgress;
    button.setAttribute("aria-label", card.symbol ? `Card ${card.index + 1}: ${card.symbol}` : `Hidden card ${card.index + 1}`);
    button.querySelector(".card-front").textContent = card.symbol || "";
  });

  if (state.won) {
    clearInterval(clockInterval);
    document.querySelector("#win-name").textContent = state.player;
    document.querySelector("#win-score").textContent = state.score;
    document.querySelector("#win-time").textContent = formatTime(state.elapsed_seconds);
    document.querySelector("#win-moves").textContent = state.moves;
    winOverlay.hidden = false;
  } else if (state.pending_mismatch) {
    boardHint.textContent = "Not quite — remember those two! ✨";
  } else if (state.matched_pairs) {
    boardHint.textContent = "Lovely match! Keep going ✿";
  } else {
    boardHint.textContent = "Pick any card to get started ✨";
  }
}

function setBusy(busy) {
  requestInProgress = busy;
  board.querySelectorAll(".memory-card").forEach((card) => {
    if (!card.classList.contains("is-matched")) card.disabled = busy || gameState?.pending_mismatch;
  });
}

async function startGame(name, difficulty) {
  if (requestInProgress) return;
  requestInProgress = true;
  startButton.disabled = true;
  startButtonLabel.textContent = "Starting...";
  try {
    showError("");
    const state = await sendRequest("/api/start", { name, difficulty });
    renderGame(state);
    startClock();
  } catch (error) {
    showError(error.message);
  } finally {
    requestInProgress = false;
    startButton.disabled = false;
    startButtonLabel.textContent = "Let’s play";
    setBusy(false);
  }
}

async function flipCard(index) {
  if (requestInProgress || gameState?.pending_mismatch || gameState?.won) return;
  setBusy(true);
  try {
    const state = await sendRequest("/api/flip", { index });
    renderGame(state);
    if (state.pending_mismatch) {
      mismatchTimeout = window.setTimeout(async () => {
        try {
          const resolvedState = await sendRequest("/api/resolve-mismatch", {});
          renderGame(resolvedState);
        } catch (error) {
          boardHint.textContent = error.message;
        }
      }, 900);
    }
  } catch (error) {
    boardHint.textContent = error.message;
  } finally {
    setBusy(false);
  }
}

difficultyButtons.forEach((button) => {
  button.addEventListener("click", () => {
    selectedDifficulty = button.dataset.difficulty;
    difficultyButtons.forEach((option) => {
      const selected = option === button;
      option.classList.toggle("is-selected", selected);
      option.setAttribute("aria-pressed", String(selected));
    });
  });
});

startForm.addEventListener("submit", (event) => {
  event.preventDefault();
  startGame(nameInput.value.trim(), selectedDifficulty);
});

document.querySelector("#restart-button").addEventListener("click", async () => {
  try {
    clearTimeout(mismatchTimeout);
    const state = await sendRequest("/api/restart", {});
    winOverlay.hidden = true;
    renderGame(state);
    startClock();
  } catch (error) {
    boardHint.textContent = error.message;
  }
});

document.querySelector("#home-button").addEventListener("click", () => {
  clearInterval(clockInterval);
  clearTimeout(mismatchTimeout);
  winOverlay.hidden = true;
  gameScreen.hidden = true;
  welcomeScreen.hidden = false;
  nameInput.value = gameState?.player || "";
});

document.querySelector("#play-again-button").addEventListener("click", async () => {
  try {
    clearTimeout(mismatchTimeout);
    winOverlay.hidden = true;
    const state = await sendRequest("/api/restart", {});
    renderGame(state);
    startClock();
  } catch (error) {
    winOverlay.hidden = false;
    document.querySelector("#board-hint").textContent = error.message;
  }
});
