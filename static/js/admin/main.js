/* The Admin page's script (static/admin.html).
 *
 * Each file in static/js/admin/ is one tab or shared part -- util, overview,
 * usage, home, owners, access, users, signins -- and imports what
 * it uses from the others; until 2026-10-15 they were one 3,600-line
 * static/admin.js. This file holds the tabs and boots the page: the
 * sign-in watch on fetch, who is signed in, then the Overview.
 */

import { $, closeSheet, session, show } from "./util.js";
import { watchForExpiredSession } from "../shared/http.js";
import {
  renderAutoSync, renderConfiguration, renderEnvironment, renderIntegrations, renderMigrations,
  renderQueues, renderSyncNotice
} from "./overview.js";
import { loadUsage, renderDims, renderRanges } from "./usage.js";
import { loadHubSettings, loadPromoted } from "./home.js";
import { loadOwners } from "./owners.js";
import { loadTerms } from "./terms.js";
import { loadCollections } from "./collections.js";
import { loadLinks } from "./consensus_links.js";
import { loadGxcTab } from "./access.js";
import { loadAccess, loadDisclaimer, loadLicences, loadTokens } from "./users.js";
import { loadActivity, renderActRanges } from "./signins.js";

/* When the session runs out with the page open: off to sign in and back
 * here (static/js/shared/http.js). A 401 without X-Sign-In still means
 * "the admin password has not been entered", and is left alone. */
watchForExpiredSession();

/* The tabs down the left. The tab is in the
 * address (#usage, #access), so a refresh or a shared link opens the
 * same one. */
var PANELS = { overview: "tabOverview", home: "tabHome",
               reports: "tabReports", terms: "tabTerms", collections: "tabCollections", links: "tabLinks",
               internal: "tabInternal", usage: "tabUsage",
               access: "tabAccess", activity: "tabActivity" };

/* Manage Advanced Video Demos without View Admin (Liwei, 2026-11-29): the
 * page opens at that one tab, and the others are not offered -- their APIs
 * would refuse anyway. */
function collectionsOnly() {
  return (session.permissions || []).indexOf("view_admin") < 0
    && (session.permissions || []).indexOf("manage_collections") >= 0;
}

function tabFromHash() {
  if (collectionsOnly()) return "collections";
  var name = location.hash.replace("#", "");
  return PANELS[name] ? name : "overview";
}

function showTab(name) {
  if (!PANELS[name]) name = "overview";
  if (collectionsOnly()) name = "collections";
  Object.keys(PANELS).forEach(function (k) { $(PANELS[k]).hidden = k !== name; });
  document.querySelectorAll("#adminTabs .tab").forEach(function (t) {
    var on = t.dataset.tab === name;
    t.classList.toggle("tab--on", on);
    t.setAttribute("aria-selected", on ? "true" : "false");
    // The page's title is the tab open (the menu is down the left, 2026-10-28).
    if (on) $("pageTitle").textContent = t.textContent.trim();
  });
  // A panel's first heading that only repeats the title goes; what sits
  // beside it (Hub usage's period buttons) stays.
  var first = $(PANELS[name]).querySelector("section .section-head h2");
  if (first && first.textContent.trim().toLowerCase()
      === $("pageTitle").textContent.toLowerCase()) first.hidden = true;
  if (name === "access") { loadAccess(); loadLicences(); loadDisclaimer(); loadTokens(); }
  if (name === "internal") loadGxcTab();
  if (name === "reports") loadOwners();
  if (name === "terms") loadTerms();
  if (name === "collections") loadCollections();
  if (name === "links") loadLinks();
  if (name === "activity") { renderActRanges(); loadActivity(); }
  if (name === "usage") loadUsage();
}

document.querySelectorAll("#adminTabs .tab").forEach(function (t) {
  t.addEventListener("click", function () {
    history.replaceState(null, "", t.dataset.tab === "overview" ? "#" : "#" + t.dataset.tab);
    showTab(t.dataset.tab);
  });
});

function load() {
  return fetch("/api/admin/overview", { headers: { "Accept": "application/json" } })
    .then(function (r) {
      if (r.status === 401) { show("loginView"); return null; }
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (d) {
      if (!d) return;
      renderSyncNotice(d.sync_alerts);
      renderEnvironment(d.environment);
      renderIntegrations(d.integrations);
      renderAutoSync(d.auto_sync);
      loadPromoted();
      loadHubSettings();
      showTab(tabFromHash());
      renderQueues(d);
      renderConfiguration(d.configuration);
      renderMigrations();
      renderRanges();
      renderDims();
      $("loadedAt").textContent = "Loaded " + new Date().toLocaleString();
      show("dashView");
    })
    .catch(function (err) {
      console.error("[admin]", err);
      window.alert("Could not load the overview: " + err.message);
    });
}

function loadCollectionsOnly() {
  document.querySelectorAll("#adminTabs .tab").forEach(function (t) {
    t.hidden = t.dataset.tab !== "collections";
  });
  document.querySelectorAll("#adminTabs .side__group").forEach(function (g) { g.hidden = true; });
  // Content health needs Maintain content; offered only to who has it.
  var health = document.querySelector('.side__hub[href="/content-health"]');
  if (health && (session.permissions || []).indexOf("maintain_content") < 0) health.hidden = true;
  $("envBanner").hidden = true;
  showTab("collections");
  $("loadedAt").textContent = "Loaded " + new Date().toLocaleString();
  show("dashView");
}

function boot() {
  fetch("/api/admin/session").then(function (r) { return r.json(); })
    .then(function (s) {
      Object.assign(session, s);
      if (!s.signed_in) { show(s.configured ? "loginView" : "offView"); return; }
      if (collectionsOnly()) { loadCollectionsOnly(); return; }
      load();
    });
}

$("loginForm").addEventListener("submit", function (e) {
  e.preventDefault();
  $("loginErr").textContent = "";
  fetch("/api/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: $("u").value, password: $("p").value }),
  }).then(function (r) {
    if (r.ok) { $("p").value = ""; boot(); return; }
    // One message for both halves -- see the endpoint's own docstring.
    $("loginErr").textContent = r.status === 503
      ? "No admin is configured on this deployment."
      : "That username and password did not match.";
  });
});

$("logoutBtn").addEventListener("click", function () {
  // A signed-in person leaves the Hub session itself; the shared password
  // only drops its own cookie.
  if (session.via === "sso") { location.assign("/logout"); return; }
  fetch("/api/admin/logout", { method: "POST" }).then(function () {
    show("loginView");
  });
});

$("refreshBtn").addEventListener("click", function () {
  if (collectionsOnly()) loadCollections(); else load();
});
// overview.js asks for this after a sync; a tab's address changing (the
// Admin log link on a tab's Recent changes) opens that tab.
document.addEventListener("admin:reload", load);
window.addEventListener("hashchange", function () { showTab(tabFromHash()); });

$("sheetClose").addEventListener("click", closeSheet);
$("overlay").addEventListener("click", function (e) {
  // Only the backdrop closes it: a click inside the sheet is someone
  // reading, not someone leaving. Esc: the sheet's dialog (util.js).
  if (e.target === $("overlay")) closeSheet();
});

boot();


