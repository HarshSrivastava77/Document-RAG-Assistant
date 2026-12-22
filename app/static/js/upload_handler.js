import { ingestFiles } from "./api_client.js";
import { formatBytes, icon, toast } from "./ui_helpers.js";

const DOCUMENTS_KEY = "context-desk-documents-v1";
const ALLOWED_EXTENSIONS = new Set(["pdf", "txt", "md", "docx"]);
// Keep in sync with MAX_UPLOAD_BYTES on the API
const MAX_FILE_BYTES = 25 * 1024 * 1024;

export class DocumentStore {
  constructor() {
    this.documents = [];
  }

  load() {
    try {
      const stored = JSON.parse(localStorage.getItem(DOCUMENTS_KEY) || "[]");
      this.documents = Array.isArray(stored) ? stored : [];
    } catch {
      this.documents = [];
    }
    return this.documents;
  }

  save() {
    localStorage.setItem(DOCUMENTS_KEY, JSON.stringify(this.documents));
  }

  upsert(document) {
    const existing = this.documents.findIndex((item) => item.name === document.name);
    if (existing >= 0) this.documents.splice(existing, 1, document);
    else this.documents.unshift(document);
    this.save();
  }

  clear() {
    this.documents = [];
    this.save();
  }

  get vectorCount() {
    return this.documents.reduce((total, document) => total + (document.chunks || 0), 0);
  }
}

export function renderDocumentList(store, activeSource, onSelect, onDelete) {
  const list = document.querySelector("#document-list");
  const fragment = document.createDocumentFragment();

  if (!store.documents.length) {
    const empty = document.createElement("li");
    empty.className = "empty-documents";
    empty.textContent = "No tracked documents yet";
    fragment.append(empty);
  }

  store.documents.forEach((entry) => {
    const item = document.createElement("li");
    item.className = `document-item${activeSource === entry.name ? " is-active" : ""}`;

    const select = document.createElement("button");
    select.className = "document-select";
    select.type = "button";
    select.title = entry.name;
    select.setAttribute("aria-label", `Search only ${entry.name}`);
    select.addEventListener("click", () => onSelect(entry.name));
    const name = document.createElement("span");
    name.className = "document-name";
    name.textContent = entry.name;
    const meta = document.createElement("span");
    meta.className = "document-meta";
    meta.textContent = `${formatBytes(entry.size)} · ${entry.chunks} chunks`;
    select.append(name, meta);

    const remove = document.createElement("button");
    remove.className = "icon-button icon-button-small";
    remove.type = "button";
    remove.title = "Clear collection to remove this document";
    remove.setAttribute(
      "aria-label",
      `Clear the collection to remove ${entry.name}`,
    );
    remove.append(icon("trash"));
    remove.addEventListener("click", () => onDelete(entry));
    item.append(select, remove);
    fragment.append(item);
  });

  list.replaceChildren(fragment);
  document.querySelector("#document-count").textContent = String(store.documents.length);
  document.querySelector("#vector-count").textContent = String(store.vectorCount);
}

function validateFile(file) {
  const extension = file.name.split(".").pop()?.toLowerCase();
  if (!extension || !ALLOWED_EXTENSIONS.has(extension)) {
    return `${file.name}: unsupported file type.`;
  }
  if (file.size > MAX_FILE_BYTES) return `${file.name}: file exceeds 25 MB.`;
  if (!file.size) return `${file.name}: file is empty.`;
  return null;
}

function progressItem(file) {
  const item = document.createElement("div");
  item.className = "upload-progress";
  const label = document.createElement("span");
  label.textContent = file.name;
  const track = document.createElement("div");
  track.className = "progress-track";
  const value = document.createElement("div");
  value.className = "progress-value";
  track.append(value);
  item.append(label, track);
  document.querySelector("#upload-queue").append(item);
  return { item, label, value };
}

export class UploadHandler {
  constructor({ onDocument }) {
    this.dropZone = document.querySelector("#drop-zone");
    this.input = document.querySelector("#file-input");
    this.onDocument = onDocument;
    this.bindEvents();
  }

  bindEvents() {
    ["dragenter", "dragover"].forEach((eventName) => {
      this.dropZone.addEventListener(eventName, (event) => {
        event.preventDefault();
        this.dropZone.classList.add("is-dragging");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      this.dropZone.addEventListener(eventName, (event) => {
        event.preventDefault();
        this.dropZone.classList.remove("is-dragging");
      });
    });
    this.dropZone.addEventListener("drop", (event) => this.process(event.dataTransfer.files));
    this.input.addEventListener("change", () => {
      this.process(this.input.files);
      this.input.value = "";
    });
  }

  async process(fileList) {
    const files = [...fileList];
    if (!files.length) return;

    for (const file of files) {
      const validationError = validateFile(file);
      if (validationError) {
        toast(validationError, "error");
        continue;
      }

      const progress = progressItem(file);
      try {
        const result = await ingestFiles([file], (percent) => {
          progress.value.style.width = `${percent}%`;
          progress.label.textContent = `${file.name} · ${percent}%`;
        });
        const entry = {
          name: result.sources[0] || file.name,
          size: file.size,
          chunks: result.chunks_upserted,
          uploadedAt: new Date().toISOString(),
        };
        this.onDocument(entry);
        progress.label.textContent = `${file.name} · indexed`;
        toast(`${file.name} indexed successfully.`, "success");
      } catch (error) {
        progress.item.remove();
        toast(error.message || `Could not index ${file.name}.`, "error");
      }
    }
  }
}
