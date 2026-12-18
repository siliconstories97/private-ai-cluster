document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = document.getElementById("go");
  const err = document.getElementById("err");
  btn.disabled = true;
  err.textContent = "";
  try {
    const r = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: document.getElementById("name").value,
        password: document.getElementById("pw").value,
      }),
    });
    if (r.ok) { location.href = "/"; return; }
    err.textContent = (await r.json()).error || "Login failed";
  } catch {
    err.textContent = "Cannot reach the Pi.";
  }
  btn.disabled = false;
});
