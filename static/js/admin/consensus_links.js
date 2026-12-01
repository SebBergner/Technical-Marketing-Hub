/* Admin -> Consensus links (Liwei, 2026-11-29; backend/routers/consensus_links.py).
 *
 * Which SharePoint video is which Consensus demo, seen from both sides: every
 * video with its link and the checks on it (a uuid the Hub does not know,
 * titles far apart, one uuid on two videos), and every Consensus demo with
 * the Hub copy standing for it -- how far the move to SharePoint has got.
 * Reading needs View Admin. Link, Change and Unlink use the video's own
 * endpoint (PUT /api/assets/{id}/consensus-link, as on the Hub's Manage
 * tab), which needs Maintain content and writes SharePoint's ConsensusUUID
 * column at once. A suggestion is only shown; a person links it.
 *
 * What the Hub leaves out -- divested products, retired, hidden -- is
 * counted on the tiles and listed on request ("Show left-out", Liwei,
 * 2026-11-30): marked with why, never in the progress, never linked here.
 *
 * Part of the Admin page's script; static/js/admin/main.js loads it. */

import { $, session } from "./util.js";
import { el } from "../shared/dom.js";
import { fetchJSON } from "../shared/http.js";
import { loadChanges } from "./access.js";

var CATEGORY = "Consensus links";
var LIST_LABEL = "Advanced Video Demo";
var data = null;
var view = "videos";
var picking = null;          // the video id whose picker is open
var bound = false;

var STATUSES = {
  videos: [["all", "All videos"], ["linked", "Linked"], ["unlinked", "Not linked"],
           ["suggested", "Not linked, with a suggestion"], ["check", "To check"],
           ["left", "Left out of the Hub"]],
  demos: [["all", "All Consensus demos"], ["linked", "With a Hub copy"],
          ["unlinked", "Without a Hub copy"], ["partly", "Playlists partly on SharePoint"],
          ["check", "Linked twice"],
          ["left", "Left out of the Hub"]]
};

/* Why the Hub does not list it -- the catalogue's own rules. */
var LEFT_OUT = {
  divested: ["Divested product", "A product PTC no longer sells: the Hub lists nothing of it."],
  retired: ["Retired", "Gone from its source; the Hub keeps only its old link."],
  hidden: ["Hidden", "Hidden from the Hub (Content health -> Content access)."]
};

var PROBLEMS = {
  unknown: ["pill--bad", "Not in Consensus as the Hub knows it",
            "No Consensus demo or playlist video the last sync found has this uuid: "
            + "unpublished, private, mistyped, or a playlist video since removed or replaced. "
            + "Nothing is hidden for it."],
  playlist: ["pill--bad", "A whole playlist",
             "This is a Consensus playlist's own uuid, which names none of its videos, so "
             + "nothing is hidden. Link the video to its chapter instead."],
  newer_in_consensus: ["pill--warn", "Newer cut in Consensus?",
                       "A Consensus demo has this video's name but another length, and was "
                       + "made after the SharePoint file: probably an updated version. It stays "
                       + "listed. Replace the SharePoint file; once the lengths match, it "
                       + "leaves the Hub's lists with this video."],
  same_name_differs: ["pill--off", "Same name, another video?",
                      "A Consensus demo made before the SharePoint file has this video's name "
                      + "but another length: probably a different video. Nothing is done."],
  titles_differ: ["pill--warn", "Titles differ",
                  "The two titles are further apart than any the link picker would suggest. "
                  + "Check it is the same recording."],
  shared: ["pill--bad", "Also linked elsewhere",
           "More than one video or list carries this uuid. Only the first hides the "
           + "Consensus demo; unlink the wrong one."]
};

function canLink() {
  return (session.permissions || []).indexOf("maintain_content") >= 0;
}

function button(label, cls, onClick) {
  var b = el("button", cls || null, label);
  b.type = "button";
  if (onClick) b.addEventListener("click", onClick);
  return b;
}

function link(href, text, external) {
  var a = el("a", null, text);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener";
  if (external) a.title = "Opens Consensus";
  return a;
}

function hubLink(id, text) {
  return link((id.indexOf("collection-") === 0 ? "/#/collection/" : "/#/asset/")
              + encodeURIComponent(id), text || id);
}

function pill(cls, text, title) {
  var p = el("span", "pill " + cls, text);
  if (title) p.title = title;
  return p;
}

function length(seconds) {
  if (!seconds) return "—";
  var m = Math.floor(seconds / 60), s = seconds % 60;
  return m + ":" + (s < 10 ? "0" : "") + s;
}

function leftPill(why, what) {
  var def = LEFT_OUT[why] || [why, ""];
  return pill("pill--warn", (what ? what + ": " : "") + def[0], def[1]);
}

/* A left-out item has no Hub page to open: its title, not a link. */
function hubOrPlain(id, text, why) {
  return why ? el("span", null, text || id) : hubLink(id, text);
}

function percent(score) {
  return score === null || score === undefined ? "" : Math.round(score * 100) + "%";
}

/* ── loading ──────────────────────────────────────────────────────────── */
function loadLinks() {
  bind();
  var logs = (session.permissions || []).indexOf("view_admin") >= 0;
  $("clChangesSection").hidden = !logs;
  if (logs) loadChanges("clChanges", CATEGORY);
  return fetchJSON("/api/admin/consensus-links").then(function (d) {
    data = d;
    renderTiles();
    renderControls();
    render();
  }).catch(function (err) { $("clBody").textContent = "Could not load: " + err.message; });
}

function bind() {
  if (bound) return;
  bound = true;
  $("clFilter").addEventListener("input", render);
  $("clStatus").addEventListener("change", render);
  $("clLang").addEventListener("change", render);
  $("clLeftOut").addEventListener("change", render);
}

/* `note` is the figure's detail; `scope` says what is counted, so nobody
 * has to guess (Liwei, 2026-11-30). */
function tile(n, of, label, note, scope) {
  var t = el("div", "tile");
  var big = el("div", "tile__n", String(n));
  if (of !== null) big.appendChild(el("span", "cl-of", " / " + of));
  t.appendChild(big);
  t.appendChild(el("div", "tile__l", label));
  if (note) t.appendChild(el("div", "tile__note", note));
  if (scope) t.appendChild(el("div", "tile__note cl-scope", scope));
  return t;
}

function leftLine(n) {
  var total = (n.divested || 0) + (n.retired || 0) + (n.hidden || 0);
  return "Left out: " + (n.divested || 0) + " divested · " + (n.retired || 0) + " retired · "
    + (n.hidden || 0) + " hidden" + (total ? " (tick Show left-out to list them)." : ".");
}

function renderTiles() {
  var c = data.counts, host = $("clTiles");
  host.innerHTML = "";
  var share = function (n, of) { return of ? Math.round(100 * n / of) + "%" : "0%"; };
  host.appendChild(tile(c.videos_linked, c.videos, "SharePoint videos linked",
    share(c.videos_linked, c.videos) + " · of them GXC: " + c.videos_gxc_linked + " / "
      + c.videos_gxc + " (a GXC link hides nothing)",
    "Demo Video and GXC Video libraries" + (c.videos_archived
      ? ", " + c.videos_archived + " archived included" : ", archived included")
      + ". " + leftLine(c.videos_left_out || {})));
  host.appendChild(tile(c.demos_linked, c.demos, "Consensus demos with a Hub copy",
    share(c.demos_linked, c.demos),
    "Public, published Consensus demos the Hub lists, every language. "
      + leftLine(c.demos_left_out || {})));
  host.appendChild(tile(c.recordings_linked, c.recordings, "Consensus videos on SharePoint",
    share(c.recordings_linked, c.recordings) + " · demos all on SharePoint: " + c.demos_complete,
    "Each video of a playlist counts once. A demo leaves the Hub's lists when all its videos "
      + "are linked (2026-12-01)."));
  host.appendChild(tile(c.lists_linked, c.lists, LIST_LABEL + "s for a playlist", "",
    "Lists whose Consensus playlist is set; the playlist then leaves the Hub's lists."));
  var check = tile(c.problems, null, "Links to check", c.problems ? "Click to list them" : "None",
    "Unknown uuid, a whole playlist, titles far apart, one video on two, or a Consensus "
      + "demo with the same name but another length.");
  if (c.problems) {
    check.classList.add("cl-tile--warn");
    check.style.cursor = "pointer";
    check.addEventListener("click", function () {
      view = "videos";
      renderControls();
      $("clStatus").value = "check";
      render();
    });
  }
  host.appendChild(check);
}

function renderControls() {
  var host = $("clView");
  host.innerHTML = "";
  [["videos", "SharePoint videos"], ["demos", "Consensus demos"]].forEach(function (v) {
    var b = button(v[1], null, function () {
      if (view === v[0]) return;
      view = v[0];
      picking = null;
      renderControls();
      render();
    });
    b.setAttribute("aria-pressed", String(view === v[0]));
    host.appendChild(b);
  });
  var status = $("clStatus"), was = status.value;
  status.innerHTML = "";
  STATUSES[view].forEach(function (s) { status.appendChild(new Option(s[1], s[0])); });
  if (STATUSES[view].some(function (s) { return s[0] === was; })) status.value = was;
  var lang = $("clLang"), langWas = lang.value;
  lang.hidden = view !== "demos";
  lang.innerHTML = "";
  lang.appendChild(new Option("Every language", ""));
  var langs = {};
  data.demos.forEach(function (d) { langs[d.language || "en"] = 1; });
  Object.keys(langs).sort().forEach(function (l) { lang.appendChild(new Option(l, l)); });
  lang.value = langs[langWas] ? langWas : "";
}

/* ── the tables ───────────────────────────────────────────────────────── */
function matches(words, parts) {
  var text = parts.filter(Boolean).join(" ").toLowerCase();
  return words.every(function (w) { return text.indexOf(w) >= 0; });
}

function render() {
  if (!data) return;
  var words = $("clFilter").value.toLowerCase().split(/\s+/).filter(Boolean);
  var status = $("clStatus").value || "all";
  var withLeft = $("clLeftOut").checked || status === "left";
  var all = (view === "videos" ? data.videos : data.demos).filter(function (r) {
    return withLeft || !r.left_out;
  });
  var shown = all.filter(function (r) {
    if (status === "left") return !!r.left_out && matches(words, [r.title, r.id, r.uuid,
      r.consensus_uuid]);
    if (view === "videos") {
      if (status === "linked" && !r.consensus_uuid) return false;
      if (status === "unlinked" && r.consensus_uuid) return false;
      if (status === "suggested" && (r.consensus_uuid || !r.suggestion)) return false;
      if (status === "check" && !r.problems.length) return false;
      return matches(words, [r.title, r.id, r.consensus_uuid, r.demo && r.demo.title]);
    }
    if (status === "linked" && !r.linked_by.length) return false;
    if (status === "unlinked" && r.linked_by.length) return false;
    if (status === "check" && !twice(r)) return false;
    if (status === "partly" && !(r.chapters.length && r.linked_by.length && !r.complete)) {
      return false;
    }
    var lang = $("clLang").value;
    if (lang && (r.language || "en") !== lang) return false;
    return matches(words, [r.title, r.internal_title, r.uuid].concat(
      r.linked_by.map(function (v) { return v.title; })));
  });
  $("clCount").textContent = shown.length === all.length ? all.length + " in all"
    : shown.length + " of " + all.length;
  var host = $("clBody");
  host.innerHTML = "";
  if (!shown.length) {
    host.appendChild(el("div", "faint", all.length ? "None matches." : "None."));
    return;
  }
  var table = el("table", "cl-table");
  var head = el("tr");
  (view === "videos" ? ["Video", "Consensus demo", "Check", ""]
                     : ["Consensus demo", "Language", "Length", "Hub copy"])
    .forEach(function (h) { head.appendChild(el("th", null, h)); });
  var thead = el("thead");
  thead.appendChild(head);
  table.appendChild(thead);
  var body = el("tbody");
  shown.forEach(function (r) {
    if (view === "demos") { body.appendChild(demoRow(r)); return; }
    body.appendChild(videoRow(r));
    if (picking === r.id) body.appendChild(pickerRow(r));
  });
  table.appendChild(body);
  host.appendChild(table);
}

function videoRow(r) {
  var tr = el("tr", r.left_out ? "cl-row--out" : null);
  var who = el("td", "cl-title");
  who.appendChild(hubOrPlain(r.id, r.title, r.left_out));
  var meta = el("div", "cl-meta");
  if (r.left_out) meta.appendChild(leftPill(r.left_out));
  if (r.kind !== "SharePoint video") meta.appendChild(pill("pill--off", r.kind));
  if (r.archived) meta.appendChild(pill("pill--off", "Archived"));
  if (r.duration_seconds) meta.appendChild(el("span", "faint", length(r.duration_seconds)));
  if (meta.childNodes.length) who.appendChild(meta);
  tr.appendChild(who);

  var demo = el("td", "cl-demo");
  if (r.demo) {
    var named = (r.demo.title || r.consensus_uuid) + (r.demo.chapter
      ? " › " + r.demo.chapter.position + " of " + r.demo.chapter.of + ". " + r.demo.chapter.name
      : "");
    demo.appendChild(r.demo.url ? link(r.demo.url, named, true) : el("span", null, named));
    var sub = el("div", "cl-meta faint", r.consensus_uuid);
    if (r.demo.duration_seconds) sub.textContent += " · " + length(r.demo.duration_seconds);
    demo.appendChild(sub);
    if (r.demo.left_out) demo.appendChild(leftPill(r.demo.left_out, "Consensus demo"));
    (r.versions || []).forEach(function (x) {
      var line = el("div", "cl-meta");
      line.appendChild(document.createTextNode("Also stands for "));
      line.appendChild(x.url ? link(x.url, x.title, true) : el("span", null, x.title));
      line.appendChild(el("span", "faint", " (uploaded again, same length)"));
      demo.appendChild(line);
    });
    (r.differs || []).forEach(function (x) {
      var line = el("div", "cl-meta");
      line.appendChild(document.createTextNode("Same name: "));
      line.appendChild(x.url ? link(x.url, x.title, true) : el("span", null, x.title));
      line.appendChild(el("span", "faint", " · " + length(x.duration_seconds)
        + (x.created_at ? " · made " + x.created_at.slice(0, 10) : "")));
      demo.appendChild(line);
    });
  } else if (r.consensus_uuid) {
    demo.appendChild(el("span", "cl-uuid", r.consensus_uuid));
  } else if (r.suggestion) {
    demo.appendChild(el("span", "faint", "Suggested: "));
    var s = r.suggestion;
    demo.appendChild(s.url ? link(s.url, s.title, true) : el("span", null, s.title));
    demo.appendChild(el("div", "cl-meta faint", "Title match " + percent(s.score)
      + (s.duration_seconds ? " · " + length(s.duration_seconds) : "")));
  } else {
    demo.appendChild(el("span", "faint", "Not linked"));
  }
  tr.appendChild(demo);

  var check = el("td", "cl-check");
  r.problems.forEach(function (p) {
    var def = PROBLEMS[p];
    check.appendChild(pill(def[0], def[1] + (p === "titles_differ" ? " " + percent(r.score) : ""),
                           def[2]));
  });
  if (r.shared_with) {
    var also = el("div", "cl-meta");
    also.appendChild(document.createTextNode("Also: "));
    r.shared_with.forEach(function (o, i) {
      if (i) also.appendChild(document.createTextNode(", "));
      also.appendChild(hubOrPlain(o.id, o.title, o.left_out));
      if (o.left_out) also.appendChild(leftPill(o.left_out));
    });
    check.appendChild(also);
  }
  // Green only for a close match (the matcher's STRONG_MATCH, 0.88); a
  // weaker one is a figure to read, not an all-clear.
  if (r.consensus_uuid && !r.problems.length) {
    check.appendChild(pill(r.score >= 0.88 ? "pill--ok" : "pill--off",
                           "Title match " + percent(r.score)));
  }
  if (r.consensus_uuid && r.gxc) {
    check.appendChild(el("div", "cl-meta faint", "GXC video: the Consensus demo stays listed."));
  }
  tr.appendChild(check);

  var acts = el("td", "cl-acts");
  if (r.left_out) {
    acts.appendChild(el("span", "faint cl-meta", "Not in the Hub"));
  } else if (r.kind === LIST_LABEL) {
    var edit = el("a", null, "Set in " + LIST_LABEL + "s");
    edit.href = "#collections";
    acts.appendChild(edit);
  } else if (canLink()) {
    if (!r.consensus_uuid && r.suggestion) {
      acts.appendChild(button("Link suggestion", "btn-primary", function (e) {
        save(r, r.suggestion.uuid, false, e.currentTarget);
      }));
    }
    acts.appendChild(button(r.consensus_uuid ? "Change…" : "Link…", null, function () {
      picking = picking === r.id ? null : r.id;
      render();
    }));
    if (r.consensus_uuid) {
      var un = button("Unlink", "btn-danger");
      un.addEventListener("click", function () {
        if (un.dataset.armed !== "1") {
          un.dataset.armed = "1";
          un.textContent = "Unlink it?";
          un.title = "Empties the folder's ConsensusUUID column in SharePoint.";
          return;
        }
        save(r, "", false, un);
      });
      acts.appendChild(un);
    }
  }
  tr.appendChild(acts);
  return tr;
}

/* Two Hub videos on the same Consensus video: a playlist has one per
 * chapter, so only a chapter -- or a one-video demo -- taken twice counts. */
function twice(d) {
  var seen = {};
  return d.linked_by.some(function (v) {
    var key = v.position || 0;
    if (seen[key]) return true;
    seen[key] = 1;
    return false;
  });
}

function demoRow(d) {
  var tr = el("tr", d.left_out ? "cl-row--out" : null);
  var who = el("td", "cl-title");
  who.appendChild(d.url ? link(d.url, d.title || d.uuid, true) : el("span", null, d.title || d.uuid));
  var sub = el("div", "cl-meta faint", (d.internal_title && d.internal_title !== d.title
    ? d.internal_title + " · " : "") + d.uuid);
  who.appendChild(sub);
  if (d.left_out) {
    var why = el("div", "cl-meta");
    why.appendChild(leftPill(d.left_out));
    who.appendChild(why);
  }
  tr.appendChild(who);
  tr.appendChild(el("td", null, d.language || "en"));
  tr.appendChild(el("td", "num", length(d.duration_seconds)));
  var copy = el("td", "cl-demo");
  var others = d.left_out_links || [];
  if (!d.linked_by.length && !others.length) copy.appendChild(el("span", "faint", "—"));
  if (d.chapters && d.chapters.length) {
    var done = d.chapters.filter(function (c) { return c.linked_by; }).length;
    copy.appendChild(el("div", "cl-meta", done + " of " + d.chapters.length + " videos on SharePoint"
      + (d.complete ? " · not listed on the Hub" : "")));
    var ol = el("ol", "cl-chapters");
    d.chapters.forEach(function (c) {
      var li = el("li");
      li.appendChild(document.createTextNode((c.name || "Untitled") + " "));
      if (c.linked_by) li.appendChild(hubLink(c.linked_by.id, c.linked_by.title));
      else li.appendChild(el("span", "faint", c.has_video ? "not linked" : "no video"));
      ol.appendChild(li);
    });
    copy.appendChild(ol);
  }
  d.linked_by.forEach(function (v) {
    if (d.chapters && d.chapters.length && v.position) return;   // in the list above
    var line = el("div");
    line.appendChild(hubLink(v.id, v.title));
    if (v.how === "version") {
      line.appendChild(el("span", "faint", " (the same video, uploaded again)"));
    }
    if (v.kind !== "SharePoint video") {
      line.appendChild(document.createTextNode(" "));
      line.appendChild(pill("pill--off", v.kind));
    }
    copy.appendChild(line);
  });
  others.forEach(function (v) {
    var line = el("div");
    line.appendChild(el("span", null, v.title || v.id));
    line.appendChild(document.createTextNode(" "));
    line.appendChild(leftPill(v.left_out, "video"));
    copy.appendChild(line);
  });
  if (twice(d)) copy.appendChild(pill("pill--bad", "Linked twice", PROBLEMS.shared[2]));
  tr.appendChild(copy);
  return tr;
}

/* ── linking ──────────────────────────────────────────────────────────── */
function pickerRow(r) {
  var tr = el("tr", "cl-pick");
  var td = el("td");
  td.colSpan = 4;
  var box = el("div", "cl-pickbox");
  var search = el("input");
  search.type = "search";
  search.placeholder = "Search Consensus demos, or paste a demo id or link";
  search.autocomplete = "off";
  var note = el("div", "faint cl-meta");
  var list = el("div", "cl-hits");
  var err = el("div", "st-msg");
  var close = button("Close", null, function () { picking = null; render(); });
  var top = el("div", "cl-pickbar");
  top.appendChild(search);
  top.appendChild(close);
  box.appendChild(top);
  box.appendChild(note);
  box.appendChild(list);
  box.appendChild(err);
  td.appendChild(box);
  tr.appendChild(td);

  var timer = null;
  function find() {
    var q = search.value.trim();
    list.textContent = "Loading…";
    fetchJSON("/api/assets/" + encodeURIComponent(r.id) + "/consensus-link"
              + (q ? "?q=" + encodeURIComponent(q) : "")).then(function (d) {
      list.innerHTML = "";
      note.textContent = d.suggested
        ? (d.demos.length ? "Closest titles in Consensus -- check before linking:"
                          : "No Consensus title is close. Search, or paste the demo's id.")
        : (d.demos.length ? "" : "No Consensus demo matches.");
      d.demos.forEach(function (c) {
        var hit = el("div", "cl-hit");
        var info = el("div", "cl-hit__info");
        info.appendChild(c.url ? link(c.url, c.title || c.uuid, true) : el("span", null, c.title));
        info.appendChild(el("div", "cl-meta faint", [c.uuid, c.language,
          c.duration_seconds ? length(c.duration_seconds) : "",
          c.score !== null && c.score !== undefined ? "match " + percent(c.score) : ""]
          .filter(Boolean).join(" · ")));
        hit.appendChild(info);
        if (c.uuid === r.consensus_uuid) {
          hit.appendChild(pill("pill--ok", "Linked now"));
        } else if (c.linked_to && c.linked_to !== r.id) {
          var taken = el("span", "faint cl-meta", "Linked to ");
          taken.appendChild(hubLink(c.linked_to));
          hit.appendChild(taken);
        } else {
          hit.appendChild(button("Link", "btn-primary", function (e) {
            save(r, c.uuid, false, e.currentTarget, err);
          }));
        }
        list.appendChild(hit);
      });
    }).catch(function (e) { list.textContent = "Could not search: " + e.message; });
  }
  search.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(find, 250);
  });
  search.addEventListener("keydown", function (e) {
    if (e.key !== "Enter") return;
    var pasted = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i.exec(search.value);
    if (pasted) save(r, pasted[0], false, null, err);
  });
  setTimeout(function () { search.focus(); find(); }, 0);
  return tr;
}

/* Writes the column (or empties it with ""), then reloads the tab. A uuid
 * the Hub does not know is refused once, with "Link anyway" beside the
 * message, as on the Hub. */
function save(r, uuid, force, btn, msg) {
  if (btn) btn.disabled = true;
  var out = msg || null;
  return fetchJSON("/api/assets/" + encodeURIComponent(r.id) + "/consensus-link",
                   { method: "PUT", body: { uuid: uuid, force: !!force } })
    .then(function () {
      picking = null;
      return loadLinks();
    })
    .catch(function (e) {
      if (btn) btn.disabled = false;
      var text = e.message;
      if (!out) { window.alert(text); return; }
      out.innerHTML = "";
      out.appendChild(document.createTextNode(text + " "));
      if (e.status === 422 && !force && /link it anyway/i.test(text)) {
        out.appendChild(button("Link anyway", null, function (ev) {
          save(r, uuid, true, ev.currentTarget, out);
        }));
      }
    });
}

export { loadLinks };
