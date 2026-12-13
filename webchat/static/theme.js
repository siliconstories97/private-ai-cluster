// Runs before the page is drawn, so a chosen theme never flashes the wrong colours.
// The choice ("auto", "light" or "dark") is kept in this browser only.
(function () {
  const t = localStorage.getItem("theme");
  if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
})();
