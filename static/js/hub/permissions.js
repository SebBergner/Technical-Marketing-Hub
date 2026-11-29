/* What the signed-in person may do (backend/access.py), and the
 * html.hub-no-* classes that hide what they may not.
 *
 * Part of the Hub page's script, split out of static/hub-api.js on
 * 2026-10-14; static/js/hub/main.js loads it. */

/* ── what this person may do (backend/access.py, 2026-10-06) ─────────
 *
 * The server refuses whatever a person's groups do not allow; this only
 * hides the controls that would be refused, so nobody is offered a button
 * that answers "not permitted". One class on <html> per missing
 * permission, and CSS does the hiding -- the links are built in many
 * places, but every one of them points at the same two endpoints, and the
 * request form is opened from one nav item. Nothing is hidden until the
 * answer arrives, and nothing at all if it never does.
 */
import { el } from "../shared/dom.js";
import { showSyncNotice } from "../shared/sync-notice.js";

/* What this person may do, once known; [] if it never arrives. */
var hubPermissions = Promise.resolve([]);

/* A failed sync, at the top of the page (D4, 2026-11-29). The server sends
 * `sync_alerts` only to View Admin and Maintain content; Admin's own page
 * has the history, so the link is there only for those who can open it. */
function syncNotice(d, granted) {
  var toAdmin = granted.indexOf("view_admin") >= 0;
  showSyncNotice(document.querySelector(".orion-workarea"), d.sync_alerts, function () {
    if (!toAdmin) return null;
    var a = el("a", null, "Sync history →");
    a.href = "/admin";
    return a;
  });
}

function applyPermissions() {
  hubPermissions = fetch("/api/auth/me")
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      var granted = d && d.user && d.user.permissions;
      if (!granted) return [];
      // Not a permission: being on Elio's Consensus licence list
      // (backend/consensus_licenses.py, 2026-10-28), which shows Create
      // DemoBoard. Carried here so the page asks in one place.
      granted = granted.slice();
      if (d.consensus_licensed) granted.push("consensus_licensed");
      // Nor is being a partner, which renames Share Internally (2026-10-29).
      if (d.user.is_partner) granted.push("is_partner");
      // New Asset Inquiry: any PTC employee, not partners (Liwei,
      // 2026-11-08; backend/routers/requests.py may_submit). Its name and
      // email start as the signed-in person's.
      if (!d.user.is_partner) {
        ["navRequestAsset", "navContribute"].forEach(function (id) {
          var el = document.getElementById(id);
          if (el) el.hidden = false;
        });
        var who = { reqName: d.user.name, reqEmail: d.user.email };
        Object.keys(who).forEach(function (id) {
          var input = document.getElementById(id);
          if (input && who[id] && !input.value) input.value = who[id];
        });
      }
      ["download", "preview", "create_demo"].forEach(function (p) {
        document.documentElement.classList.toggle("hub-no-" + p, granted.indexOf(p) < 0);
      });
      // Shown only once granted, so nothing flashes before the answer:
      // the Value Roadmap filters (2026-11-24, unreviewed AI output).
      document.documentElement.classList.toggle(
        "hub-can-view_value_roadmap", granted.indexOf("view_value_roadmap") >= 0);
      syncNotice(d, granted);
      return granted;
    })
    .catch(function () { return []; });
}

export {
  applyPermissions, hubPermissions
};
