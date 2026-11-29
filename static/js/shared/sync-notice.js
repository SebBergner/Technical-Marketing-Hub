/* The sync-failure notice: one slim line at the top of the Hub and Admin
 * pages when the latest sync of a source failed (D4, Liwei 2026-11-29).
 *
 * The server decides who is told (backend/sync_notice.py: View Admin or
 * Maintain content, never partners) and what is current: a source's next
 * successful run takes it off the list by itself. This file only draws the
 * list it is given and remembers, in this browser, what was dismissed --
 * per source and failure time, so a newer failure of the same source shows
 * again.
 *
 * The page passes where to put it and, per failure, the link to its history
 * (Admin opens the source's Sync history; the Hub links to Admin for those
 * who may open it). Plain ES module, no build step. */

import { when } from "./dates.js";
import { el } from "./dom.js";

var KEY = "tmh-sync-notice-dismissed";

/* Stored timestamps are UTC without a zone ("2026-11-29T06:00:12"); read
 * bare, a browser would take them for local time. */
function utc(iso) {
  return /([zZ]|[+-]\d\d:?\d\d)$/.test(iso) ? iso : iso + "Z";
}

function keyOf(alert) { return alert.source + "@" + alert.at; }

function dismissedKeys() {
  try { return JSON.parse(window.localStorage.getItem(KEY)) || []; }
  catch (e) { return []; }
}

/* Only the failures still current are kept, so the list never grows. */
function remember(keys) {
  try { window.localStorage.setItem(KEY, JSON.stringify(keys)); }
  catch (e) { /* private window: it comes back on the next load */ }
}

/* host: the element the notice goes first into.
 * alerts: [{source, label, at, error}] from /api/auth/me or the Admin
 * overview; missing or empty draws nothing.
 * historyLink(alert): an element to put after the error, or null. */
function showSyncNotice(host, alerts, historyLink) {
  var old = document.getElementById("syncNotice");
  if (old) old.remove();
  if (!host || !alerts || !alerts.length) return;

  var gone = dismissedKeys();
  var current = alerts.map(keyOf);
  // Forget dismissals of failures that are no longer current.
  remember(gone.filter(function (k) { return current.indexOf(k) >= 0; }));
  var shown = alerts.filter(function (a) { return gone.indexOf(keyOf(a)) < 0; });
  if (!shown.length) return;

  var box = el("div", "sync-notice");
  box.id = "syncNotice";
  box.setAttribute("role", "status");
  var list = el("div", "sync-notice__list");
  shown.forEach(function (a) {
    var line = el("div", "sync-notice__line");
    line.appendChild(el("strong", null, a.label + " sync failed"));
    line.appendChild(el("span", "sync-notice__when", " · " + when(utc(a.at)) + " · "));
    line.appendChild(el("span", "sync-notice__error", a.error));
    var link = historyLink ? historyLink(a) : null;
    if (link) {
      link.classList.add("sync-notice__link");
      line.appendChild(link);
    }
    list.appendChild(line);
  });
  box.appendChild(list);

  var close = el("button", "sync-notice__close", "×");
  close.type = "button";
  close.title = "Dismiss. It shows again if this sync fails again.";
  close.setAttribute("aria-label", "Dismiss the sync failure notice");
  close.addEventListener("click", function () {
    remember(dismissedKeys().concat(shown.map(keyOf)));
    box.remove();
  });
  box.appendChild(close);

  host.insertBefore(box, host.firstChild);
}

export { showSyncNotice };
