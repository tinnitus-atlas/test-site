// A fixed "Approve drafts" button on every editor screen, with the number of reviews waiting when the editor's own
// sign-in can read them (the count is left out otherwise; the button always works). Sends the editor's key only to
// GitHub's API.
(function () {
  "use strict";
  var a = document.createElement("a");
  a.href = "review/";
  a.textContent = "Approve drafts";
  a.setAttribute("aria-label", "Approve drafts");
  a.style.cssText = "position:fixed;right:18px;bottom:18px;z-index:2147483000;background:#2457d6;color:#fff;" +
    "font:600 14px/1 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;padding:11px 16px;border-radius:99px;" +
    "text-decoration:none;box-shadow:0 2px 10px rgba(0,0,0,.18)";
  function add() { document.body.appendChild(a); }
  if (document.body) { add(); } else { document.addEventListener("DOMContentLoaded", add); }

  var token = null;
  try { var u = JSON.parse(localStorage.getItem("sveltia-cms.user") || "null"); token = u && u.token; } catch (e) {}
  if (!token) { return; }
  fetch("config.yml", { cache: "no-store" }).then(function (r) { return r.text(); }).then(function (text) {
    var m = text.match(/^\s*repo:\s*["']?([A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+)["']?\s*(?:#.*)?$/m);
    if (!m || m[1] === "OWNER/REPO") { return null; }
    return fetch("https://api.github.com/repos/" + m[1] + "/pulls?state=open&per_page=100", {
      headers: { "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json" }, cache: "no-store"
    }).then(function (r) { return r.ok ? r.json() : null; });
  }).then(function (prs) {
    if (!prs) { return; }
    var n = prs.filter(function (p) { return /^Nightly proposals /.test(p.title || ""); }).length;
    if (n) { a.textContent = "Approve drafts (" + n + " waiting)"; }
  }).catch(function () {});
})();
