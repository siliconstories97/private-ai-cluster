// The login page: log in, create an account, or reset a forgotten password.
// One panel shows at a time, picked by the address: /login, /login#register,
// /login#forgot. Every check that matters happens again on the Pi.

// A "Show" button inside every password box, so you can check what you typed.
// It only switches the box between hidden dots and plain text, in this
// browser; nothing is sent anywhere.
for (const input of document.querySelectorAll("input[type=password]")) {
  const wrap = document.createElement("div");
  wrap.className = "pw";
  input.replaceWith(wrap);
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "show";
  btn.textContent = "Show";
  btn.setAttribute("aria-label", "Show password");
  btn.setAttribute("aria-pressed", "false");
  btn.addEventListener("click", () => {
    const showing = input.type === "text";
    input.type = showing ? "password" : "text";
    btn.textContent = showing ? "Show" : "Hide";
    btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    btn.setAttribute("aria-pressed", String(!showing));
    input.focus();
  });
  wrap.append(input, btn);
}

const panels = ["login", "register", "forgot"].map((id) => document.getElementById(id));

function show() {
  const want = location.hash.slice(1) || "login";
  for (const p of panels) p.hidden = p.id !== (panels.some((q) => q.id === want) ? want : "login");
  const form = panels.find((p) => !p.hidden);
  form.querySelector(".err").textContent = "";
  for (const b of document.querySelectorAll(".pw .show[aria-pressed=true]")) b.click();
  form.querySelector("input").focus();
}
window.addEventListener("hashchange", show);
show();

// "Create an account" shows only while the owner has registering turned on.
fetch("/api/register").then((r) => r.json()).then((d) => {
  document.querySelector(".reg-link").hidden = !d.open;
}).catch(() => {});

async function send(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  let data = {};
  try { data = await r.json(); } catch { /* not JSON */ }
  return { ok: r.ok, data };
}

// Runs one form's action with the button disabled and errors shown under it.
function handle(form, action) {
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = form.querySelector("button[type=submit]");
    const err = form.querySelector(".err");
    btn.disabled = true;
    err.textContent = "";
    try {
      const problem = await action(Object.fromEntries(new FormData(form)));
      if (problem) err.textContent = problem;
    } catch {
      err.textContent = "Cannot reach the Pi.";
    }
    btn.disabled = false;
  });
}

// Logged in: go to the chat page. Otherwise: return the error to show.
async function enter(url, body) {
  const { ok, data } = await send(url, body);
  if (ok) { location.href = "/"; return ""; }
  return data.error || "Something went wrong";
}

handle(panels[0], (f) => enter("/api/login", { name: f.name, password: f.password }));

handle(panels[1], (f) => {
  if (f.password !== f.password2) return "The two passwords are not the same.";
  return enter("/api/register", {
    name: f.name, password: f.password, question: f.question, answer: f.answer,
  });
});

// Forgot password: first the name (to show the question), then the answer
// and a new password.
const forgot = panels[2];
const step2 = forgot.querySelector(".step2");
forgot.elements.name.addEventListener("input", () => {
  step2.hidden = true;
  forgot.querySelector("button[type=submit]").textContent = "Next";
  for (const i of step2.querySelectorAll("input")) i.required = false;
});
handle(forgot, async (f) => {
  if (step2.hidden) {
    const { ok, data } = await send("/api/forgot/question", { name: f.name });
    if (!ok) return data.error || "Something went wrong";
    forgot.querySelector(".question").textContent = data.question;  // text, never HTML
    step2.hidden = false;
    for (const i of step2.querySelectorAll("input")) i.required = true;
    forgot.querySelector("button[type=submit]").textContent = "Set new password";
    forgot.elements.answer.focus();
    return "";
  }
  if (f.password !== f.password2) return "The two new passwords are not the same.";
  return enter("/api/forgot", { name: f.name, answer: f.answer, password: f.password });
});
