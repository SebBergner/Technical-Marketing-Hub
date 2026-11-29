/* Admin -> Advanced Video Demos (Liwei, 2026-11-29; backend/routers/collections.py).
 *
 * Every Advanced Video Demo in one place -- SharePoint videos played one
 * after another on the Hub -- to create, change and delete. Needs Manage
 * Advanced Video Demos, its own permission, which also opens the Admin page
 * at this tab alone for someone without View Admin (main.js). The Hub's own
 * editor (the collection page's Edit, a video's Manage -> Add to...) uses
 * the same API and the same permission. Every change is in the Admin log.
 *
 * Part of the Admin page's script; static/js/admin/main.js loads it. */

import { $, actorWord, session } from "./util.js";
import { when } from "../shared/dates.js";
import { el } from "../shared/dom.js";
import { fetchJSON } from "../shared/http.js";
import { loadChanges } from "./access.js";

var LABEL = "Advanced Video Demo";
var rows = [];
var bound = false;

function canEdit() {
  return (session.permissions || []).indexOf("manage_collections") >= 0;
}

function api(method, url, body) {
  return fetchJSON(url, { method: method, body: body || undefined });
}

function button(label, cls, onClick) {
  var b = el("button", cls || null, label);
  b.type = "button";
  if (onClick) b.addEventListener("click", onClick);
  return b;
}

function length(seconds) {
  if (!seconds) return "—";
  var h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = seconds % 60;
  var two = function (n) { return (n < 10 ? "0" : "") + n; };
  return h ? h + ":" + two(m) + ":" + two(s) : m + ":" + two(s);
}

function hubLink(id, text) {
  var a = el("a", null, text);
  a.href = "/#/collection/" + encodeURIComponent(id);
  a.target = "_blank";
  a.rel = "noopener";
  return a;
}

/* ── the list ─────────────────────────────────────────────────────────── */
function loadCollections() {
  bind();
  $("avNew").hidden = !canEdit();
  // The Admin log needs View Admin; without it the section would stay empty.
  var logs = (session.permissions || []).indexOf("view_admin") >= 0;
  $("avChangesSection").hidden = !logs;
  if (logs) loadChanges("avChanges", "Advanced Video Demos");
  return api("GET", "/api/collections").then(function (d) {
    rows = d.items;
    if (!$("avEditor").hidden) return;
    render();
  }).catch(function (err) { $("avBody").textContent = "Could not load: " + err.message; });
}

function render() {
  var host = $("avBody");
  var words = $("avFilter").value.toLowerCase().split(/\s+/).filter(Boolean);
  var shown = rows.filter(function (r) {
    var text = (r.title + " " + (r.consensus_demo ? r.consensus_demo.title : "")).toLowerCase();
    return words.every(function (w) { return text.indexOf(w) >= 0; });
  });
  $("avCount").textContent = shown.length === rows.length
    ? rows.length + (rows.length === 1 ? " " + LABEL : " " + LABEL + "s")
    : shown.length + " of " + rows.length;
  host.innerHTML = "";
  if (!shown.length) {
    host.appendChild(el("div", "faint", rows.length ? "None matches."
      : "None yet." + (canEdit() ? " Create the first one above." : "")));
    return;
  }
  var table = el("table", "av-table");
  var head = el("tr");
  ["Title", "Videos", "Length", "Consensus playlist", "Last changed", ""].forEach(function (h) {
    head.appendChild(el("th", null, h));
  });
  var thead = el("thead");
  thead.appendChild(head);
  table.appendChild(thead);
  var body = el("tbody");
  shown.forEach(function (r) { body.appendChild(listRow(r)); });
  table.appendChild(body);
  host.appendChild(table);
}

function listRow(r) {
  var tr = el("tr");
  var title = el("td", "av-title");
  title.appendChild(hubLink(r.id, r.title));
  tr.appendChild(title);
  var videos = el("td", "num");
  videos.appendChild(document.createTextNode(String(r.shown)));
  if (r.unavailable) {
    var gone = el("span", "pill pill--warn", r.unavailable + " not shown");
    gone.title = "Archived, hidden or no longer in the catalogue: left out on the Hub.";
    gone.style.marginLeft = "6px";
    videos.appendChild(gone);
  }
  tr.appendChild(videos);
  tr.appendChild(el("td", "num", length(r.duration_seconds)));
  var cons = el("td", "av-cons");
  if (r.consensus_demo && r.consensus_demo.url) {
    var a = el("a", null, r.consensus_demo.title || r.consensus_uuid);
    a.href = r.consensus_demo.url;
    a.target = "_blank";
    a.rel = "noopener";
    cons.appendChild(a);
  } else if (r.consensus_uuid) {
    cons.appendChild(el("span", "faint", r.consensus_uuid));
    cons.title = "Not a Consensus demo the Hub has: nothing is hidden for it.";
  } else {
    cons.appendChild(el("span", "faint", "—"));
  }
  tr.appendChild(cons);
  var changed = el("td", "av-when faint");
  changed.textContent = r.updated_at ? when(r.updated_at) : "—";
  if (r.updated_by) changed.appendChild(el("div", null, actorWord(r.updated_by)));
  tr.appendChild(changed);
  var acts = el("td", "av-acts");
  if (canEdit()) {
    acts.appendChild(button("Edit", null, function () { openEditor(r.id); }));
    var del = button("Delete", "btn-danger");
    del.addEventListener("click", function () {
      if (del.dataset.armed !== "1") {
        del.dataset.armed = "1";
        del.textContent = "Delete it?";
        del.title = "Only the list goes; its videos stay on the Hub.";
        return;
      }
      del.disabled = true;
      api("DELETE", "/api/collections/" + encodeURIComponent(r.id))
        .then(loadCollections)
        .catch(function (err) { del.disabled = false; del.textContent = err.message; });
    });
    acts.appendChild(del);
  }
  tr.appendChild(acts);
  return tr;
}

function create() {
  var name = $("avNewTitle");
  var msg = $("avNewMsg");
  msg.textContent = "";
  if (!name.value.trim()) { name.focus(); return; }
  $("avNewBtn").disabled = true;
  api("POST", "/api/collections", { title: name.value, items: [] })
    .then(function (c) {
      name.value = "";
      return loadCollections().then(function () { openEditor(c.id); });
    })
    .catch(function (err) { msg.textContent = err.message; })
    .then(function () { $("avNewBtn").disabled = false; });
}

/* ── the editor ───────────────────────────────────────────────────────── */
/* Changes are kept here until Save, which sends them all at once. */
var draft = null;

function openEditor(id) {
  $("avList").hidden = true;
  $("avNew").hidden = true;
  var box = $("avEditor");
  box.hidden = false;
  box.innerHTML = "";
  box.appendChild(el("div", "faint", "Loading…"));
  api("GET", "/api/collections/" + encodeURIComponent(id)).then(function (d) {
    var byId = {};
    d.items.forEach(function (a) { byId[a.id] = a; });
    draft = { id: d.id, title: d.title, description: d.description || "",
              consensus_uuid: d.consensus_uuid || "", byId: byId,
              items: (d.item_ids || d.items.map(function (a) { return a.id; })).slice() };
    drawEditor();
  }).catch(function (err) {
    box.innerHTML = "";
    box.appendChild(el("div", "st-msg", "Could not open it: " + err.message));
    box.appendChild(button("Back to the list", null, closeEditor));
  });
}

function closeEditor() {
  draft = null;
  $("avEditor").hidden = true;
  $("avEditor").innerHTML = "";
  $("avList").hidden = false;
  $("avNew").hidden = !canEdit();
  loadCollections();
}

function field(label, input, hint) {
  var f = el("label", "av-field");
  f.appendChild(el("span", "av-field__label", label));
  f.appendChild(input);
  if (hint) f.appendChild(el("span", "faint av-field__hint", hint));
  return f;
}

function drawEditor() {
  var box = $("avEditor");
  box.innerHTML = "";
  var top = el("div", "av-ed__top");
  top.appendChild(button("← All " + LABEL + "s", "av-back", function () {
    if (draft && draft.dirty && !window.confirm("Leave without saving your changes?")) return;
    closeEditor();
  }));
  top.appendChild(hubLink(draft.id, "Open on the Hub ↗"));
  box.appendChild(top);

  var title = el("input");
  title.value = draft.title;
  title.maxLength = 120;
  title.addEventListener("input", function () { draft.title = title.value; dirty(); });
  box.appendChild(field("Title", title));
  var desc = el("textarea");
  desc.rows = 3;
  desc.value = draft.description;
  desc.addEventListener("input", function () { draft.description = desc.value; dirty(); });
  box.appendChild(field("Description", desc));
  var uuid = el("input");
  uuid.value = draft.consensus_uuid;
  uuid.placeholder = "e.g. 70dc179a-dd6e-4f80-8b25-0fd211eca9e3, or a Consensus link";
  uuid.addEventListener("input", function () { draft.consensus_uuid = uuid.value; dirty(); });
  box.appendChild(field("Consensus playlist (optional)", uuid,
    "The Consensus demo this list stands for. That demo is then hidden on the Hub, and "
    + "this page offers Open in Consensus."));

  var videos = el("div", "av-field");
  videos.appendChild(el("span", "av-field__label", "Videos, in the order they play"));
  var list = el("ol", "av-items");
  videos.appendChild(list);
  box.appendChild(videos);
  drawItems(list);
  box.appendChild(addBox(list));

  var bar = el("div", "av-ed__bar");
  var save = button("Save", "btn-primary");
  var msg = el("span", "st-msg");
  save.addEventListener("click", function () {
    save.disabled = true;
    msg.textContent = "";
    msg.classList.remove("st-msg--ok");
    api("PATCH", "/api/collections/" + encodeURIComponent(draft.id),
        { title: draft.title, description: draft.description,
          consensus_uuid: draft.consensus_uuid, items: draft.items })
      .then(function () {
        draft.dirty = false;
        msg.textContent = "Saved.";
        msg.classList.add("st-msg--ok");
        if (!$("avChangesSection").hidden) loadChanges("avChanges", "Advanced Video Demos");
        return api("GET", "/api/collections").then(function (d) { rows = d.items; });
      })
      .catch(function (err) { msg.textContent = err.message; })
      .then(function () { save.disabled = false; });
  });
  bar.appendChild(save);
  bar.appendChild(button("Cancel", null, function () {
    if (draft.dirty && !window.confirm("Throw away your changes?")) return;
    closeEditor();
  }));
  bar.appendChild(msg);
  box.appendChild(bar);
  setTimeout(function () { title.focus(); }, 0);
}

function dirty() { if (draft) draft.dirty = true; }

function drawItems(list) {
  list.innerHTML = "";
  if (!draft.items.length) {
    list.appendChild(el("li", "faint av-items__empty", "No videos yet: find them below."));
    return;
  }
  draft.items.forEach(function (id, i) {
    var a = draft.byId[id];
    var li = el("li", "av-item" + (a ? "" : " av-item--gone"));
    var info = el("div", "av-item__info");
    if (a) {
      var link = el("a", null, a.title);
      link.href = "/#/asset/" + encodeURIComponent(id);
      link.target = "_blank";
      link.rel = "noopener";
      info.appendChild(link);
      info.appendChild(el("span", "faint av-item__meta", [length(a.duration_seconds),
        (a.products || []).slice(0, 3).join(", ")].filter(function (x) { return x && x !== "—"; })
        .join(" · ")));
    } else {
      info.appendChild(el("span", null, id));
      info.appendChild(el("span", "faint av-item__meta",
        "Not shown on the Hub: archived, hidden or no longer in the catalogue."));
    }
    li.appendChild(info);
    var acts = el("div", "av-item__acts");
    var up = button("↑", null, function () { move(list, i, -1); });
    up.disabled = i === 0;
    up.title = "Earlier";
    var down = button("↓", null, function () { move(list, i, 1); });
    down.disabled = i === draft.items.length - 1;
    down.title = "Later";
    acts.appendChild(up);
    acts.appendChild(down);
    acts.appendChild(button("Remove", "btn-danger", function () {
      draft.items.splice(i, 1);
      dirty();
      drawItems(list);
    }));
    li.appendChild(acts);
    list.appendChild(li);
  });
}

function move(list, i, by) {
  var j = i + by;
  if (j < 0 || j >= draft.items.length) return;
  var t = draft.items[i];
  draft.items[i] = draft.items[j];
  draft.items[j] = t;
  dirty();
  drawItems(list);
}

/* Find a SharePoint video by title and add it at the end. */
function addBox(list) {
  var wrap = el("div", "av-add");
  var input = el("input");
  input.type = "search";
  input.placeholder = "Add a SharePoint video: type part of its title";
  input.autocomplete = "off";
  var results = el("div", "av-hits");
  wrap.appendChild(input);
  wrap.appendChild(results);
  var timer = null, seq = 0;
  input.addEventListener("input", function () {
    clearTimeout(timer);
    var q = input.value.trim();
    timer = setTimeout(function () {
      var mine = ++seq;
      results.innerHTML = "";
      if (q.length < 2) return;
      api("GET", "/api/assets?limit=10&type=video&source=sharepoint&q=" + encodeURIComponent(q))
        .then(function (page) {
          if (mine !== seq) return;
          results.innerHTML = "";
          var hits = page.items.filter(function (a) { return !a.collection; });
          if (!hits.length) {
            results.appendChild(el("div", "faint", "No SharePoint video matches."));
            return;
          }
          hits.forEach(function (a) {
            var row = el("div", "av-hit");
            var info = el("div", "av-item__info");
            info.appendChild(el("span", null, a.title));
            info.appendChild(el("span", "faint av-item__meta", [length(a.duration_seconds),
              (a.products || []).slice(0, 3).join(", "),
              a.language && a.language !== "en" ? a.language : null]
              .filter(function (x) { return x && x !== "—"; }).join(" · ")));
            row.appendChild(info);
            var has = draft.items.indexOf(a.id) >= 0;
            var add = button(has ? "Added" : "Add", has ? null : "btn-primary", function () {
              draft.byId[a.id] = a;
              draft.items.push(a.id);
              dirty();
              drawItems(list);
              add.disabled = true;
              add.textContent = "Added";
              add.className = "";
            });
            add.disabled = has;
            row.appendChild(add);
            results.appendChild(row);
          });
        })
        .catch(function (err) { results.textContent = err.message; });
    }, 200);
  });
  return wrap;
}

function bind() {
  if (bound) return;
  bound = true;
  $("avFilter").addEventListener("input", render);
  $("avNewBtn").addEventListener("click", create);
  $("avNewTitle").addEventListener("keydown", function (e) { if (e.key === "Enter") create(); });
  window.addEventListener("beforeunload", function (e) {
    if (draft && draft.dirty) { e.preventDefault(); e.returnValue = ""; }
  });
}

export { loadCollections };
