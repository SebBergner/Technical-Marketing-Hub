/* An XDK's presenter view (2026-12-21): #/asset/<kit>/presenter/<script>.
 *
 * The kit's talk track on the left, as the Hub draws it
 * (backend/services/presenter_view.py), and a player on the right. A click
 * on a clip link in the script plays that clip in the player. Liwei's
 * decisions, 2026-12-21:
 *   - XDKs only; opened from the kit's page;
 *   - opening the view counts once (the server counts it); clips do not;
 *   - a clip stops on its last frame: no next clip on its own, no loop.
 *
 * The script's HTML comes from the server: a Word script cleaned to a short
 * list of tags and links, or an interactive script drawn from its data
 * (2026-12-22); this module only adds behaviour to it.
 *
 *   presenterButtons  the kit page's "Presenter view" button(s)
 *   openPresenter / closePresenter   the page itself, for the router
 */
import { el } from "../shared/dom.js";
import { fetchJSON } from "../shared/http.js";
import { closeAdvancedSearch } from "./search.js";
import { clearNavActive } from "./nav.js";

var KIT = "xdk";

/* The kit's interactive script: a zip in its "Interactive script (HTML)"
 * folder (backend/services/presenter_html.py). */
function interactive(f) {
  var top = String(f.subfolder || "").split("/")[0].trim().toLowerCase();
  return String(f.extension || "").toLowerCase() === "zip" && top.indexOf("interactive script") === 0;
}

/* What the presenter view opens: the interactive script when the kit has
 * one, drawn from the data inside it (the server falls back to the Word
 * script when it cannot read it; Liwei and Seb, 2026-12-22); else each
 * Word script. */
function scripts(asset) {
  if (!asset || asset.type !== KIT || asset.files_locked) return [];
  var files = (asset.resources || []).filter(function (f) { return f.item_id; });
  var html = files.find(interactive);
  if (html) return [html];
  return files.filter(function (f) { return String(f.extension || "").toLowerCase() === "docx"; });
}

function presenterHash(assetId, itemId) {
  return "#/asset/" + encodeURIComponent(assetId) + "/presenter/" + encodeURIComponent(itemId);
}

/* One button per Word script in the kit: usually one, then it is just
 * "Presenter view"; with several, each names its file. */
function presenterButtons(asset) {
  var list = scripts(asset);
  return list.map(function (f) {
    // As prominent as Launch beside it (Liwei, 2026-12-21).
    var a = el("a", "btn-primary-sm vp-platform hub-pv__open");
    a.href = presenterHash(asset.id, f.item_id);
    a.title = "The script with its clips playing beside it";
    a.innerHTML = '<svg class="orion-ico orion-ico--sm"><use href="#i-file-text"/></svg> ';
    a.appendChild(document.createTextNode(
      list.length > 1 ? "Presenter view: " + f.name.replace(/\.docx$/i, "") : "Presenter view"));
    return a;
  });
}

/* ── the page ─────────────────────────────────────────────────────────── */

var state = null;     // {assetId, itemId, clips: [item ids in script order], index}

function buildPage() {
  var page = document.getElementById("hubPvPage");
  if (page) return page;
  page = el("div", "video-preview-page hub-pv");
  page.id = "hubPvPage";
  page.innerHTML =
      '<div class="hub-pv__top">'
    +   '<a class="vp-back" id="pvBack"><svg class="orion-ico orion-ico--sm">'
    +     '<use href="#i-chevron-left"/></svg>Back to the kit</a>'
    +   '<div class="hub-pv__head"><div class="hub-pv__kind">Presenter view</div>'
    +     '<div class="vp-title" id="pvTitle"></div>'
    +     '<div class="orion-subtle" id="pvSub"></div></div></div>'
    + '<div class="hub-pv__split">'
    +   '<article class="hub-pv__doc" id="pvDoc"></article>'
    +   '<aside class="hub-pv__player">'
    +     '<div class="hub-pv__screen" id="pvScreen">'
    +       '<div class="hub-pv__empty">Click a clip link in the script to play it here.</div></div>'
    +     '<div class="hub-pv__now" id="pvNow"></div>'
    +     '<div class="hub-pv__bar">'
    +       '<button type="button" class="btn-ghost" id="pvPrev">Previous clip</button>'
    +       '<button type="button" class="btn-ghost" id="pvNext">Next clip</button></div>'
    +   '</aside></div>';
  var anchor = document.getElementById("videoPreviewPage");
  if (anchor) anchor.parentNode.insertBefore(page, anchor);
  else document.body.appendChild(page);
  page.querySelector("#pvDoc").addEventListener("click", onDocClick);
  page.querySelector("#pvDoc").addEventListener("keydown", function (e) {
    if (e.key === "Enter" && e.target.classList.contains("tt-anchor")) onDocClick(e);
  });
  page.querySelector("#pvPrev").addEventListener("click", function () { step(-1); });
  page.querySelector("#pvNext").addEventListener("click", function () { step(1); });
  return page;
}

function clipUrl(itemId) {
  return "/api/assets/" + encodeURIComponent(state.assetId) + "/files/"
       + encodeURIComponent(itemId) + "/clip";
}

function linksOf(itemId) {
  return document.querySelectorAll('#pvDoc a.tt-clip[data-clip="' + CSS.escape(itemId) + '"]');
}

/* Play clip `itemId`, from `from` (the link clicked) or the first link to it. */
function play(itemId, from) {
  if (!state) return;
  state.index = state.clips.indexOf(itemId);
  document.querySelectorAll("#pvDoc a.tt-clip--on").forEach(function (a) {
    a.classList.remove("tt-clip--on");
  });
  var links = linksOf(itemId);
  links.forEach(function (a) { a.classList.add("tt-clip--on"); });
  var screen = document.getElementById("pvScreen");
  var video = screen.querySelector("video");
  if (!video) {
    screen.innerHTML = "";
    video = el("video", "hub-pv__video");
    video.controls = true;
    video.playsInline = true;
    // No loop, no next clip: it stops on its last frame (Liwei, 2026-12-21).
    video.loop = false;
    screen.appendChild(video);
  }
  video.src = clipUrl(itemId);
  var started = video.play();
  if (started && started.catch) started.catch(function () {});
  var link = from || links[0];
  var name = link ? link.getAttribute("data-name") : "";
  document.getElementById("pvNow").textContent = name
    + "  ·  clip " + (state.index + 1) + " of " + state.clips.length;
  bar();
}

function bar() {
  document.getElementById("pvPrev").disabled = !state || state.index <= 0;
  document.getElementById("pvNext").disabled = !state || state.index >= state.clips.length - 1;
}

/* Previous / Next: the clips in the order the script first plays them,
 * the script scrolled to the link. Pressed, not automatic. */
function step(by) {
  if (!state || !state.clips.length) return;
  var i = state.index < 0 ? (by > 0 ? 0 : -1) : state.index + by;
  if (i < 0 || i >= state.clips.length) return;
  var first = linksOf(state.clips[i])[0];
  if (first) first.scrollIntoView({ block: "center", behavior: "smooth" });
  play(state.clips[i], first);
}

function onDocClick(e) {
  var clip = e.target.closest("a.tt-clip");
  if (clip) {
    // A plain click plays here; Ctrl/Cmd or a middle click keeps the link's
    // own meaning (the clip's page in the Hub, in a new tab).
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;
    e.preventDefault();
    play(clip.getAttribute("data-clip"), clip);
    return;
  }
  var anchor = e.target.closest(".tt-anchor");
  if (anchor) {
    e.preventDefault();
    var target = document.getElementById(anchor.getAttribute("data-to"));
    // A jump, not a glide: the table of contents is far from most headings.
    // Below an interactive script's section bar, which stays at the top.
    var doc = document.getElementById("pvDoc");
    var bar = doc.querySelector(".tt-toc");
    if (target) {
      doc.scrollTop += target.getBoundingClientRect().top - doc.getBoundingClientRect().top
                       - (bar ? bar.offsetHeight + 8 : 0);
    }
  }
}

function showError(text) {
  document.getElementById("pvDoc").textContent = text;
}

function load(assetId, itemId) {
  var seq = state = { assetId: assetId, itemId: itemId, clips: [], index: -1 };
  document.getElementById("pvBack").href = "#/asset/" + encodeURIComponent(assetId);
  document.getElementById("pvTitle").textContent = "";
  document.getElementById("pvSub").textContent = "";
  document.getElementById("pvNow").textContent = "";
  document.getElementById("pvDoc").innerHTML = '<div class="orion-subtle">Loading the script…</div>';
  resetPlayer();
  bar();
  fetchJSON("/api/assets/" + encodeURIComponent(assetId) + "/presenter/"
            + encodeURIComponent(itemId)).then(function (d) {
    if (state !== seq) return;
    document.getElementById("pvTitle").textContent = d.title;
    var sub = (d.source === "html" ? "Interactive script" : d.file)
      + " · " + d.clips + (d.clips === 1 ? " clip" : " clips");
    if (d.missing && d.missing.length) {
      sub += " · " + d.missing.length + " linked file"
        + (d.missing.length === 1 ? " is" : "s are") + " not in the kit";
    }
    document.getElementById("pvSub").textContent = sub;
    var doc = document.getElementById("pvDoc");
    doc.innerHTML = d.html;      // cleaned by the server (presenter_view.clean)
    doc.scrollTop = 0;
    doc.querySelectorAll("a.tt-clip").forEach(function (a) {
      var id = a.getAttribute("data-clip");
      if (seq.clips.indexOf(id) < 0) seq.clips.push(id);
    });
    bar();
  }).catch(function (err) {
    if (state !== seq) return;
    showError(err && err.status === 404 ? "This kit or its script is not available."
              : "Could not open the script: " + err.message);
  });
}

function resetPlayer() {
  var screen = document.getElementById("pvScreen");
  if (!screen) return;
  // Removing the element stops it (cards.js stopInlinePlayer says why).
  screen.innerHTML = '<div class="hub-pv__empty">Click a clip link in the script to play it here.</div>';
}

function openPresenter(assetId, itemId) {
  var page = buildPage();
  closeAdvancedSearch();
  var topbar = document.getElementById("mainTopbar");
  var thread = document.getElementById("mainThread");
  if (topbar) topbar.style.display = "none";
  if (thread) thread.style.display = "none";
  clearNavActive();
  page.classList.add("active");
  window.scrollTo(0, 0);
  // Every opening loads (and so counts) once; closing forgets the script.
  load(assetId, itemId);
}

function closePresenter() {
  var page = document.getElementById("hubPvPage");
  if (!page || !page.classList.contains("active")) return;
  resetPlayer();
  state = null;
  page.classList.remove("active");
  var detail = document.getElementById("videoPreviewPage");
  if (detail && detail.classList.contains("active")) return;
  var topbar = document.getElementById("mainTopbar");
  var thread = document.getElementById("mainThread");
  if (topbar) topbar.style.display = "";
  if (thread) thread.style.display = "";
}

export { closePresenter, openPresenter, presenterButtons };
