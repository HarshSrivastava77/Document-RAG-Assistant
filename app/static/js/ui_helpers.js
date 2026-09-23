const THEME_KEY = "context-desk-theme";

export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 KB";
  const units = ["B", "KB", "MB", "GB"];
  const unit = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** unit;
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
}

export function toast(message, type = "info") {
  const region = document.querySelector("#toast-region");
  const item = document.createElement("div");
  item.className = `toast is-${type}`;
  item.setAttribute("role", type === "error" ? "alert" : "status");

  const statusIcon = type === "error" ? "close" : type === "success" ? "database" : "logo";
  item.append(icon(statusIcon));
  const text = document.createElement("span");
  text.textContent = message;
  item.append(text);

  const close = document.createElement("button");
  close.className = "toast-close";
  close.type = "button";
  close.setAttribute("aria-label", "Dismiss notification");
  close.textContent = "×";
  close.addEventListener("click", () => item.remove());
  item.append(close);
  region.append(item);

  const timer = window.setTimeout(() => item.remove(), 4000);
  item.addEventListener("mouseenter", () => window.clearTimeout(timer), { once: true });
}

export async function copyText(text, successMessage = "Copied to clipboard") {
  await navigator.clipboard.writeText(text);
  toast(successMessage, "success");
}

function appendInlineMarkdown(parent, text) {
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let cursor = 0;
  for (const match of text.matchAll(pattern)) {
    parent.append(document.createTextNode(text.slice(cursor, match.index)));
    const token = match[0];
    const element = document.createElement(token.startsWith("**") ? "strong" : "code");
    element.textContent = token.startsWith("**") ? token.slice(2, -2) : token.slice(1, -1);
    parent.append(element);
    cursor = match.index + token.length;
  }
  parent.append(document.createTextNode(text.slice(cursor)));
}

function codeBlock(language, source) {
  const wrapper = document.createElement("div");
  wrapper.className = "code-block";
  const header = document.createElement("div");
  header.className = "code-header";
  const label = document.createElement("span");
  label.textContent = language || "text";
  const copy = document.createElement("button");
  copy.className = "copy-code";
  copy.type = "button";
  copy.textContent = "Copy";
  copy.addEventListener("click", () => copyText(source, "Code copied"));
  header.append(label, copy);

  const pre = document.createElement("pre");
  const code = document.createElement("code");
  code.textContent = source;
  pre.append(code);
  wrapper.append(header, pre);
  return wrapper;
}

export function renderMarkdown(container, markdown) {
  const fragment = document.createDocumentFragment();
  const lines = String(markdown || "").replace(/\r/g, "").split("\n");
  let index = 0;
  let list = null;

  while (index < lines.length) {
    const line = lines[index];
    if (line.startsWith("```")) {
      const language = line.slice(3).trim();
      const code = [];
      index += 1;
      while (index < lines.length && !lines[index].startsWith("```")) {
        code.push(lines[index]);
        index += 1;
      }
      fragment.append(codeBlock(language, code.join("\n")));
      list = null;
      index += 1;
      continue;
    }

    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    const bullet = line.match(/^\s*[-*]\s+(.+)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.+)$/);
    if (heading) {
      const element = document.createElement(`h${heading[1].length}`);
      appendInlineMarkdown(element, heading[2]);
      fragment.append(element);
      list = null;
    } else if (bullet || numbered) {
      const tag = bullet ? "ul" : "ol";
      if (!list || list.tagName.toLowerCase() !== tag) {
        list = document.createElement(tag);
        fragment.append(list);
      }
      const item = document.createElement("li");
      appendInlineMarkdown(item, (bullet || numbered)[1]);
      list.append(item);
    } else if (line.trim()) {
      const paragraph = document.createElement("p");
      appendInlineMarkdown(paragraph, line);
      fragment.append(paragraph);
      list = null;
    } else {
      list = null;
    }
    index += 1;
  }

  container.replaceChildren(fragment);
}

export function autoGrow(textarea) {
  textarea.style.height = "auto";
  textarea.style.height = `${Math.min(textarea.scrollHeight, 200)}px`;
}

export function scrollToLatest() {
  const scroller = document.querySelector("#message-scroll");
  scroller.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" });
}

export function initializeTheme() {
  const button = document.querySelector("#theme-toggle");
  const update = () => {
    const dark = document.documentElement.dataset.theme === "dark";
    button.querySelector("use").setAttribute("href", dark ? "#icon-sun" : "#icon-moon");
    button.setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
  };
  button.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem(THEME_KEY, next);
    update();
  });
  update();
}

export function initializeDrawer() {
  const sidebar = document.querySelector("#sidebar");
  const overlay = document.querySelector("#drawer-overlay");
  const media = matchMedia("(max-width: 1024px)");
  const setOpen = (open) => {
    sidebar.classList.toggle("is-open", open);
    overlay.classList.toggle("is-open", open);
    overlay.setAttribute("aria-hidden", String(!open));
    document.body.style.overflow = open ? "hidden" : "";
  };
  const syncRole = () => {
    if (media.matches) {
      sidebar.setAttribute("role", "dialog");
      sidebar.setAttribute("aria-modal", "true");
    } else {
      sidebar.removeAttribute("role");
      sidebar.removeAttribute("aria-modal");
      setOpen(false);
    }
  };
  document.querySelector("#open-sidebar").addEventListener("click", () => setOpen(true));
  document.querySelector("#close-sidebar").addEventListener("click", () => setOpen(false));
  overlay.addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setOpen(false);
  });
  media.addEventListener("change", syncRole);
  syncRole();
  return () => setOpen(false);
}