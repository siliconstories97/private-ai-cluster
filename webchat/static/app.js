// Chat page logic. The chat history lives only in this browser tab.
const log = document.getElementById("log");
const form = document.getElementById("f");
const box = document.getElementById("q");
const sendBtn = document.getElementById("send");
const modelSel = document.getElementById("model");

let history = [];      // [{role, content}]
let controller = null; // set while an answer is streaming

function add(role, text) {
  log.querySelector(".empty")?.remove();
  const div = document.createElement("div");
  div.className = "msg " + role;
  div.textContent = text; // textContent, never innerHTML: model output is shown as plain text
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
  return div;
}

function busy(on) {
  sendBtn.textContent = on ? "Stop" : "Send";
  sendBtn.classList.toggle("stop", on);
}

async function loadModels() {
  const r = await fetch("/api/models");
  if (r.status === 401) return (location.href = "/login");
  const data = await r.json();
  if (!r.ok) return add("error", data.error);
  const names = data.models.length ? data.models : [data.default];
  for (const n of names) modelSel.add(new Option(n, n, false, n === data.default));
}

async function ask(text) {
  history.push({ role: "user", content: text });
  add("user", text);
  const out = add("assistant", "…");
  let answer = "";
  controller = new AbortController();
  busy(true);
  const started = performance.now();
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model: modelSel.value, messages: history }),
      signal: controller.signal,
    });
    if (r.status === 401) return (location.href = "/login");
    if (!r.ok) throw new Error((await r.json()).error || "Request failed");

    // Ollama sends one JSON object per line; show each piece as it arrives.
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = "", stats = null;
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line) continue;
        const part = JSON.parse(line);
        if (part.error) throw new Error(part.error);
        answer += part.message?.content || "";
        out.textContent = answer || "…";
        log.scrollTop = log.scrollHeight;
        if (part.done) stats = part;
      }
    }
    if (stats?.eval_count && stats?.eval_duration) {
      const tps = stats.eval_count / (stats.eval_duration / 1e9);
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = `${((performance.now() - started) / 1000).toFixed(1)} s · ${tps.toFixed(1)} tokens/s`;
      out.appendChild(meta);
    }
  } catch (e) {
    if (e.name === "AbortError") {
      out.textContent = answer + (answer ? " " : "") + "[stopped]";
    } else {
      if (!answer) out.remove();
      add("error", e.message);
    }
  } finally {
    if (answer) history.push({ role: "assistant", content: answer });
    else history.pop(); // drop the unanswered question so it can be asked again
    controller = null;
    busy(false);
    box.focus();
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  if (controller) return controller.abort();
  const text = box.value.trim();
  if (!text) return;
  box.value = "";
  box.style.height = "";
  ask(text);
});

// Enter sends, Shift+Enter makes a new line (on a computer keyboard).
box.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && matchMedia("(pointer: fine)").matches) {
    e.preventDefault();
    form.requestSubmit();
  }
});
box.addEventListener("input", () => {
  box.style.height = "";
  box.style.height = box.scrollHeight + "px";
});

document.getElementById("clear").onclick = () => {
  controller?.abort();
  history = [];
  log.innerHTML = '<div class="empty">New chat started.</div>';
};
document.getElementById("logout").onclick = async () => {
  await fetch("/api/logout", { method: "POST" });
  location.href = "/login";
};

loadModels();
