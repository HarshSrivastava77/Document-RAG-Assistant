import { checkHealth, deleteCollection, streamQuery } from "./api_client.js";
import {
  autoGrow,
  copyText,
  icon,
  initializeDrawer,
  initializeTheme,
  renderMarkdown,
  scrollToLatest,
  toast,
} from "./ui_helpers.js";
import { DocumentStore, renderDocumentList, UploadHandler } from "./upload_handler.js";

const ACTIVE_SOURCE_KEY = "context-desk-active-source";
const messages = [];
const store = new DocumentStore();
const input = document.querySelector("#question-input");
const sendButton = document.querySelector("#send-button");
const messageList = document.querySelector("#messages");
const emptyState = document.querySelector("#empty-state");
const clearModal = document.querySelector("#clear-modal");
let activeSource = localStorage.getItem(ACTIVE_SOURCE_KEY) || null;
let isStreaming = false;
let lastQuestion = "";

function setActiveSource(source) {
  activeSource = source || null;
  if (activeSource) localStorage.setItem(ACTIVE_SOURCE_KEY, activeSource);
  else localStorage.removeItem(ACTIVE_SOURCE_KEY);
  document.querySelector("#active-scope").textContent = activeSource || "All documents";
  renderDocuments();
}

function renderDocuments() {
  renderDocumentList(
    store,
    activeSource,
    (source) => {
      setActiveSource(source);
      clearConversation();
      closeDrawer();
      toast(`Searching ${source}`, "info");
    },
    () => clearModal.showModal(),
  );
}

function clearConversation() {
  messages.length = 0;
  messageList.replaceChildren();
  emptyState.hidden = false;
  lastQuestion = "";
  input.value = "";
  autoGrow(input);
  updateSendButton();
}

function actionButton(label, iconName, handler) {
  const button = document.createElement("button");
  button.className = "message-action";
  button.type = "button";
  button.append(icon(iconName), document.createTextNode(label));
  button.addEventListener("click", handler);
  return button;
}

function renderSources(citations) {
  if (!citations?.length) return null;
  const details = document.createElement("details");
  details.className = "sources";
  const summary = document.createElement("summary");
  summary.append(icon("database"), document.createTextNode(`Sources · ${citations.length}`));
  const grid = document.createElement("div");
  grid.className = "sources-grid";

  citations.forEach((citation) => {
    const card = document.createElement("article");
    card.className = "source-card";
    const heading = document.createElement("div");
    heading.className = "source-card-heading";
    const name = document.createElement("span");
    name.className = "source-name";
    name.textContent = citation.filename;
    const score = document.createElement("span");
    score.className = `score-badge ${citation.score >= 0.75 ? "is-strong" : citation.score >= 0.5 ? "is-medium" : ""}`;
    score.textContent = Number(citation.score).toFixed(3);
    const page = document.createElement("span");
    page.className = "source-note";
    page.textContent = `Page ${citation.page}`;
    heading.append(name, score);
    card.append(heading, page);
    grid.append(card);
  });
  details.append(summary, grid);
  return details;
}

function createMessage(role, content, citations = [], regenerateQuestion = content) {
  emptyState.hidden = true;
  const article = document.createElement("article");
  article.className = `message message-${role}`;
  const heading = document.createElement("div");
  heading.className = "message-heading";
  const roleLabel = document.createElement("span");
  roleLabel.className = "message-role";
  roleLabel.textContent = role === "user" ? "You" : "Context desk";
  const actions = document.createElement("div");
  actions.className = "message-actions";
  actions.append(
    actionButton("Copy", "copy", () =>
      copyText(role === "assistant" ? body.textContent : content),
    ),
    actionButton("Regenerate", "refresh", () => sendQuestion(regenerateQuestion)),
  );
  heading.append(roleLabel, actions);

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  const body = document.createElement("div");
  body.className = "message-content";
  if (role === "assistant") renderMarkdown(body, content);
  else body.textContent = content;
  bubble.append(body);
  const sources = renderSources(citations);
  if (sources) bubble.append(sources);
  article.append(heading, bubble);
  messageList.append(article);
  scrollToLatest();
  return { article, body, actions };
}

function thinkingIndicator() {
  const indicator = document.createElement("span");
  indicator.className = "thinking";
  indicator.setAttribute("aria-label", "Thinking");
  indicator.append(document.createElement("span"), document.createElement("span"), document.createElement("span"));
  return indicator;
}

async function sendQuestion(question) {
  const normalized = String(question || "").trim();
  if (!normalized || isStreaming) return;
  isStreaming = true;
  lastQuestion = normalized;
  input.value = "";
  autoGrow(input);
  updateSendButton();
  createMessage("user", normalized);
  messages.push({ role: "user", content: normalized });

  const assistant = createMessage("assistant", "", [], normalized);
  assistant.actions.hidden = true;
  assistant.body.append(thinkingIndicator());
  let answer = "";
  let citations = [];
  let receivedToken = false;

  try {
    await streamQuery(
      {
        question: normalized,
        top_k: Number(document.querySelector("#top-k").value),
        score_threshold: null,
        source: activeSource,
      },
      (event, data) => {
        if (event === "token") {
          receivedToken = true;
          answer += data.token ?? data.text ?? "";
          renderMarkdown(assistant.body, answer);
          assistant.body.classList.add("streaming-caret");
          scrollToLatest();
        } else if (event === "citations") {
          citations = data.citations || [];
        } else if (event === "error") {
          throw new Error(data.detail || "The response stream failed.");
        }
      },
    );
    if (!receivedToken) answer = "No answer was returned.";
    renderMarkdown(assistant.body, answer);
    assistant.body.classList.remove("streaming-caret");
    const sources = renderSources(citations);
    if (sources) assistant.body.parentElement.append(sources);
    assistant.actions.hidden = false;
    messages.push({ role: "assistant", content: answer, citations, question: normalized });
  } catch (error) {
    assistant.body.classList.remove("streaming-caret");
    const message = error.message || "The answer could not be generated.";
    renderMarkdown(assistant.body, `**Request failed:** ${message}`);
    assistant.actions.hidden = false;
    toast(message, "error");
  } finally {
    isStreaming = false;
    updateSendButton();
    input.focus();
    scrollToLatest();
  }
}

function updateSendButton() {
  sendButton.disabled = isStreaming || !input.value.trim();
}

async function updateHealth() {
  const dot = document.querySelector("#health-dot");
  const label = document.querySelector("#health-label");
  try {
    const health = await checkHealth();
    dot.className = "health-dot is-online";
    label.textContent = health.qdrant === "ok" ? "API connected" : "Vector store unavailable";
  } catch {
    dot.className = "health-dot is-offline";
    label.textContent = "API unavailable";
  }
}

const closeDrawer = initializeDrawer();
initializeTheme();
window.setTimeout(() => {
  store.load();
  if (activeSource && !store.documents.some((document) => document.name === activeSource)) {
    activeSource = null;
  }
  setActiveSource(activeSource);
}, 180);

new UploadHandler({
  onDocument: (document) => {
    store.upsert(document);
    setActiveSource(document.name);
    clearConversation();
  },
});

document.querySelector("#composer-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = input.value;
  sendQuestion(question);
  if (matchMedia("(max-width: 640px)").matches) input.blur();
});
input.addEventListener("input", () => {
  autoGrow(input);
  updateSendButton();
});
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    document.querySelector("#composer-form").requestSubmit();
  }
});
document.querySelectorAll("[data-question]").forEach((chip) => {
  chip.addEventListener("click", () => {
    input.value = chip.dataset.question;
    autoGrow(input);
    updateSendButton();
    input.focus();
  });
});
document.querySelector("#new-chat").addEventListener("click", () => {
  clearConversation();
  closeDrawer();
  input.focus();
});
document.querySelector("#clear-collection").addEventListener("click", () => clearModal.showModal());
document.querySelector("#cancel-clear").addEventListener("click", () => clearModal.close());
document.querySelector("#confirm-clear").addEventListener("click", async () => {
  const button = document.querySelector("#confirm-clear");
  button.disabled = true;
  try {
    await deleteCollection();
    store.clear();
    setActiveSource(null);
    clearConversation();
    clearModal.close();
    toast("Collection cleared.", "success");
  } catch (error) {
    toast(error.message || "Could not clear the collection.", "error");
  } finally {
    button.disabled = false;
  }
});

updateHealth();
window.setInterval(updateHealth, 30000);