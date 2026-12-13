// Chat page logic. The chat history lives only in this browser tab.
const log = document.getElementById("log");
const thread = document.getElementById("thread");
const form = document.getElementById("f");
const box = document.getElementById("q");
const sendBtn = document.getElementById("send");
const modelSel = document.getElementById("model");
const phoneSel = document.getElementById("phone");
const phoneDot = document.getElementById("phone-dot");
const sheet = document.getElementById("sheet");

let history = [];      // [{role, content}]
let controller = null; // set while an answer is being written
let phoneUp = {};      // phone name -> true/false, from the last check
let waiting = [];      // messages typed while Guru was answering: [{text, bubble}]
let steering = false;  // true when the current answer was stopped by a new message
let chatId = 0;        // goes up on "New chat", so an old answer can't land in a new chat

// Settings are kept in this browser (localStorage), not on the Pi.
const stored = (key, allowed) => (allowed.includes(localStorage.getItem(key)) ? localStorage.getItem(key) : allowed[0]);
const settings = {
  reveal: stored("reveal", ["all", "live"]),        // "all at once" or "word by word"
  theme: stored("theme", ["auto", "light", "dark"]),
  steer: stored("steer", ["interrupt", "queue"]), // what Send does while Guru answers
};

const EXAMPLES = [
  ["Explain SSH tunnels", "like I'm a beginner"],
  ["Write a bash one-liner", "to show free disk space"],
  ["Give me 3 ideas", "for a Raspberry Pi project"],
  ["What is a port?", "in two sentences"],
];

// ---------- small helpers ----------
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text; // textContent: shown as text, never run
  return e;
}

function nearBottom() {
  return log.scrollHeight - log.scrollTop - log.clientHeight < 120;
}
function toBottom() {
  log.scrollTop = log.scrollHeight;
}

function logoEl() {
  const d = el("div", "logo");
  d.innerHTML = '<svg><use href="#i-logo"/></svg>'; // a fixed icon, no user text
  return d;
}

function row(role) {
  thread.querySelector(".welcome")?.remove();
  const r = el("div", "row " + role);
  if (role === "assistant") r.append(logoEl());
  const b = el("div", "bubble");
  r.append(b);
  thread.append(r);
  return b;
}

function showError(text) {
  row("error").textContent = text;
  toBottom();
}

// Copy text. navigator.clipboard only works on https pages, and this page is
// plain http on your Wi-Fi, so there is an older fallback that works too.
async function copy(text, btn) {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      ok = true;
    }
  } catch { /* use the fallback below */ }
  if (!ok) {
    const t = el("textarea");
    t.value = text;
    t.setAttribute("readonly", "");
    t.style.cssText = "position:fixed;top:0;left:0;opacity:0";
    document.body.append(t);
    t.select();
    t.setSelectionRange(0, text.length);
    try { ok = document.execCommand("copy"); } catch { ok = false; }
    t.remove();
  }
  const label = btn.querySelector("span") || btn;
  const before = label.textContent;
  label.textContent = ok ? "Copied" : "Copy failed";
  setTimeout(() => (label.textContent = before), 1400);
}

function renderAnswer(target, text) {
  target.replaceChildren(window.renderMarkdown(text, copy));
}

function welcome() {
  const w = el("div", "welcome");
  w.append(logoEl(), el("h2", "", "Hi, I’m Guru. How can I help?"),
    el("p", "", "Answers are written on your own phone, not in the cloud."));
  const chips = el("div", "chips");
  for (const [title, rest] of EXAMPLES) {
    const b = el("button", "", title);
    b.type = "button";
    b.append(el("small", "", rest));
    b.onclick = () => { box.value = `${title} ${rest}`; updateSend(); form.requestSubmit(); };
    chips.append(b);
  }
  w.append(chips);
  thread.replaceChildren(w);
}

// ---------- phones and models ----------
// The phones come from phones.conf on the Pi. Each gets a green dot if its
// Ollama answers, red if not. The list refreshes every 30 seconds.
async function loadPhones() {
  const r = await fetch("/api/phones");
  if (r.status === 401) return (location.href = "/login");
  const data = await r.json();
  if (!r.ok) return showError(data.error);
  const first = phoneSel.length === 0;
  const keep = phoneSel.value;
  phoneSel.length = 0;
  phoneUp = {};
  for (const p of data.phones) {
    phoneUp[p.name] = p.up;
    phoneSel.add(new Option(p.name + (p.up ? "" : " (down)"), p.name, false, p.name === keep));
  }
  // On first load, start on the first phone that is up.
  if (first) phoneSel.value = (data.phones.find((p) => p.up) || data.phones[0]).name;
  showDot();
  if (first || phoneSel.value !== keep) await loadModels();
}

function showDot() {
  const up = phoneUp[phoneSel.value];
  phoneDot.className = "dot " + (up ? "up" : "down");
  phoneDot.title = up ? "Answering" : "Not answering";
}

// Each phone can have different models, so ask the chosen phone for its list.
async function loadModels() {
  showDot();
  const keep = modelSel.value;
  modelSel.length = 0;
  const r = await fetch("/api/models?phone=" + encodeURIComponent(phoneSel.value));
  if (r.status === 401) return (location.href = "/login");
  const data = await r.json();
  if (!r.ok) return showError(data.error);
  const names = data.models.length ? data.models : [data.default];
  const pick = names.includes(keep) ? keep : data.default;
  for (const n of names) modelSel.add(new Option(n, n, false, n === pick));
}

// ---------- the thinking indicator ----------
// Shown from the moment you press Send until the answer is on screen.
// The phone needs time: loading the model the first time, reading your
// question, then writing about 7 words a second.
function thinking(target, phone) {
  const wrap = el("div", "thinking");
  const label = el("span", "label", "Thinking");
  const sub = el("span", "sub", "");
  const text = el("div");
  text.append(label, sub);
  wrap.append(el("div", "orb"), text);
  target.replaceChildren(wrap);
  const started = performance.now();
  let words = 0;
  const tick = () => {
    const s = (performance.now() - started) / 1000;
    if (words > 0) {
      label.textContent = "Writing the answer";
      sub.textContent = `${words} words so far · ${s.toFixed(0)} s`;
    } else {
      label.textContent = "Thinking";
      sub.textContent = s < 4 ? `${s.toFixed(1)} s`
        : `${s.toFixed(0)} s · ${phone} may be loading the model (the first answer is slower)`;
    }
  };
  tick();
  const timer = setInterval(tick, 200);
  return {
    words(n) { words = n; tick(); },
    stop() { clearInterval(timer); },
  };
}

// ---------- asking a question ----------
// `bubble` is the message's bubble if it is already on screen (a waiting one).
async function ask(text, bubble) {
  const myChat = chatId;
  history.push({ role: "user", content: text });
  if (bubble) {
    bubble.parentElement.classList.remove("queued");
    bubble.parentElement.querySelector(".queued-label")?.remove();
  } else row("user").textContent = text;
  toBottom();

  const out = row("assistant");
  const phone = phoneSel.value;
  const model = modelSel.value;
  const live = settings.reveal === "live";
  const indicator = thinking(out, phone);
  toBottom();
  const answerEl = el("div", "md");
  let answer = "";
  let drawQueued = false;
  let stats = null;

  // "Word by word": redraw at most once per screen frame, so it stays smooth.
  const draw = () => {
    if (drawQueued) return;
    drawQueued = true;
    requestAnimationFrame(() => {
      drawQueued = false;
      if (!controller) return; // finished meanwhile; finish() draws the end state
      const stick = nearBottom();
      renderAnswer(answerEl, answer);
      answerEl.lastElementChild?.classList.add("cursor");
      if (out.firstChild !== answerEl) { indicator.stop(); out.replaceChildren(answerEl); }
      if (stick) toBottom();
    });
  };

  controller = new AbortController();
  busy(true);
  const started = performance.now();
  let failed = false;
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, model, messages: history }),
      signal: controller.signal,
    });
    if (r.status === 401) return (location.href = "/login");
    if (!r.ok) throw new Error((await r.json()).error || "Request failed");

    // Ollama sends one JSON object per line, each with a small piece of text.
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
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
        if (part.done) stats = part;
        if (live && answer) draw();
        else indicator.words((answer.match(/\S+/g) || []).length);
      }
    }
  } catch (e) {
    if (e.name !== "AbortError") {
      failed = true;
      showError(e.message);
    }
  } finally {
    indicator.stop();
    const stopped = controller?.signal.aborted;
    const steered = steering;
    steering = false;
    controller = null;
    busy(false);
    if (myChat !== chatId) return; // "New chat" was pressed meanwhile
    if (answer) {
      // A partial answer stays in the history, so the model sees what it
      // had said before your new message.
      history.push({ role: "assistant", content: answer });
      finish(out, answerEl, answer, {
        phone, model, stats, failed,
        stopped: steered ? "interrupted" : stopped || failed ? "stopped" : "",
        seconds: (performance.now() - started) / 1000,
      });
    } else {
      out.parentElement.remove(); // nothing was written: remove the indicator
      // Keep the question if you are steering (your next message adds to it);
      // otherwise drop it, so it can be asked again.
      if (!steered) history.pop();
    }
    // Send the next waiting message, if any.
    const next = waiting.shift();
    if (next) ask(next.text, next.bubble);
    else box.focus();
  }
}

// Put the finished answer on screen, with its speed and a copy button.
function finish(out, answerEl, answer, info) {
  const stick = nearBottom();
  renderAnswer(answerEl, answer);
  if (out.firstChild !== answerEl) {
    out.replaceChildren(answerEl);
    answerEl.classList.add("reveal"); // "All at once": fade the whole answer in
  }
  const meta = el("div", "meta");
  const bits = [info.phone, info.model, `${info.seconds.toFixed(1)} s`];
  const s = info.stats;
  if (s?.eval_count && s?.eval_duration) bits.push(`${(s.eval_count / (s.eval_duration / 1e9)).toFixed(1)} tokens/s`);
  if (info.stopped) bits.push(info.stopped);
  const btn = el("button");
  btn.type = "button";
  btn.innerHTML = '<svg><use href="#i-copy"/></svg>'; // a fixed icon
  btn.append(el("span", "", "Copy"));
  btn.onclick = () => copy(answer, btn);
  meta.append(btn, el("span", "", bits.join(" · ")));
  out.append(meta);
  if (stick) toBottom();
}

// ---------- the message box ----------
// The box always stays usable. While Guru answers, the button is Stop when
// the box is empty, and Send when you have typed something.
function busy() {
  box.placeholder = controller
    ? (settings.steer === "queue" ? "Add a message, it sends when Guru finishes…" : "Add more, Guru will stop and read it…")
    : "Ask anything…";
  updateSend();
}
function updateSend() {
  const typed = !!box.value.trim();
  const stop = !!controller && !typed;
  sendBtn.classList.toggle("stop", stop);
  sendBtn.setAttribute("aria-label", stop ? "Stop" : "Send");
  sendBtn.disabled = !controller && !typed;
}

// A message typed while Guru answers. It shows at once, marked as waiting.
function addWaiting(text, label) {
  const bubble = row("user");
  bubble.textContent = text;
  const r = bubble.parentElement;
  r.classList.add("queued");
  r.append(el("span", "queued-label", label));
  waiting.push({ text, bubble });
  toBottom();
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = box.value.trim();
  if (controller && !text) return controller.abort(); // Stop
  if (!text) return;
  box.value = "";
  box.style.height = "";
  if (!controller) {
    updateSend();
    return ask(text);
  }
  // Guru is still answering: steer it.
  if (settings.steer === "queue") {
    addWaiting(text, "Waiting, sends when Guru finishes");
  } else {
    addWaiting(text, "Sending, stopping the current answer…");
    steering = true;
    controller.abort();
  }
  updateSend();
});

// Enter sends, Shift+Enter makes a new line (on a computer or iPad keyboard).
box.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && matchMedia("(pointer: fine)").matches) {
    e.preventDefault();
    form.requestSubmit();
  }
});
box.addEventListener("input", () => {
  box.style.height = "";
  box.style.height = box.scrollHeight + "px";
  updateSend();
});

// ---------- header buttons and settings ----------
document.getElementById("clear").onclick = () => {
  chatId++;
  waiting = [];
  controller?.abort();
  history = [];
  welcome();
  box.focus();
};

function applyTheme() {
  if (settings.theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = settings.theme;
}
function revealNote() {
  document.getElementById("reveal-note").textContent = settings.reveal === "all"
    ? "Shows a thinking animation, then the whole answer at once. The total time is the same; you just see it in one go."
    : "Shows each word as soon as the phone writes it. You start reading sooner.";
  document.getElementById("steer-note").textContent = settings.steer === "interrupt"
    ? "Guru stops, keeps what it wrote so far, and answers your new message with everything in mind."
    : "Guru finishes the current answer first, then answers your new message.";
}

document.getElementById("settings").onclick = () => {
  sheet.querySelector(`input[name=reveal][value=${settings.reveal}]`).checked = true;
  sheet.querySelector(`input[name=theme][value=${settings.theme}]`).checked = true;
  sheet.querySelector(`input[name=steer][value=${settings.steer}]`).checked = true;
  revealNote();
  sheet.showModal();
};
sheet.addEventListener("change", (e) => {
  const { name, value } = e.target;
  if (!(name in settings)) return;
  settings[name] = value;
  localStorage.setItem(name, value);
  if (name === "theme") applyTheme();
  revealNote();
  busy();
});
sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); }); // tap outside closes

document.getElementById("logout").onclick = async () => {
  await fetch("/api/logout", { method: "POST" });
  location.href = "/login";
};

phoneSel.onchange = loadModels;
welcome();
loadPhones();
setInterval(() => { if (!controller) loadPhones(); }, 30000);
