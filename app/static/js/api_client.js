const JSON_HEADERS = { "Content-Type": "application/json" };

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function errorFromResponse(response) {
  try {
    const payload = await response.json();
    return new ApiError(payload.detail || "The request could not be completed.", response.status);
  } catch {
    return new ApiError(`Request failed with status ${response.status}.`, response.status);
  }
}

export async function checkHealth() {
  const response = await fetch("/health", { headers: { Accept: "application/json" } });
  if (!response.ok) throw await errorFromResponse(response);
  return response.json();
}

export function ingestFiles(files, onProgress = () => {}) {
  const data = new FormData();
  files.forEach((file) => data.append("files", file));

  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", "/ingest");
    request.responseType = "json";
    request.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    });
    request.addEventListener("load", () => {
      if (request.status >= 200 && request.status < 300) {
        onProgress(100);
        resolve(request.response);
        return;
      }
      reject(new ApiError(request.response?.detail || "Document ingestion failed.", request.status));
    });
    request.addEventListener("error", () => reject(new ApiError("Could not reach the API.")));
    request.addEventListener("abort", () => reject(new ApiError("Upload cancelled.")));
    request.send(data);
  });
}

function emitFrame(frame, onEvent) {
  let eventName = "message";
  const dataLines = [];
  frame.split(/\r?\n/).forEach((line) => {
    if (line.startsWith("event:")) eventName = line.slice(6).trim();
    if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
  });
  if (!dataLines.length) return;

  const rawData = dataLines.join("\n");
  let data;
  try {
    data = JSON.parse(rawData);
  } catch {
    data = { text: rawData };
  }
  onEvent(eventName, data);
}

export async function streamQuery(payload, onEvent, signal) {
  const response = await fetch("/query", {
    method: "POST",
    headers: { ...JSON_HEADERS, Accept: "text/event-stream" },
    body: JSON.stringify({ ...payload, stream: true }),
    signal,
  });
  if (!response.ok) throw await errorFromResponse(response);
  if (!response.body) throw new ApiError("Streaming is unavailable in this browser.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop() || "";
    frames.forEach((frame) => emitFrame(frame, onEvent));
    if (done) break;
  }
  if (buffer.trim()) emitFrame(buffer, onEvent);
}

export async function deleteCollection() {
  const response = await fetch("/collection", {
    method: "DELETE",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw await errorFromResponse(response);
  return response.json();
}
