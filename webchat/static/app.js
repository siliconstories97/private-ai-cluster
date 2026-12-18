// Chat page logic. Chats are saved on the Pi (see store.py), so they come back on any device.
const log = document.getElementById("log");
const thread = document.getElementById("thread");
const form = document.getElementById("f");
const box = document.getElementById("q");
const sendBtn = document.getElementById("send");
const modelSel = document.getElementById("model");
const phoneSel = document.getElementById("phone");
const phoneDot = document.getElementById("phone-dot");
const sheet = document.getElementById("sheet");
const side = document.getElementById("side");
const chatList = document.getElementById("chat-list");

let convo = [];        // this chat so far: [{role, content}]
let controller = null; // set while an answer is being written
let phoneUp = {};      // phone name -> true/false, from the last check
let waiting = [];      // messages typed while Guru was answering: [{text, bubble}]
let steering = false;  // true when the current answer was stopped by a new message
let chatId = 0;        // goes up on "New chat", so an old answer can't land in a new chat
let currentId = null;  // the saved chat on screen (made on the Pi at your first message)
let chats = [];        // the saved chats list: [{id, title, updated}]
let memory = [];       // the Memory list, shared by all chats and devices
let me = "";           // who is logged in (from /api/me), for the greeting

// Settings are kept in this browser (localStorage), not on the Pi.
const stored = (key, allowed) => (allowed.includes(localStorage.getItem(key)) ? localStorage.getItem(key) : allowed[0]);
const settings = {
  reveal: stored("reveal", ["all", "live"]),        // "all at once" or "word by word"
  theme: stored("theme", ["auto", "light", "dark"]),
  steer: stored("steer", ["interrupt", "queue"]), // what Send does while Guru answers
};

// Example questions on the welcome screen: [title, rest, icon].
const EXAMPLES = [
  ["Explain SSH tunnels", "like I'm a beginner", "i-globe"],
  ["Write a bash one-liner", "to show free disk space", "i-term"],
  ["Give me 3 ideas", "for a Raspberry Pi project", "i-bulb"],
  ["What is a port?", "in two sentences", "i-plug"],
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

// One message on screen. An answer starts with a small "Guru" line that says
// which model on which phone wrote it (when we know).
function row(role, source) {
  thread.querySelector(".welcome")?.remove();
  thread.classList.remove("empty");
  const r = el("div", "row " + role);
  if (role === "assistant") {
    const who = el("div", "byline");
    who.append(logoEl(), el("b", "", "Guru"));
    if (source) who.append(el("span", "", source));
    r.append(who);
  }
  const b = el("div", "bubble");
  r.append(b);
  thread.append(r);
  return b;
}

// Your message, with a small "Remember" button that adds it to Memory.
function userRow(text) {
  const bubble = row("user");
  bubble.textContent = text;
  const btn = el("button", "remember", "Remember");
  btn.type = "button";
  btn.title = "Add this message to Guru's Memory";
  btn.onclick = async () => {
    if (await saveMemory([...memory, text])) {
      btn.textContent = "Remembered ✓";
      btn.classList.add("done");
    }
  };
  bubble.parentElement.append(btn);
  return bubble;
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

// "Good morning", "Good afternoon" or "Good evening", by this device's clock.
function greeting() {
  const h = new Date().getHours();
  const part = h < 5 ? "evening" : h < 12 ? "morning" : h < 17 ? "afternoon" : "evening";
  const name = me ? ", " + me.charAt(0).toUpperCase() + me.slice(1) : "";
  return `Good ${part}${name}`;
}

function welcome() {
  const w = el("div", "welcome");
  w.append(el("h2", "", greeting()),
    el("p", "", "What shall we work on? Answers are written on your own phone, not in the cloud."));
  const chips = el("div", "chips");
  for (const [title, rest, icon] of EXAMPLES) {
    const b = el("button");
    b.type = "button";
    const i = el("span", "chip-icon");
    i.innerHTML = `<svg aria-hidden="true"><use href="#${icon}"/></svg>`; // a fixed icon from EXAMPLES
    const words = el("span", "chip-text");
    words.append(el("b", "", title), el("small", "", rest));
    b.append(i, words);
    b.onclick = () => { box.value = `${title} ${rest}`; updateSend(); form.requestSubmit(); };
    chips.append(b);
  }
  w.append(chips);
  thread.replaceChildren(w);
  thread.classList.add("empty"); // centres the welcome on the screen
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
  const mine = new AbortController();
  controller = mine; // set at once, so the button turns to Stop
  busy(true);
  convo.push({ role: "user", content: text });
  if (bubble) {
    bubble.parentElement.classList.remove("queued");
    bubble.parentElement.querySelector(".queued-label")?.remove();
  } else userRow(text);
  toBottom();

  // The first message of a new chat creates the chat on the Pi.
  if (!currentId) {
    const r = await fetch("/api/chats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: text }),
    });
    if (r.status === 401) return (location.href = "/login");
    if (myChat !== chatId) { // "New chat" was pressed meanwhile
      if (controller === mine) controller = null;
      return busy();
    }
    if (r.ok) {
      currentId = (await r.json()).id;
      window.history.replaceState(null, "", "#" + currentId);
      loadChats();
    }
  }

  const phone = phoneSel.value;
  const model = modelSel.value;
  const out = row("assistant", `${model} on ${phone}`);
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
      if (controller !== mine) return; // finished meanwhile; finish() draws the end state
      const stick = nearBottom();
      renderAnswer(answerEl, answer);
      answerEl.lastElementChild?.classList.add("cursor");
      if (out.firstChild !== answerEl) { indicator.stop(); out.replaceChildren(answerEl); }
      if (stick) toBottom();
    });
  };

  const started = performance.now();
  let failed = false;
  try {
    const r = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, model, chat_id: currentId, messages: convo }),
      signal: mine.signal,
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
    const stopped = mine.signal.aborted;
    if (myChat !== chatId) { // "New chat" or another chat was opened meanwhile
      if (controller === mine) controller = null;
      return busy();
    }
    const steered = steering;
    steering = false;
    controller = null;
    busy(false);
    if (answer) {
      // A partial answer stays in the history, so the model sees what it
      // had said before your new message.
      convo.push({ role: "assistant", content: answer });
      setTimeout(loadChats, 500); // the Pi has saved it; refresh the list order
      finish(out, answerEl, answer, {
        phone, model, stats, failed,
        stopped: steered ? "interrupted" : stopped || failed ? "stopped" : "",
        seconds: (performance.now() - started) / 1000,
      });
    } else {
      out.parentElement.remove(); // nothing was written: remove the indicator
      // Keep the question if you are steering (your next message adds to it);
      // otherwise drop it, so it can be asked again.
      if (!steered) convo.pop();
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
  const bits = [`${info.seconds.toFixed(1)} s`];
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
    : "Ask Guru anything…";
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
  const bubble = userRow(text);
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
// ---------- saved chats ----------
// Leave whatever is on screen: stop an answer, forget waiting messages.
function leaveChat() {
  chatId++;
  waiting = [];
  controller?.abort();
  convo = [];
}

function newChat() {
  leaveChat();
  currentId = null;
  window.history.replaceState(null, "", location.pathname);
  welcome();
  drawChats();
  closeSide();
  box.focus();
}

async function openChat(id) {
  leaveChat();
  const myChat = chatId;
  const r = await fetch("/api/chats/" + encodeURIComponent(id));
  if (r.status === 401) return (location.href = "/login");
  if (myChat !== chatId) return;
  if (!r.ok) { currentId = null; welcome(); return showError("That chat was not found. It may have been deleted."); }
  const chat = await r.json();
  currentId = chat.id;
  window.history.replaceState(null, "", "#" + chat.id);
  convo = chat.messages || [];
  thread.replaceChildren();
  if (!convo.length) welcome();
  for (const m of convo) {
    if (m.role === "user") userRow(m.content);
    else {
      const out = row("assistant");
      const md = el("div", "md");
      out.append(md);
      renderAnswer(md, m.content);
      const meta = el("div", "meta");
      const btn = el("button");
      btn.type = "button";
      btn.innerHTML = '<svg><use href="#i-copy"/></svg>'; // a fixed icon
      btn.append(el("span", "", "Copy"));
      btn.onclick = () => copy(m.content, btn);
      meta.append(btn);
      out.append(meta);
    }
  }
  drawChats();
  closeSide();
  toBottom();
}

async function loadChats() {
  const r = await fetch("/api/chats");
  if (!r.ok) return;
  chats = (await r.json()).chats;
  drawChats();
}

const ICON_EDIT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>';
const ICON_TRASH = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>';

function drawChats() {
  chatList.replaceChildren();
  if (!chats.length) chatList.append(el("div", "chat-empty", "Your chats will appear here."));
  for (const c of chats) {
    const item = el("div", "chat-item" + (c.id === currentId ? " active" : ""));
    const open = el("button", "open", c.title);
    open.type = "button";
    open.title = c.title;
    open.onclick = () => openChat(c.id);
    const ren = el("button", "act");
    ren.type = "button";
    ren.title = "Rename";
    ren.innerHTML = ICON_EDIT; // fixed icon
    ren.onclick = () => renameChat(c, item);
    const del = el("button", "act");
    del.type = "button";
    del.title = "Delete";
    del.innerHTML = ICON_TRASH; // fixed icon
    // First tap asks "Delete?", a second tap within 3 seconds deletes.
    del.onclick = async () => {
      if (!del.classList.contains("confirm")) {
        del.classList.add("confirm");
        del.textContent = "Delete?";
        setTimeout(() => { if (del.isConnected) drawChats(); }, 3000);
        return;
      }
      await post(`/api/chats/${c.id}/delete`, {});
      if (c.id === currentId) newChat();
      loadChats();
    };
    item.append(open, ren, del);
    chatList.append(item);
  }
}

function renameChat(c, item) {
  const input = el("input");
  input.value = c.title;
  input.maxLength = 80;
  item.replaceChildren(input);
  input.focus();
  input.select();
  let done = false;
  const save = async (keep) => {
    if (done) return;
    done = true;
    if (keep && input.value.trim()) await post(`/api/chats/${c.id}/rename`, { title: input.value });
    loadChats();
  };
  input.onkeydown = (e) => {
    if (e.key === "Enter") save(true);
    if (e.key === "Escape") save(false);
  };
  input.onblur = () => save(true);
}

async function post(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (r.status === 401) location.href = "/login";
  return r;
}

function closeSide() { side.classList.remove("open"); }
document.getElementById("menu").onclick = () => side.classList.add("open");
document.getElementById("scrim").onclick = closeSide;
document.getElementById("new-chat").onclick = newChat;
document.getElementById("clear").onclick = newChat;

// ---------- memory ----------
async function loadMemory() {
  const r = await fetch("/api/memory");
  if (r.ok) memory = (await r.json()).memory;
  drawMemory();
}

async function saveMemory(items) {
  const r = await post("/api/memory", { memory: items });
  if (!r.ok) return false;
  memory = (await r.json()).memory;
  drawMemory();
  return true;
}

function drawMemory() {
  const list = document.getElementById("memory-list");
  list.replaceChildren();
  if (!memory.length) list.append(el("li", "none", "Nothing yet. For example: \"I have 3 phones called node1, node2 and node3.\""));
  memory.forEach((text, i) => {
    const li = el("li");
    const x = el("button", "", "×");
    x.type = "button";
    x.title = "Forget this";
    x.setAttribute("aria-label", "Forget this");
    x.onclick = () => saveMemory(memory.filter((_, j) => j !== i));
    li.append(el("span", "", text), x);
    list.append(li);
  });
}

const memInput = document.getElementById("memory-input");
document.getElementById("memory-add").onclick = async () => {
  const text = memInput.value.trim();
  if (text && await saveMemory([...memory, text])) memInput.value = "";
  memInput.focus();
};
memInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); document.getElementById("memory-add").click(); }
});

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

// Who is logged in, shown at the top of Settings, so a shared iPad shows
// whose chats these are.
async function loadMe() {
  const r = await fetch("/api/me");
  if (!r.ok) return;
  const { user } = await r.json();
  me = user;
  const h2 = thread.querySelector(".welcome h2");
  if (h2) h2.textContent = greeting(); // the welcome was drawn before we knew the name
  document.getElementById("who").textContent = `Logged in as ${user}`;
  document.getElementById("who-initial").textContent = user.charAt(0).toUpperCase();
}

document.getElementById("logout").onclick = async () => {
  await fetch("/api/logout", { method: "POST" });
  location.href = "/login";
};

phoneSel.onchange = loadModels;
// Open the chat named in the address (#id), so a refresh keeps your place.
const fromAddress = location.hash.slice(1);
if (/^[0-9a-f]{16}$/.test(fromAddress)) openChat(fromAddress);
else welcome();
loadChats();
loadMemory();
loadMe();
loadPhones();
setInterval(() => { if (!controller) loadPhones(); }, 30000);
