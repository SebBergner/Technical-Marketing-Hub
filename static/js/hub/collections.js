/* Advanced Video Demos (Liwei / Elio, 2026-11-29; services/collections.py).
 *
 * Consensus has playlist demos: one demo that plays a series of recordings
 * in order. Now that the recordings are uploaded to SharePoint one by one,
 * the Hub has the same: an Advanced Video Demo is a list of SharePoint
 * videos with a page of its own (#/collection/<id>) -- a player, the parts
 * beside it, and the next part starting when one ends.
 *
 * Its videos stay demos of their own, each marked with the Advanced Video
 * Demos it is in (cards.js inCollectionsLine, and "Part of" on its page).
 *
 * Edit metadata makes and changes them: from a video's Manage tab
 * (collectionsRow, "Add to..."), or on the page itself (Edit). The same tab
 * links a video to its Consensus demo (consensusRow).
 *
 * Part of the Hub page's script. */

import { buildCard, cardImage, paintCoverInto } from "./cards.js";
import { closeAdvancedSearch } from "./search.js";
import { clearNavActive } from "./nav.js";
import { durationLabel, report } from "./util.js";
import { el } from "../shared/dom.js";
import { fetchJSON } from "../shared/http.js";

var LABEL = "Advanced Video Demo";

function api(method, url, body) {
  return fetchJSON(url, { method: method, body: body || undefined });
}

function collectionUrl(id) {
  return location.origin + location.pathname + "#/collection/" + encodeURIComponent(id);
}

function button(label, cls, onClick) {
  var b = el("button", cls || "btn-ghost", label);
  b.type = "button";
  if (onClick) b.addEventListener("click", onClick);
  return b;
}

function totalLength(items) {
  var all = items.every(function (a) { return a.duration_seconds; });
  if (!items.length || !all) return null;
  return durationLabel(items.reduce(function (s, a) { return s + a.duration_seconds; }, 0));
}

/* ── the page (#/collection/<id>) ────────────────────────────────────────── */
var state = null;     // {d, index, editing, auto}

function buildPage() {
  var page = document.getElementById("hubColPage");
  if (page) return page;
  page = el("div", "video-preview-page hub-col");
  page.id = "hubColPage";
  page.innerHTML =
      '<button class="vp-back" type="button"><svg class="orion-ico orion-ico--sm">'
    +   '<use href="#i-chevron-left"/></svg>Back</button>'
    + '<div class="vp-head"><div>'
    +   '<div class="hub-col__kind"><svg class="orion-ico orion-ico--sm"><use href="#i-playlist"/></svg>'
    +     LABEL + '</div>'
    +   '<div class="vp-title" id="colTitle"></div>'
    +   '<div class="orion-subtle" id="colSub"></div></div>'
    +   '<div class="vp-actions" id="colActions"></div></div>'
    + '<div class="hub-col__desc" id="colDesc"></div>'
    + '<div id="colEditor"></div>'
    + '<div class="hub-col__body" id="colBody"></div>';
  var anchor = document.getElementById("videoPreviewPage");
  if (anchor) anchor.parentNode.insertBefore(page, anchor);
  else document.body.appendChild(page);
  page.querySelector(".vp-back").addEventListener("click", function () {
    if (window.history.length > 1) window.history.back();
    else location.hash = "";
  });
  return page;
}

function draw() {
  var d = state.d;
  document.getElementById("colTitle").textContent = d.title;
  var n = d.items.length;
  document.getElementById("colSub").textContent = [
    n + (n === 1 ? " video" : " videos"), totalLength(d.items),
    (d.products || []).slice(0, 3).join(", "), d.segment
  ].filter(Boolean).join(" · ");
  document.getElementById("colDesc").textContent = d.description || "";

  var acts = document.getElementById("colActions");
  acts.innerHTML = "";
  var copy = button("Share Internally", "btn-ghost", function () {
    navigator.clipboard.writeText(collectionUrl(d.id));
    copy.textContent = "Copied";
    setTimeout(function () { copy.textContent = "Share Internally"; }, 1500);
  });
  copy.title = "A link to this page on the Hub, for colleagues -- not for customers. "
    + "Each of them sees only the videos they may open.";
  acts.appendChild(copy);
  if (d.consensus_demo && d.consensus_demo.url) {
    var cons = el("a", "btn-ghost", "Open in Consensus");
    cons.href = d.consensus_demo.url;
    cons.target = "_blank";
    cons.rel = "noopener";
    cons.title = "The same playlist demo in Consensus: " + (d.consensus_demo.title || "");
    acts.appendChild(cons);
  }
  if (d.may_edit) {
    acts.appendChild(button(state.editing ? "Done" : "Edit", state.editing
      ? "btn-primary-sm" : "btn-ghost", function () {
        state.editing = !state.editing;
        draw();
      }));
  }

  var editor = document.getElementById("colEditor");
  editor.innerHTML = "";
  if (state.editing) editor.appendChild(editorBox(d));

  var body = document.getElementById("colBody");
  body.innerHTML = "";
  if (d.unavailable) {
    body.appendChild(el("div", "hub-pl__note", d.unavailable + (d.unavailable === 1
      ? " video in this " + LABEL + " is" : " videos in this " + LABEL + " are")
      + " not available to you (archived, hidden or restricted)."));
  }
  if (!n) {
    body.appendChild(el("div", "hub-me__empty", d.may_edit
      ? "No videos yet. Press Edit, then find videos to add."
      : "Nothing here you can open."));
    return;
  }
  if (state.editing) {
    body.appendChild(editList(d));
    return;
  }
  var stage = el("div", "hub-col__stage");
  stage.appendChild(playerBox());
  stage.appendChild(partsList());
  body.appendChild(stage);
  showPart(state.index, false);
}

/* The player: one <video>, its source changed part by part. Each play goes
 * through /files/<id>/play, so it counts as a preview of that video, as
 * on its own page. */
function playerBox() {
  var box = el("div", "hub-col__player");
  box.id = "colPlayer";
  var screen = el("div", "hub-col__screen vp-player");
  screen.id = "colScreen";
  box.appendChild(screen);
  var bar = el("div", "hub-col__bar");
  var now = el("div", "hub-col__now");
  now.id = "colNow";
  bar.appendChild(now);
  var prev = button("Previous", "btn-ghost hub-col__step", function () { step(-1); });
  prev.id = "colPrev";
  var next = button("Next", "btn-ghost hub-col__step", function () { step(1); });
  next.id = "colNext";
  var auto = el("label", "hub-col__auto");
  var tick = el("input");
  tick.type = "checkbox";
  tick.checked = state.auto;
  tick.addEventListener("change", function () { state.auto = tick.checked; });
  auto.appendChild(tick);
  auto.appendChild(document.createTextNode(" Play next automatically"));
  bar.appendChild(prev);
  bar.appendChild(next);
  bar.appendChild(auto);
  box.appendChild(bar);
  return box;
}

function partsList() {
  var list = el("ol", "hub-col__parts");
  list.id = "colParts";
  state.d.items.forEach(function (a, i) {
    var row = el("li", "hub-col__part");
    row.dataset.index = String(i);
    var pic = el("div", "hub-col__pic");
    if (a.thumbnail_url) pic.style.backgroundImage = "url(" + cardImage(a.thumbnail_url) + ")";
    paintCoverInto(pic, a);
    pic.appendChild(el("span", "hub-col__n", String(i + 1)));
    row.appendChild(pic);
    var info = el("div", "hub-col__info");
    info.appendChild(el("div", "hub-col__ptitle", a.title));
    var facts = [durationLabel(a.duration_seconds),
                 a.play_item_id ? null : (a.files_locked ? "Files closed to you" : "No video file")]
      .filter(Boolean).join(" · ");
    info.appendChild(el("div", "hub-col__pfacts", facts));
    var open = el("a", "hub-col__open", "Video page");
    open.href = "#/asset/" + encodeURIComponent(a.id);
    open.title = "This video's own page: its files, details and related demos";
    open.addEventListener("click", function (e) { e.stopPropagation(); });
    info.appendChild(open);
    row.appendChild(info);
    if (!a.play_item_id) row.classList.add("hub-col__part--off");
    row.addEventListener("click", function () { showPart(i, true); });
    list.appendChild(row);
  });
  return list;
}

function playUrl(a) {
  return "/api/assets/" + encodeURIComponent(a.id) + "/files/"
       + encodeURIComponent(a.play_item_id) + "/play";
}

/* Show part `i`: its picture until played, or start it (`play`). */
function showPart(i, play) {
  var items = state.d.items;
  if (i < 0 || i >= items.length) return;
  state.index = i;
  var a = items[i];
  var screen = document.getElementById("colScreen");
  if (!screen) return;
  screen.innerHTML = "";
  screen.style.background = a.thumbnail_url
    ? "#000 url(" + JSON.stringify(cardImage(a.thumbnail_url)) + ") center/contain no-repeat" : "";
  if (!a.thumbnail_url) paintCoverInto(screen, a);
  if (a.play_item_id && play) {
    var video = el("video", "hub-col__video");
    video.controls = true;
    video.autoplay = true;
    video.playsInline = true;
    video.src = playUrl(a);
    video.addEventListener("ended", function () {
      if (state.auto) nextPlayable(i + 1, true);
    });
    screen.appendChild(video);
  } else if (a.play_item_id) {
    var go = el("button", "vp-player__play hub-col__go");
    go.type = "button";
    go.title = "Play part " + (i + 1);
    go.innerHTML = '<svg><use href="#i-play"/></svg>';
    go.addEventListener("click", function () { showPart(i, true); });
    screen.appendChild(go);
  } else {
    screen.appendChild(el("div", "hub-col__closed", a.files_locked
      ? "This video's files are closed to you." : "This demo has no video file to play."));
  }
  document.getElementById("colNow").textContent = "Part " + (i + 1) + " of "
    + items.length + " · " + a.title;
  document.getElementById("colPrev").disabled = i === 0;
  document.getElementById("colNext").disabled = i === items.length - 1;
  document.querySelectorAll("#colParts .hub-col__part").forEach(function (row) {
    row.classList.toggle("hub-col__part--on", row.dataset.index === String(i));
  });
}

/* The next part that can play, skipping any closed to this person. */
function nextPlayable(from, play) {
  var items = state.d.items;
  for (var j = from; j < items.length; j++) {
    if (items[j].play_item_id) { showPart(j, play); return; }
  }
}

function step(by) {
  showPart(state.index + by, true);
}

/* ── editing (Edit metadata) ──────────────────────────────────────────── */
function field(label, input) {
  var row = el("label", "hub-col__field");
  row.appendChild(el("span", "hub-col__flabel", label));
  row.appendChild(input);
  return row;
}

function editorBox(d) {
  var box = el("div", "hub-col__editor");
  var title = el("input");
  title.type = "text";
  title.maxLength = 120;
  title.value = d.title;
  var desc = el("textarea");
  desc.rows = 3;
  desc.maxLength = 2000;
  desc.value = d.description || "";
  var uuid = el("input");
  uuid.type = "text";
  uuid.placeholder = "Optional: the Consensus playlist demo's id, or its link";
  uuid.value = d.consensus_uuid || "";
  box.appendChild(field("Title", title));
  box.appendChild(field("Description", desc));
  var c = field("Consensus demo", uuid);
  c.appendChild(el("span", "hub-col__hint", "The playlist demo in Consensus this stands for. "
    + "That demo then leaves the Hub's lists, and this page links to it."));
  box.appendChild(c);
  var bar = el("div", "hub-col__ebar");
  var save = button("Save", "btn-primary-sm", function () {
    save.disabled = true;
    api("PATCH", "/api/collections/" + encodeURIComponent(d.id),
        { title: title.value, description: desc.value, consensus_uuid: uuid.value })
      .then(function () { report("Saved."); return load(d.id, true); })
      .catch(function (err) { save.disabled = false; report(err.message, true); });
  });
  var del = button("Delete", "btn-ghost hub-pl__danger", function () {
    if (del.dataset.armed !== "1") {
      del.dataset.armed = "1";
      del.textContent = "Delete it? Its videos stay.";
      return;
    }
    api("DELETE", "/api/collections/" + encodeURIComponent(d.id))
      .then(function () { report("Deleted."); location.hash = ""; })
      .catch(function (err) { report(err.message, true); });
  });
  bar.appendChild(save);
  bar.appendChild(del);
  box.appendChild(bar);
  box.appendChild(addBox(d));
  return box;
}

function saveItems(d, ids) {
  return api("PATCH", "/api/collections/" + encodeURIComponent(d.id), { items: ids })
    .then(function () { return load(d.id, true); })
    .catch(function (err) { report(err.message, true); });
}

/* The parts as cards, with Up / Down / Remove. The order sent is the whole
 * list, videos this person cannot see included, in their places. */
function editList(d) {
  var all = (d.item_ids || d.items.map(function (a) { return a.id; })).slice();
  var list = el("div", "hub-pl__list");
  d.items.forEach(function (a, i) {
    var row = el("div", "hub-pl__row");
    row.appendChild(el("span", "hub-pl__n", String(i + 1)));
    row.appendChild(buildCard(a));
    var tools = el("div", "hub-pl__tools");
    var move = function (by) {
      var visible = d.items.map(function (x) { return x.id; });
      var other = visible[i + by];
      var next = all.slice();
      var p = next.indexOf(a.id), q = next.indexOf(other);
      next[p] = other;
      next[q] = a.id;
      saveItems(d, next);
    };
    var up = button("↑", "btn-ghost hub-pl__move", function () { move(-1); });
    up.title = "Move up";
    up.disabled = i === 0;
    var down = button("↓", "btn-ghost hub-pl__move", function () { move(1); });
    down.title = "Move down";
    down.disabled = i === d.items.length - 1;
    var out = button("Remove", "btn-ghost hub-pl__remove", function () {
      saveItems(d, all.filter(function (x) { return x !== a.id; }));
    });
    tools.appendChild(up);
    tools.appendChild(down);
    tools.appendChild(out);
    row.appendChild(tools);
    list.appendChild(row);
  });
  return list;
}

/* Find SharePoint videos and add them at the end, as on a playlist page. */
function addBox(d) {
  var box = el("div", "hub-pl__add");
  var input = el("input");
  input.type = "search";
  input.placeholder = "Find videos to add…";
  input.autocomplete = "off";
  input.setAttribute("aria-label", "Find videos to add to this " + LABEL);
  box.appendChild(input);
  var results = el("div", "hub-pl__results");
  box.appendChild(results);
  var all = d.item_ids || d.items.map(function (a) { return a.id; });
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
            results.appendChild(el("div", "hub-me__empty", "No SharePoint video matches."));
            return;
          }
          hits.forEach(function (a) {
            var row = el("div", "hub-pl__hit");
            var pic = el("div", "hub-pl__hitpic");
            if (a.thumbnail_url) pic.style.backgroundImage = "url(" + cardImage(a.thumbnail_url) + ")";
            paintCoverInto(pic, a);
            row.appendChild(pic);
            var info = el("div", "hub-pl__hitinfo");
            info.appendChild(el("div", "hub-pl__hittitle", a.title));
            info.appendChild(el("div", "hub-pl__count", [durationLabel(a.duration_seconds),
              (a.product_families || []).join(", "), a.language !== "en" ? a.language : null]
              .filter(Boolean).join(" · ")));
            row.appendChild(info);
            var has = all.indexOf(a.id) >= 0;
            var add = button(has ? "Added" : "Add", "btn-ghost hub-pl__addbtn", function () {
              add.disabled = true;
              saveItems(d, all.concat([a.id])).then(function () {
                var again = document.querySelector("#colEditor .hub-pl__add input");
                if (again) { again.value = q; again.dispatchEvent(new Event("input")); again.focus(); }
              });
            });
            add.disabled = has;
            row.appendChild(add);
            results.appendChild(row);
          });
        }).catch(function (err) { results.textContent = "Search failed: " + err.message; });
    }, 250);
  });
  return box;
}

/* `keep`: stay in the editor, at the same part. */
function load(id, keep) {
  return api("GET", "/api/collections/" + encodeURIComponent(id)).then(function (d) {
    var was = state && state.d && state.d.id === id ? state : null;
    state = { d: d, index: keep && was ? Math.min(was.index, Math.max(d.items.length - 1, 0)) : 0,
              editing: keep && was ? was.editing : !!(window.hubCollectionEdit === id),
              auto: was ? was.auto : true };
    window.hubCollectionEdit = null;
    draw();
  }).catch(function (err) {
    document.getElementById("colTitle").textContent = LABEL;
    document.getElementById("colSub").textContent = "";
    document.getElementById("colActions").innerHTML = "";
    document.getElementById("colDesc").textContent = "";
    document.getElementById("colEditor").innerHTML = "";
    document.getElementById("colBody").textContent = err && err.status === 404
      ? "This " + LABEL + " does not exist any more." : "Could not open it: " + err.message;
  });
}

function openCollection(id) {
  var page = buildPage();
  closeAdvancedSearch();
  var topbar = document.getElementById("mainTopbar");
  var thread = document.getElementById("mainThread");
  if (topbar) topbar.style.display = "none";
  if (thread) thread.style.display = "none";
  clearNavActive();
  page.classList.add("active");
  window.scrollTo(0, 0);
  load(id);
}

function closeCollection() {
  var page = document.getElementById("hubColPage");
  if (!page || !page.classList.contains("active")) return;
  // Removing the player stops it (cards.js stopInlinePlayer says why).
  var screen = document.getElementById("colScreen");
  if (screen) screen.innerHTML = "";
  page.classList.remove("active");
  var detail = document.getElementById("videoPreviewPage");
  if (detail && detail.classList.contains("active")) return;
  var topbar = document.getElementById("mainTopbar");
  var thread = document.getElementById("mainThread");
  if (topbar) topbar.style.display = "";
  if (thread) thread.style.display = "";
}

/* ── on a video's page ────────────────────────────────────────────────── */

/* "Part of" under the description, for everyone: the first two, the rest
 * behind "+N more" (Liwei, 2026-11-29: a video may be in several). */
function renderPartOf(host, asset) {
  host.innerHTML = "";
  var list = (asset && asset.in_collections) || [];
  var inConsensus = consensusParts(asset);
  host.style.display = list.length || inConsensus ? "" : "none";
  if (inConsensus) host.appendChild(inConsensus);
  if (!list.length) return;
  host.appendChild(el("span", "hub-col__partof-label", "Part of"));
  var SHOWN = 2;
  list.forEach(function (c, i) {
    var a = el("a", "hub-col__chip", c.title);
    a.href = "#/collection/" + encodeURIComponent(c.id);
    a.title = "Open the " + LABEL + " " + c.title;
    if (i >= SHOWN) a.classList.add("hub-col__chip--more");
    host.appendChild(a);
  });
  if (list.length > SHOWN) {
    host.classList.add("hub-col__partof--folded");
    var more = button("+" + (list.length - SHOWN) + " more", "hub-col__morebtn", function () {
      host.classList.remove("hub-col__partof--folded");
      more.remove();
    });
    host.appendChild(more);
  }
}

/* Consensus playlists and SharePoint (2026-12-01,
 * docs/consensus-playlist-links-plan-2026-12-01.md). On a SharePoint video
 * linked to a playlist's chapter: "Video 2 of 5 in <playlist>", to the
 * playlist's Hub page while it is listed, else to Consensus. A playlist's
 * own progress is not here: see sharepointPane. */
function consensusParts(asset) {
  if (!asset) return null;
  var box = el("div", "hub-col__consensus");
  var chapters = (asset.consensus_demos || []).filter(function (d) { return d.position; });
  chapters.forEach(function (d) {
    var label = "Video " + d.position + " of " + d.of + " in " + d.title;
    var a = el("a", "hub-col__chip", label);
    if (!d.hidden) {
      a.href = "#/asset/" + encodeURIComponent(d.id);
      a.title = "Open the playlist on the Hub";
    } else if (d.url) {
      a.href = d.url; a.target = "_blank"; a.rel = "noopener";
      a.title = "Every video of this Consensus playlist is on SharePoint; it opens in Consensus";
    }
    box.appendChild(a);
  });
  return box.childNodes.length ? box : null;
}

/* The SharePoint tab beside Details and Manage, for whoever may maintain
 * content (Liwei, 2026-12-01: on the page itself, above the description,
 * it confused everyone else; the cards no longer show it either). A
 * Consensus playlist partly on SharePoint: "3 of 5 videos on SharePoint"
 * and each chapter, opening its SharePoint video or saying it is not there
 * yet. Null when the demo is not such a playlist. */
function sharepointPane(asset) {
  var shown = asset && asset.sharepoint_progress;
  if (!shown) return null;
  var box = el("div", "hub-col__sharepoint");
  box.appendChild(el("div", "hub-col__partof-label",
    shown.linked + " of " + shown.total + " videos on SharePoint"));
  box.appendChild(el("p", "faint",
    "This Consensus playlist leaves the Hub's lists once every video is on SharePoint; "
    + "its link then opens the first video's SharePoint copy."));
  var ol = el("ol", "hub-col__chapters");
  shown.chapters.forEach(function (c) {
    var li = el("li");
    li.appendChild(document.createTextNode((c.name || "Untitled") + " "));
    if (c.asset_id) {
      var a = el("a", null, "on SharePoint");
      a.href = "#/asset/" + encodeURIComponent(c.asset_id);
      a.title = c.asset_title || "";
      li.appendChild(a);
    } else {
      li.appendChild(el("span", "faint", "not on SharePoint yet"));
    }
    ol.appendChild(li);
  });
  box.appendChild(ol);
  return box;
}

/* Manage tab: which Advanced Video Demos this video is in, and Add to... */
function collectionsRow(asset, r, setState, manageButton) {
  var list = asset.in_collections || [];
  setState(r.state, list.length ? "In " + list.length : "In none", list.length
    ? list.map(function (c) { return c.title; }).join(", ")
    : "Add it to an " + LABEL + ": a list of videos that play in order.");
  var b = manageButton("Add to…");
  b.addEventListener("click", function () {
    var open = r.row.querySelector(".hub-col__menu");
    if (open) { open.remove(); return; }
    var menu = el("div", "hub-manage__form hub-col__menu");
    menu.textContent = "Loading…";
    r.row.appendChild(menu);
    api("GET", "/api/collections").then(function (d) {
      menu.innerHTML = "";
      d.items.forEach(function (c) {
        var line = el("label", "hub-col__menuline");
        var box = el("input");
        box.type = "checkbox";
        box.checked = c.items.indexOf(asset.id) >= 0;
        box.addEventListener("change", function () {
          var items = box.checked ? c.items.concat([asset.id])
                                  : c.items.filter(function (x) { return x !== asset.id; });
          box.disabled = true;
          api("PATCH", "/api/collections/" + encodeURIComponent(c.id), { items: items })
            .then(function () {
              c.items = items;
              box.disabled = false;
              report((box.checked ? "Added to " : "Taken out of ") + c.title + ".");
            })
            .catch(function (err) { box.checked = !box.checked; box.disabled = false;
                                    report(err.message, true); });
        });
        line.appendChild(box);
        line.appendChild(document.createTextNode(" " + c.title + " (" + c.count + ")"));
        menu.appendChild(line);
      });
      var add = el("form", "hub-col__new");
      var name = el("input");
      name.type = "text";
      name.maxLength = 120;
      name.placeholder = "New " + LABEL + " title";
      var go = button("Create", "hub-manage__btn hub-manage__btn--primary");
      go.type = "submit";
      add.appendChild(name);
      add.appendChild(go);
      add.addEventListener("submit", function (e) {
        e.preventDefault();
        if (!name.value.trim()) { name.focus(); return; }
        go.disabled = true;
        api("POST", "/api/collections", { title: name.value, items: [asset.id] })
          .then(function (c) {
            window.hubCollectionEdit = c.id;      // opens in the editor
            location.hash = "#/collection/" + encodeURIComponent(c.id);
          })
          .catch(function (err) { go.disabled = false; report(err.message, true); });
      });
      menu.appendChild(add);
      name.focus();
    }).catch(function (err) { menu.textContent = "Could not load them: " + err.message; });
  });
  r.actions.appendChild(b);
  return r.row;
}

/* Manage tab: the Consensus demo this video is, written to its folder's
 * ConsensusUUID column. A person chooses; the closest titles are only
 * suggestions (services/consensus_link.py says why). */
function consensusRow(asset, r, setState, manageButton, refresh) {
  var url = "/api/assets/" + encodeURIComponent(asset.id) + "/consensus-link";
  var demo = asset.consensus_demo;
  setState(r.state, asset.consensus_uuid ? "Linked" : "Not linked", asset.consensus_uuid
    ? (demo ? demo.title : asset.consensus_uuid) + (demo ? "" : " (not a Consensus demo the Hub lists)")
    : "Say which Consensus demo this video is -- for a playlist, which of its videos. "
      + "A demo leaves the Hub's lists once all its videos are linked; this page links to it.");
  var save = function (uuid, force) {
    return api("PUT", url, { uuid: uuid, force: !!force }).then(function (d) {
      report(uuid ? "Linked. SharePoint has it now; the Hub's lists follow within a minute."
                  : "Unlinked.");
      refresh(d.asset);
    });
  };
  var pick = manageButton(asset.consensus_uuid ? "Change…" : "Link…");
  pick.addEventListener("click", function () {
    var open = r.row.querySelector(".hub-col__picker");
    if (open) { open.remove(); return; }
    r.row.appendChild(picker(asset, url, save));
  });
  r.actions.appendChild(pick);
  if (asset.consensus_uuid) {
    var un = manageButton("Unlink");
    un.addEventListener("click", function () {
      un.disabled = true;
      save(null).catch(function (err) { un.disabled = false; report(err.message, true); });
    });
    r.actions.appendChild(un);
  }
  return r.row;
}

function picker(asset, url, save) {
  var box = el("div", "hub-manage__form hub-col__picker");
  var search = el("input");
  search.type = "search";
  search.placeholder = "Search Consensus demos and playlist videos, or paste an id or link";
  box.appendChild(search);
  var note = el("p", "hub-manage__lead");
  box.appendChild(note);
  var list = el("div", "hub-col__found");
  box.appendChild(list);
  var err = el("p", "hub-manage__err");
  box.appendChild(err);

  var choose = function (uuid, b) {
    b.disabled = true;
    err.textContent = "";
    save(uuid).catch(function (e) {
      b.disabled = false;
      if (e.status === 422 && /link it anyway/.test(e.message)) {
        err.textContent = e.message + " ";
        var anyway = button("Link anyway", "hub-manage__btn");
        anyway.addEventListener("click", function () {
          anyway.disabled = true;
          save(uuid, true).catch(function (e2) { anyway.disabled = false; err.textContent = e2.message; });
        });
        err.appendChild(anyway);
      } else {
        err.textContent = e.message;
      }
    });
  };
  var show = function (q) {
    list.textContent = "Loading…";
    api("GET", url + (q ? "?q=" + encodeURIComponent(q) : "")).then(function (d) {
      list.innerHTML = "";
      note.textContent = d.suggested
        ? (d.demos.length ? "Closest titles in Consensus -- check before linking:"
                          : "No Consensus title is close. Search, or paste the demo's id.")
        : (d.demos.length ? "" : "No Consensus demo matches.");
      d.demos.forEach(function (c) {
        var row = el("div", "hub-col__demo");
        var info = el("div", "hub-col__dinfo");
        var t = el("a", "hub-col__dtitle", c.title || c.uuid);
        if (c.url) { t.href = c.url; t.target = "_blank"; t.rel = "noopener"; }
        t.title = "Open it in Consensus to check";
        info.appendChild(t);
        var sameLength = c.duration_seconds != null && asset.duration_seconds != null
          && Math.abs(c.duration_seconds - asset.duration_seconds) <= 1;
        info.appendChild(el("div", "hub-col__dfacts", [c.internal_title,
          durationLabel(c.duration_seconds) + (sameLength ? " (same length)" : ""),
          c.language !== "en" ? c.language : null,
          c.linked_to ? (c.linked_to === asset.id ? "linked to this video"
                                                  : "already linked to " + c.linked_to) : null]
          .filter(Boolean).join(" · ")));
        row.appendChild(info);
        var b = button(c.linked_to === asset.id ? "Linked" : "Link", "hub-manage__btn");
        b.disabled = !!c.linked_to;
        b.addEventListener("click", function () { choose(c.uuid, b); });
        row.appendChild(b);
        list.appendChild(row);
      });
      // A pasted id the Hub does not list: link it as typed, after a check.
      if (!d.suggested && !d.demos.length && /[0-9a-f]{8}-[0-9a-f]{4}-/i.test(q || "")) {
        var b = button("Link this id", "hub-manage__btn");
        b.addEventListener("click", function () { choose(q, b); });
        list.appendChild(b);
      }
    }).catch(function (e) { list.textContent = "Could not search: " + e.message; });
  };
  var timer = null;
  search.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () { show(search.value.trim()); }, 250);
  });
  show("");
  setTimeout(function () { search.focus(); }, 0);
  return box;
}

export {
  closeCollection, collectionsRow, consensusRow, openCollection, renderPartOf, sharepointPane
};
