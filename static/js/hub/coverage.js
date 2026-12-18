/* The Dashboard's Coverage tab (Elio, 2026-12-11; built 2026-12-14).
 *
 * What the Hub holds for a product -- Creo first -- per capability area
 * and per release: how many videos, Live Demo Kits and Video Demo Kits,
 * how fresh, and where the gaps are. Read from the month's snapshot
 * (/api/coverage), counted by backend/services/coverage.py; nothing here
 * decides what a demo is credited with, it only counts the rows.
 *
 * People who may tag (Tag capability areas and releases) also get Review:
 * the same demos as they stand now (/api/coverage/review), each with what
 * it is credited with and why, and an editor that keeps their choice on the
 * Hub. "Count now" takes a new snapshot so the Dashboard shows the result.
 *
 * Colour: the three types use blue, deep violet and light cyan (--type-video,
 * --type-ldk, --type-vdk in hub.css, shared with the Library tab), hues that carry no good/bad meaning, so
 * they never read as the Fresh/Aging/Stale status colours (Liwei,
 * 2026-12-14). Freshness is always written out, never colour alone; every
 * chart has its numbers beside the marks. */

import { el } from "../shared/dom.js";
import { TYPE_CLASS, TYPE_LABELS, TYPE_WORD } from "../shared/types.js";
import { report } from "./util.js";

var TYPES = ["video", "ldk", "vdk"];
var TYPE_NAME = { video: "Videos", ldk: "Live Demo Kits", vdk: "Video Demo Kits" };
//: Coverage counts customer-facing demos, so only these three; their short
//: names and colours are the shared ones.
var TYPE_SHORT = TYPE_LABELS;
var TYPE_ONE = TYPE_WORD;
var FRESHNESS = ["Fresh", "Aging", "Stale", "Not rated"];
var NOT_TAGGED = "Not tagged";
var NA = "n/a";
var PAGE = 60;

var AREA_BASIS = { hub: "Set on the Hub", products: "From its products",
                   ai: "AI suggestion", title: "From its title", none: "Not tagged" };
var RELEASE_BASIS = { hub: "Set on the Hub", own_versions: "Own releases",
                      product_version: "Product Version", title: "Title", date: "Publish date",
                      none: "No date" };

var cov = {
  product: "Creo", data: null, review: null, mode: "view", day: null,
  filters: { area: "", type: "", release: "", fresh: "", q: "", todo: false },
  shown: PAGE, open: null, busy: false, tlAll: false
};

/* ------------------------------------------------------------ fetching */

function getJson(url, opts) {
  return fetch(url, opts).then(function (r) {
    if (r.status === 401 || r.status === 403) return { forbidden: true };
    if (!r.ok) {
      return r.json().catch(function () { return {}; }).then(function (b) {
        throw new Error(b.detail || ("HTTP " + r.status));
      });
    }
    return r.json();
  });
}

function loadCoverage(pane, force) {
  if (cov.data && !force) { draw(pane); return; }
  pane.innerHTML = "";
  pane.appendChild(el("div", "hub-act__card hub-act__empty", "Loading coverage…"));
  var url = "/api/coverage?product=" + encodeURIComponent(cov.product)
    + (cov.day ? "&day=" + encodeURIComponent(cov.day) : "");
  getJson(url).then(function (d) {
    cov.data = d;
    if (cov.mode === "review" && d.can_tag) return loadReview(pane);
    cov.mode = "view";
    draw(pane);
  }).catch(function (err) {
    pane.innerHTML = "";
    pane.appendChild(el("div", "hub-act__card hub-act__empty",
      "Could not load coverage: " + err.message));
  });
}

function loadReview(pane) {
  return getJson("/api/coverage/review?product=" + encodeURIComponent(cov.product))
    .then(function (d) {
      if (d.forbidden) { cov.mode = "view"; draw(pane); return; }
      cov.review = d;
      cov.mode = "review";
      draw(pane);
    })
    .catch(function (err) { report("Could not load the review list: " + err.message, true); });
}

function countNow(pane, button) {
  if (cov.busy) return;
  cov.busy = true;
  button.disabled = true;
  button.textContent = "Counting…";
  getJson("/api/coverage/refresh?product=" + encodeURIComponent(cov.product), { method: "POST" })
    .then(function (d) {
      cov.busy = false;
      if (d.forbidden) { report("Counting needs Tag capability areas and releases.", true); return; }
      report("Counted " + d.demos + " demos as of " + d.as_of + ".");
      cov.day = null;
      loadCoverage(pane, true);
    })
    .catch(function (err) {
      cov.busy = false;
      button.disabled = false;
      button.textContent = "Count now";
      report("Could not count: " + err.message, true);
    });
}

/* ------------------------------------------------------------ counting */

function source() {
  if (cov.mode === "review" && cov.review) {
    return { rows: cov.review.rows, settings: cov.review.settings, live: true };
  }
  var s = cov.data && cov.data.snapshot;
  return s ? { rows: s.rows, settings: s.settings, live: false, snap: s } : null;
}

function areaNames(settings) {
  return settings.areas.map(function (a) { return a.name; }).concat([NOT_TAGGED]);
}

function releaseNames(settings) {
  return [settings.earlier].concat(settings.releases.map(function (r) { return r.name; }))
    .concat([NA]);
}

function areasOf(r) { return r.areas && r.areas.length ? r.areas : [NOT_TAGGED]; }

function releaseOf(r) { return r.release || "Unknown"; }

function matches(r, f, skip) {
  if (f.area && skip !== "area" && areasOf(r).indexOf(f.area) < 0) return false;
  if (f.type && skip !== "type" && r.type !== f.type) return false;
  if (f.release && skip !== "release" && releaseOf(r) !== f.release) return false;
  if (f.fresh && skip !== "fresh" && r.freshness !== f.fresh) return false;
  if (f.todo && r.reviewed) return false;
  if (f.q) {
    var hay = (r.title + " " + (r.products || []).join(" ") + " " + r.id).toLowerCase();
    var words = f.q.toLowerCase().split(/\s+/).filter(Boolean);
    for (var i = 0; i < words.length; i++) if (hay.indexOf(words[i]) < 0) return false;
  }
  return true;
}

function bestStatus(list) {
  for (var i = 0; i < FRESHNESS.length; i++) if (list.indexOf(FRESHNESS[i]) >= 0) return FRESHNESS[i];
  return "Not rated";
}

function byArea(rows, settings) {
  var order = releaseNames(settings);
  var out = {};
  areaNames(settings).forEach(function (a) {
    out[a] = { area: a, total: 0, video: 0, ldk: 0, vdk: 0, newest: null, latest: -1,
               fresh: { Fresh: 0, Aging: 0, Stale: 0, "Not rated": 0 }, statuses: [] };
  });
  rows.forEach(function (r) {
    areasOf(r).forEach(function (a) {
      var o = out[a];
      if (!o) return;
      o.total += 1;
      o[r.type] = (o[r.type] || 0) + 1;
      o.fresh[r.freshness] = (o.fresh[r.freshness] || 0) + 1;
      o.statuses.push(r.freshness);
      if (r.published && (!o.newest || r.published > o.newest)) o.newest = r.published;
      var i = order.indexOf(r.release);
      if (r.release !== NA && i > o.latest) o.latest = i;
    });
  });
  return Object.keys(out).map(function (k) {
    var o = out[k];
    o.status = o.total ? bestStatus(o.statuses) : null;
    o.latestName = o.latest >= 0 ? order[o.latest] : null;
    return o;
  });
}

/* ------------------------------------------------------------- drawing */

function draw(pane) {
  pane.innerHTML = "";
  var d = cov.data;
  if (!d) return;
  if (d.forbidden) {
    pane.appendChild(el("div", "hub-act__card hub-act__empty",
      "Your account is not in a group that may view the Dashboard."));
    return;
  }
  pane.appendChild(header(pane));
  var src = source();
  if (!src) {
    var empty = el("div", "hub-act__card hub-act__empty",
      "Coverage has not been counted yet. It is counted on the first of each month"
      + (d.can_tag ? "; Count now does it at once." : "."));
    pane.appendChild(empty);
    return;
  }
  var rows = src.rows, settings = src.settings;
  pane.appendChild(tiles(rows));
  pane.appendChild(areaCard(rows, settings, pane));
  // Demos by release gets a row of its own: it is the chart Elio's manager
  // reads first (Liwei, 2026-12-14).
  pane.appendChild(releaseCard(rows, settings, pane));
  pane.appendChild(timelineCard(rows, settings, pane));
  pane.appendChild(matrixCard(rows, settings, pane));
  pane.appendChild(libraryCard(rows, settings, pane, src.live));
  pane.appendChild(aboutCard(settings, src));
}

function header(pane) {
  var d = cov.data;
  var bar = el("div", "hub-cov__bar");
  var left = el("div", "hub-cov__bar-left");
  left.appendChild(el("span", "hub-cov__product", d.product));
  var snap = d.snapshot;
  if (cov.mode === "review") {
    left.appendChild(el("span", "hub-act__sub hub-cov__asof",
      "Review: every " + d.product + " demo as it stands now, with your changes"));
  } else if (snap) {
    left.appendChild(el("span", "hub-act__sub hub-cov__asof",
      "Counted " + longDate(snap.as_of) + " · next count " + longDate(d.next_due)));
    if ((d.history || []).length > 1) {
      var pick = el("select", "hub-cov__select");
      pick.setAttribute("aria-label", "Show the count taken on");
      d.history.forEach(function (day, i) {
        var o = el("option", null, longDate(day) + (i === 0 ? " (latest)" : ""));
        o.value = day;
        if (day === snap.as_of) o.selected = true;
        pick.appendChild(o);
      });
      pick.addEventListener("change", function () {
        cov.day = pick.value === d.history[0] ? null : pick.value;
        loadCoverage(pane, true);
      });
      left.appendChild(pick);
    }
  }
  bar.appendChild(left);
  var right = el("div", "hub-cov__bar-right");
  if (d.can_tag) {
    var modes = el("div", "hub-cov__modes");
    modes.setAttribute("role", "group");
    [["view", "Dashboard"], ["review", "Review tags"]].forEach(function (m) {
      var b = el("button", "hub-cov__mode", m[1]);
      b.type = "button";
      b.setAttribute("aria-pressed", String(cov.mode === m[0]));
      b.addEventListener("click", function () {
        if (cov.mode === m[0]) return;
        cov.shown = PAGE;
        cov.open = null;
        if (m[0] === "review") { cov.filters.todo = true; loadReview(pane); }
        else { cov.mode = "view"; cov.filters.todo = false; draw(pane); }
      });
      modes.appendChild(b);
    });
    right.appendChild(modes);
    var now = el("button", "hub-dash__csv", "Count now");
    now.type = "button";
    now.title = "Take a new count with everything tagged so far";
    now.addEventListener("click", function () { countNow(pane, now); });
    right.appendChild(now);
  }
  bar.appendChild(right);
  return bar;
}

function tile(label, value, sub, cls) {
  var c = el("div", "hub-act__card hub-cov__tile" + (cls ? " " + cls : ""));
  c.appendChild(el("div", "hub-act__label", label));
  c.appendChild(el("div", "hub-act__n", value));
  if (sub) c.appendChild(el("div", "hub-act__sub hub-cov__tile-sub", sub));
  return c;
}

function pct(n, of) { return of ? Math.round(n * 100 / of) + "%" : "–"; }

function tiles(rows) {
  var wrap = el("div", "hub-cov__tiles");
  var n = rows.length;
  wrap.appendChild(tile(cov.data.product + " demos", n.toLocaleString(),
    TYPES.map(function (t) {
      return rows.filter(function (r) { return r.type === t; }).length + " " + TYPE_SHORT[t];
    }).join(" · "), "hub-act__hero"));
  var fresh = rows.filter(function (r) { return r.freshness === "Fresh"; }).length;
  var stale = rows.filter(function (r) { return r.freshness === "Stale"; }).length;
  wrap.appendChild(tile("Fresh", fresh.toLocaleString(), pct(fresh, n) + " of all demos"));
  wrap.appendChild(tile("Stale", stale.toLocaleString(), pct(stale, n) + " of all demos"));
  var untagged = rows.filter(function (r) { return !r.areas || !r.areas.length; }).length;
  var reviewed = rows.filter(function (r) { return r.reviewed; }).length;
  wrap.appendChild(tile("Not tagged", untagged.toLocaleString(),
    reviewed.toLocaleString() + " of " + n.toLocaleString() + " reviewed by a person"));
  return wrap;
}

function cardWithHead(title, sub, csv) {
  var c = el("div", "hub-act__card hub-dash__card");
  var head = el("div", "hub-dash__head");
  var words = el("div");
  words.appendChild(el("h3", null, title));
  if (sub) words.appendChild(el("div", "hub-act__sub", sub));
  head.appendChild(words);
  if (csv) {
    var b = el("button", "hub-dash__csv", "CSV");
    b.type = "button";
    b.title = "Download these numbers as CSV";
    b.addEventListener("click", csv);
    head.appendChild(b);
  }
  c.appendChild(head);
  return c;
}

function statusPill(status) {
  if (!status) return el("span", "hub-cov__none", "–");
  var p = el("span", "hub-cov__status hub-cov__status--" + status.toLowerCase().replace(/\s+/g, "-"),
    status);
  return p;
}

function pick(pane, changes) {
  Object.keys(changes).forEach(function (k) {
    cov.filters[k] = cov.filters[k] === changes[k] ? "" : changes[k];
  });
  cov.shown = PAGE;
  draw(pane);
  var lib = pane.querySelector(".hub-cov__library");
  if (lib) lib.scrollIntoView({ behavior: "smooth", block: "start" });
}

function areaCard(rows, settings, pane) {
  var stats = byArea(rows, settings).filter(function (o) { return o.total || o.area !== NOT_TAGGED; });
  var max = Math.max.apply(null, [1].concat(stats.map(function (o) {
    return Math.max(o.video, o.ldk, o.vdk); })));
  var newest = releaseNames(settings).length - 2;  // the last before n/a
  var c = cardWithHead("Coverage by capability area",
    "Demos per area and type; an area's freshness is its freshest demo's. Pick an area "
    + "to list its demos.", function () {
      csv("coverage-by-area", ["Capability area", "Videos", "LDKs", "VDKs", "Total",
        "Newest", "Latest release", "Fresh", "Aging", "Stale", "Not rated", "Status"],
        stats.map(function (o) {
          return [o.area, o.video, o.ldk, o.vdk, o.total, o.newest || "", o.latestName || "",
            o.fresh.Fresh, o.fresh.Aging, o.fresh.Stale, o.fresh["Not rated"], o.status || ""];
        }));
    });
  var t = el("table", "hub-cov__table hub-cov__grid");
  var head = el("tr");
  ["Capability area", "Videos", "LDKs", "VDKs", "Total", "Freshness mix", "Newest",
    "Latest release", "Status"]
    .forEach(function (h, i) {
      var th = el("th", i > 0 && i < 5 ? "num" : null, h);
      th.scope = "col";
      head.appendChild(th);
    });
  var thead = el("thead");
  thead.appendChild(head);
  t.appendChild(thead);
  var body = el("tbody");
  stats.forEach(function (o) {
    var tr = el("tr", cov.filters.area === o.area ? "is-on" : null);
    var name = el("th");
    name.scope = "row";
    var b = el("button", "hub-cov__link", o.area);
    b.type = "button";
    b.addEventListener("click", function () { pick(pane, { area: o.area }); });
    name.appendChild(b);
    tr.appendChild(name);
    TYPES.forEach(function (ty) {
      var td = el("td", "num hub-cov__heat " + TYPE_CLASS[ty]);
      // Capped at 0.5 so the number stays readable on the deep violet.
      td.style.setProperty("--a", String(o[ty] ? 0.1 + 0.4 * o[ty] / max : 0));
      if (o[ty]) {
        var cell = el("button", "hub-cov__cell", String(o[ty]));
        cell.type = "button";
        cell.title = o.area + " · " + TYPE_NAME[ty] + ": " + o[ty];
        cell.addEventListener("click", function () { pick(pane, { area: o.area, type: ty }); });
        td.appendChild(cell);
      } else {
        td.appendChild(el("span", "hub-cov__gap", "–"));
        td.title = "No " + TYPE_NAME[ty].toLowerCase() + " for " + o.area;
      }
      tr.appendChild(td);
    });
    tr.appendChild(el("td", "num hub-cov__total", String(o.total)));
    tr.appendChild(mixCell(o));
    tr.appendChild(el("td", "hub-cov__nowrap", o.newest ? shortDate(o.newest) : "–"));
    var lr = el("td", "hub-cov__nowrap", o.latestName || "–");
    if (o.latestName) {
      // How far the area's newest release is behind the product's newest.
      var behind = newest - o.latest;
      lr.appendChild(el("div", "hub-cov__meta", behind === 0 ? "newest release"
        : behind + (behind === 1 ? " release" : " releases") + " behind"));
    }
    tr.appendChild(lr);
    var st = el("td");
    st.appendChild(statusPill(o.status));
    tr.appendChild(st);
    body.appendChild(tr);
  });
  t.appendChild(body);
  var scroll = el("div", "hub-cov__scroll");
  scroll.appendChild(t);
  c.appendChild(scroll);
  return c;
}

/* An area's demos by freshness as one thin bar, the counts written under
 * it (Elio's "age profile"). The status colours are right here: this is
 * the one place they mean what they say. */
function mixCell(o) {
  var td = el("td", "hub-cov__mix-cell");
  if (!o.total) { td.appendChild(el("span", "hub-cov__none", "–")); return td; }
  var bar = el("div", "hub-cov__mix");
  bar.setAttribute("role", "img");
  var said = FRESHNESS.filter(function (f) { return o.fresh[f]; }).map(function (f) {
    return o.fresh[f] + " " + f.toLowerCase();
  });
  bar.setAttribute("aria-label", said.join(", "));
  FRESHNESS.forEach(function (f) {
    if (!o.fresh[f]) return;
    var seg = el("span", "hub-cov__mix-" + f.toLowerCase().replace(/\s+/g, "-"));
    seg.style.flexGrow = String(o.fresh[f]);
    bar.appendChild(seg);
  });
  td.appendChild(bar);
  td.appendChild(el("div", "hub-cov__meta", said.join(" · ")));
  return td;
}

function releaseCard(rows, settings, pane) {
  var names = releaseNames(settings).filter(function (n) {
    return rows.some(function (r) { return r.release === n; });
  });
  var counts = names.map(function (n) {
    var o = { release: n, total: 0 };
    TYPES.forEach(function (t) { o[t] = 0; });
    rows.forEach(function (r) { if (r.release === n) { o[r.type] += 1; o.total += 1; } });
    return o;
  });
  var c = cardWithHead("Demos by release", "The release each demo shows. Pick a bar to list "
    + "its demos; how a release is worked out is under About the data.", function () {
      csv("coverage-by-release", ["Release"].concat(TYPES.map(function (t) {
        return TYPE_NAME[t]; })).concat(["Total"]), counts.map(function (o) {
          return [o.release].concat(TYPES.map(function (t) { return o[t]; })).concat([o.total]);
        }));
    });
  c.appendChild(legend());
  var max = Math.max.apply(null, [1].concat(counts.map(function (o) { return o.total; })));
  var chart = el("div", "hub-cov__cols");
  chart.setAttribute("role", "list");
  counts.forEach(function (o) {
    var col = el("button", "hub-cov__col" + (cov.filters.release === o.release ? " is-on" : ""));
    col.type = "button";
    col.setAttribute("role", "listitem");
    col.title = o.release + ": " + TYPES.map(function (t) {
      return o[t] + " " + TYPE_SHORT[t]; }).join(", ");
    col.addEventListener("click", function () { pick(pane, { release: o.release }); });
    col.appendChild(el("span", "hub-cov__col-n", String(o.total)));
    var stack = el("span", "hub-cov__stack");
    stack.style.height = Math.max(2, Math.round(150 * o.total / max)) + "px";
    TYPES.slice().reverse().forEach(function (t) {
      if (!o[t]) return;
      var seg = el("span", "hub-cov__seg " + TYPE_CLASS[t]);
      seg.style.flexGrow = String(o[t]);
      stack.appendChild(seg);
    });
    col.appendChild(stack);
    col.appendChild(el("span", "hub-cov__col-label", o.release));
    var ga = gaOf(settings, o.release);
    if (ga) col.appendChild(el("span", "hub-cov__col-ga", "GA " + shortDate(ga)));
    chart.appendChild(col);
  });
  c.appendChild(chart);
  return c;
}

function legend() {
  var l = el("div", "hub-cov__legend");
  TYPES.forEach(function (t) {
    var i = el("span", "hub-cov__key " + TYPE_CLASS[t]);
    i.appendChild(el("i"));
    i.appendChild(document.createTextNode(TYPE_NAME[t]));
    l.appendChild(i);
  });
  return l;
}

function gaOf(settings, name) {
  for (var i = 0; i < settings.releases.length; i++) {
    if (settings.releases[i].name === name) return settings.releases[i].ga || null;
  }
  return null;
}

/* ------------------------------------------------------------ timeline */

/* Elio's "Release timeline by extension": a lane per capability area, a dot
 * per demo on its publish date, a dashed line at each release's GA. A demo
 * in two areas sits in both lanes. Dots are coloured by type, and it opens
 * on the last TL_RECENT releases with an All years switch. Liwei picked this
 * over colouring by release, as Elio's concept did (2026-12-14): a dozen
 * release colours could not be told apart, and the GA lines already show
 * the release. */

var SVG_NS = "http://www.w3.org/2000/svg";
var TL_RECENT = 4;
var TL_LANE = 26;

function svgEl(tag, attrs, text) {
  var n = document.createElementNS(SVG_NS, tag);
  Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
  if (text != null) n.textContent = text;
  return n;
}

function dayNum(iso) { return Date.parse(iso + "T00:00:00Z") / 864e5; }

function spread(id) {
  // The same small vertical offset for a demo every time, so dots on the
  // same day don't sit exactly on top of each other.
  var h = 0;
  for (var i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 9973;
  return (h % 7 - 3) * 2;
}

function timelineCard(rows, settings, pane) {
  var rels = settings.releases.filter(function (r) { return r.ga; });
  var recent = rels[Math.max(0, rels.length - 1 - TL_RECENT)];
  var from = !cov.tlAll && recent ? dayNum(recent.ga) - 45 : null;
  var shown = rows.filter(function (r) {
    return r.published && (from === null || dayNum(r.published) >= from);
  });
  var lanes = areaNames(settings).filter(function (a) {
    return shown.some(function (r) { return areasOf(r).indexOf(a) >= 0; });
  });
  var c = cardWithHead("Release timeline by capability area",
    "Each dot is a demo on its publish date; dashed lines mark each release's GA. A demo "
    + "in two areas shows in both. Point at a dot for its details, click it to open the demo.",
    function () {
      csv("coverage-timeline", ["Demo", "Type", "Capability areas", "Published", "Release"],
        shown.map(function (r) {
          return [r.title, TYPE_ONE[r.type], areasOf(r).join("; "), r.published, releaseOf(r)];
        }));
    });
  c.classList.add("hub-cov__tl-card");
  var keys = el("div", "hub-cov__tl-keys");
  keys.appendChild(legend());
  var modes = el("div", "hub-cov__modes");
  modes.setAttribute("role", "group");
  modes.setAttribute("aria-label", "Years shown");
  [[false, (recent ? recent.name : "Recent") + " onward"], [true, "All years"]]
    .forEach(function (m) {
      var b = el("button", "hub-cov__mode", m[1]);
      b.type = "button";
      b.setAttribute("aria-pressed", String(!!cov.tlAll === m[0]));
      b.addEventListener("click", function () {
        if (!!cov.tlAll === m[0]) return;
        cov.tlAll = m[0];
        c.replaceWith(timelineCard(rows, settings, pane));
      });
      modes.appendChild(b);
    });
  keys.appendChild(modes);
  c.appendChild(keys);
  var box = el("div", "hub-cov__tl");
  var tip = el("div", "hub-cov__tip");
  tip.hidden = true;
  box.appendChild(tip);
  c.appendChild(box);
  if (!shown.length) {
    box.appendChild(el("div", "hub-act__sub", "No demos with a publish date."));
    return c;
  }
  var lastWidth = 0;
  var watch = new ResizeObserver(function () {
    if (!box.isConnected) { watch.disconnect(); return; }
    var w = box.clientWidth;
    if (!w || w === lastWidth) return;
    lastWidth = w;
    drawTimeline(box, tip, w, shown, lanes, rels, pane);
  });
  watch.observe(box);
  return c;
}

function drawTimeline(box, tip, width, shown, lanes, rels, pane) {
  var old = box.querySelector("svg");
  if (old) old.remove();
  tip.hidden = true;
  var W = Math.max(width, 320);
  var narrow = W < 700;
  var m = { l: narrow ? 160 : 262, r: 16, t: 40, b: 28 };
  var H = m.t + m.b + lanes.length * TL_LANE;
  var days = shown.map(function (r) { return dayNum(r.published); });
  var lo = Math.min.apply(null, days) - 30;
  var hi = Math.max.apply(null, days.concat(rels.map(function (r) { return dayNum(r.ga); }))) + 30;
  var x = function (d) { return m.l + (d - lo) / (hi - lo) * (W - m.l - m.r); };
  var svg = svgEl("svg", { width: W, height: H, role: "img",
    "aria-label": "Timeline of " + shown.length + " demos by capability area, with each "
      + "release's GA date marked. The same demos are listed in the table below." });
  lanes.forEach(function (a, i) {
    var y = m.t + i * TL_LANE;
    var on = cov.filters.area === a;
    if (on || i % 2 === 0) {
      svg.appendChild(svgEl("rect", { x: m.l, y: y, width: W - m.l - m.r, height: TL_LANE,
        "class": on ? "hub-cov__tl-band is-on" : "hub-cov__tl-band" }));
    }
    var max = narrow ? 24 : 40;
    var label = svgEl("text", { x: m.l - 8, y: y + TL_LANE / 2 + 4, "text-anchor": "end",
      "class": "hub-cov__tl-lane" + (on ? " is-on" : "") },
      a.length > max ? a.slice(0, max - 1) + "…" : a);
    label.appendChild(svgEl("title", {}, a + " · pick to list its demos"));
    label.addEventListener("click", function () { pick(pane, { area: a }); });
    svg.appendChild(label);
  });
  var lastX = -1e9, row = 0;
  rels.forEach(function (r) {
    var d = dayNum(r.ga);
    if (d < lo || d > hi) return;
    var gx = x(d);
    var line = svgEl("line", { x1: gx, x2: gx, y1: m.t - 4, y2: H - m.b,
      "class": "hub-cov__tl-ga" });
    svg.appendChild(line);
    row = gx - lastX < 64 ? 1 - row : 0;
    lastX = gx;
    var t = svgEl("text", { x: gx, y: row ? m.t - 8 : m.t - 22, "text-anchor": "middle",
      "class": "hub-cov__tl-ga-label" }, r.name);
    t.appendChild(svgEl("title", {}, r.name + " GA " + longDate(r.ga)));
    svg.appendChild(t);
  });
  var y0 = new Date(lo * 864e5).getUTCFullYear() + 1;
  var y1 = new Date(hi * 864e5).getUTCFullYear();
  var step = (W - m.l - m.r) / Math.max(1, y1 - y0 + 1) < 44 ? 2 : 1;
  for (var yr = y0; yr <= y1; yr += step) {
    var tx = x(dayNum(yr + "-01-01"));
    svg.appendChild(svgEl("line", { x1: tx, x2: tx, y1: H - m.b, y2: H - m.b + 4,
      "class": "hub-cov__tl-tick" }));
    svg.appendChild(svgEl("text", { x: tx, y: H - m.b + 16, "text-anchor": "middle",
      "class": "hub-cov__tl-year" }, String(yr)));
  }
  svg.appendChild(svgEl("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b,
    "class": "hub-cov__tl-tick" }));
  shown.forEach(function (r) {
    areasOf(r).forEach(function (a) {
      var i = lanes.indexOf(a);
      if (i < 0) return;
      var dot = svgEl("circle", { cx: x(dayNum(r.published)),
        cy: m.t + i * TL_LANE + TL_LANE / 2 + spread(r.id), r: 4.5,
        "class": "hub-cov__tl-dot " + TYPE_CLASS[r.type]
          + (cov.filters.area && cov.filters.area !== a ? " is-dim" : "") });
      dot.addEventListener("mouseenter", function (ev) { showTip(box, tip, ev, r, a); });
      dot.addEventListener("mouseleave", function () { tip.hidden = true; });
      dot.addEventListener("click", function () {
        location.hash = "#/asset/" + encodeURIComponent(r.id);
      });
      svg.appendChild(dot);
    });
  });
  box.appendChild(svg);
}

function showTip(box, tip, ev, r, area) {
  tip.innerHTML = "";
  tip.appendChild(el("b", null, r.title));
  [TYPE_ONE[r.type] + " · " + area,
   "Published " + longDate(r.published) + (r.freshness ? " · " + r.freshness : ""),
   releaseOf(r) + (RELEASE_BASIS[r.release_basis] ? " · " + RELEASE_BASIS[r.release_basis] : "")
     + (r.release_confidence ? ", " + r.release_confidence : "")
  ].forEach(function (s) { tip.appendChild(el("span", null, s)); });
  tip.hidden = false;
  var b = box.getBoundingClientRect();
  var left = Math.min(Math.max(ev.clientX - b.left + 12, 0), Math.max(box.clientWidth - 262, 0));
  var top = ev.clientY - b.top - tip.offsetHeight - 10;
  tip.style.left = left + "px";
  tip.style.top = (top < 0 ? ev.clientY - b.top + 14 : top) + "px";
}

function matrixCard(rows, settings, pane) {
  var areas = areaNames(settings);
  var releases = releaseNames(settings).filter(function (n) {
    return rows.some(function (r) { return r.release === n; });
  });
  var grid = {};
  var max = 1;
  rows.forEach(function (r) {
    areasOf(r).forEach(function (a) {
      var k = a + "|" + r.release;
      grid[k] = (grid[k] || 0) + 1;
      // n/a (Mathcad, all 43 in one cell) would set the scale and fade
      // every release cell, so it is left out of it.
      if (r.release !== NA && grid[k] > max) max = grid[k];
    });
  });
  areas = areas.filter(function (a) {
    return a !== NOT_TAGGED || releases.some(function (n) { return grid[a + "|" + n]; });
  });
  var c = cardWithHead("Capability areas by release",
    "How many demos of each area show each release. A dash is a gap: nothing for that "
    + "area on that release.", function () {
      csv("coverage-area-by-release", ["Capability area"].concat(releases),
        areas.map(function (a) {
          return [a].concat(releases.map(function (n) { return grid[a + "|" + n] || 0; }));
        }));
    });
  var t = el("table", "hub-cov__table hub-cov__matrix");
  var thead = el("thead");
  var head = el("tr");
  var corner = el("th", null, "Capability area");
  corner.scope = "col";
  head.appendChild(corner);
  releases.forEach(function (n) {
    // The full name, on two lines ("Creo" over "4.0") so 13 columns still fit.
    var th = el("th", "num hub-cov__relhead");
    var parts = n.match(/^(\S+) (.+)$/);
    if (parts) {
      th.appendChild(el("span", null, parts[1]));
      th.appendChild(el("span", null, parts[2]));
    } else {
      th.textContent = n;
    }
    th.scope = "col";
    th.title = n;
    head.appendChild(th);
  });
  thead.appendChild(head);
  t.appendChild(thead);
  var body = el("tbody");
  areas.forEach(function (a) {
    var tr = el("tr");
    var th = el("th", null, a);
    th.scope = "row";
    tr.appendChild(th);
    releases.forEach(function (n) {
      var v = grid[a + "|" + n] || 0;
      var td = el("td", "num hub-cov__heat hub-cov__heat--ink");
      td.style.setProperty("--a", String(v ? 0.08 + 0.42 * Math.min(1, v / max) : 0));
      if (v) {
        var b = el("button", "hub-cov__cell", String(v));
        b.type = "button";
        b.title = a + " · " + n + ": " + v;
        b.addEventListener("click", function () { pick(pane, { area: a, release: n }); });
        td.appendChild(b);
      } else {
        td.appendChild(el("span", "hub-cov__gap", "–"));
      }
      tr.appendChild(td);
    });
    body.appendChild(tr);
  });
  t.appendChild(body);
  var scroll = el("div", "hub-cov__scroll");
  scroll.appendChild(t);
  c.appendChild(scroll);
  return c;
}

/* ------------------------------------------------------------- library */

function libraryCard(rows, settings, pane, live) {
  var f = cov.filters;
  var hits = rows.filter(function (r) { return matches(r, f); });
  hits.sort(function (a, b) {
    return (b.published || "").localeCompare(a.published || "") || a.title.localeCompare(b.title);
  });
  var title = cov.mode === "review" ? "Review capability areas and releases" : "Demos";
  var sub = hits.length.toLocaleString() + " of " + rows.length.toLocaleString() + " demos"
    + (cov.mode === "review" ? ". Edit sets a demo's areas and release on the Hub; they count "
       + "in the Dashboard from the next count." : ", newest first.");
  var c = cardWithHead(title, sub, function () {
    csv("coverage-demos", ["Title", "Type", "Capability areas", "Areas from", "Release",
      "Release from", "Release confidence", "Published", "Freshness", "Why", "Library",
      "Products", "Link"], hits.map(function (r) {
        return [r.title, TYPE_ONE[r.type], areasOf(r).join("; "), AREA_BASIS[r.areas_basis] || "",
          releaseOf(r), RELEASE_BASIS[r.release_basis] || "", r.release_confidence,
          r.published || "", r.freshness, r.freshness_why, r.library,
          (r.products || []).join("; "),
          location.origin + "/#/asset/" + encodeURIComponent(r.id)];
      }));
  });
  c.classList.add("hub-cov__library");
  c.appendChild(filterBar(rows, settings, pane));
  var t = el("table", "hub-cov__table hub-cov__rows");
  var thead = el("thead");
  var hr = el("tr");
  ["Demo", "Type", "Capability areas", "Release", "Published", "Freshness"]
    .concat(cov.mode === "review" ? [""] : []).forEach(function (h) {
      var th = el("th", null, h);
      th.scope = "col";
      hr.appendChild(th);
    });
  thead.appendChild(hr);
  t.appendChild(thead);
  var body = el("tbody");
  hits.slice(0, cov.shown).forEach(function (r) {
    body.appendChild(demoRow(r, settings, pane));
    if (cov.mode === "review" && cov.open === r.id) body.appendChild(editorRow(r, settings, pane));
  });
  t.appendChild(body);
  var scroll = el("div", "hub-cov__scroll");
  scroll.appendChild(t);
  c.appendChild(scroll);
  if (hits.length > cov.shown) {
    var more = el("button", "hub-dash__csv hub-cov__more",
      "Show " + Math.min(PAGE, hits.length - cov.shown) + " more");
    more.type = "button";
    more.addEventListener("click", function () { cov.shown += PAGE; draw(pane); });
    c.appendChild(more);
  }
  if (!hits.length) c.appendChild(el("div", "hub-act__sub", "No demo matches these filters."));
  return c;
}

function select(label, value, options, onChange) {
  var s = el("select", "hub-cov__select");
  s.setAttribute("aria-label", label);
  var all = el("option", null, label + ": all");
  all.value = "";
  s.appendChild(all);
  options.forEach(function (o) {
    var opt = el("option", null, o[1]);
    opt.value = o[0];
    if (o[0] === value) opt.selected = true;
    s.appendChild(opt);
  });
  s.addEventListener("change", function () { onChange(s.value); });
  return s;
}

function filterBar(rows, settings, pane) {
  var f = cov.filters;
  var bar = el("div", "hub-cov__filters");
  function set(key) {
    return function (v) { f[key] = v; cov.shown = PAGE; draw(pane); };
  }
  bar.appendChild(select("Area", f.area, areaNames(settings).map(function (a) {
    return [a, a]; }), set("area")));
  bar.appendChild(select("Type", f.type, TYPES.map(function (t) { return [t, TYPE_NAME[t]]; }),
    set("type")));
  bar.appendChild(select("Release", f.release, releaseNames(settings).concat(["Unknown"])
    .filter(function (n) { return rows.some(function (r) { return releaseOf(r) === n; }); })
    .map(function (n) { return [n, n]; }), set("release")));
  bar.appendChild(select("Freshness", f.fresh, FRESHNESS.map(function (s) { return [s, s]; }),
    set("fresh")));
  var q = el("input", "hub-cov__search");
  q.type = "search";
  q.placeholder = "Search titles and products";
  q.value = f.q;
  q.setAttribute("aria-label", "Search the demos");
  var timer;
  q.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      f.q = q.value.trim();
      cov.shown = PAGE;
      draw(pane);
      var again = pane.querySelector(".hub-cov__search");
      if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
    }, 250);
  });
  bar.appendChild(q);
  if (cov.mode === "review") {
    var lab = el("label", "hub-cov__check");
    var box = el("input");
    box.type = "checkbox";
    box.checked = f.todo;
    box.addEventListener("change", function () { f.todo = box.checked; cov.shown = PAGE; draw(pane); });
    lab.appendChild(box);
    lab.appendChild(document.createTextNode(" Not reviewed yet"));
    bar.appendChild(lab);
  }
  if (f.area || f.type || f.release || f.fresh || f.q) {
    var clear = el("button", "hub-act__chip", "Clear filters ×");
    clear.type = "button";
    clear.addEventListener("click", function () {
      cov.filters = { area: "", type: "", release: "", fresh: "", q: "", todo: f.todo };
      cov.shown = PAGE;
      draw(pane);
    });
    bar.appendChild(clear);
  }
  return bar;
}

function demoRow(r, settings, pane) {
  var tr = el("tr", cov.open === r.id ? "is-open" : null);
  var name = el("td", "hub-cov__title");
  var a = el("a", null, r.title);
  a.href = "#/asset/" + encodeURIComponent(r.id);
  name.appendChild(a);
  name.appendChild(el("div", "hub-cov__meta", [r.library].concat(
    (r.products || []).slice(0, 3)).join(" · ")));
  tr.appendChild(name);
  var ty = el("td");
  var chip = el("span", "hub-cov__type " + TYPE_CLASS[r.type], TYPE_ONE[r.type]);
  ty.appendChild(chip);
  tr.appendChild(ty);
  var ar = el("td", "hub-cov__areas-cell");
  areasOf(r).forEach(function (x) {
    ar.appendChild(el("span", "hub-cov__area" + (x === NOT_TAGGED ? " is-none" : ""), x));
  });
  ar.appendChild(el("div", "hub-cov__meta", (AREA_BASIS[r.areas_basis] || "")
    + (r.areas_basis === "ai" && r.areas_confidence ? " · " + r.areas_confidence + " confidence" : "")
    + (r.reviewed ? " · reviewed" : "")));
  if (r.areas_why && r.areas_basis === "ai") ar.title = r.areas_why;
  tr.appendChild(ar);
  var rel = el("td", "hub-cov__rel");
  rel.appendChild(el("div", null, releaseOf(r)));
  rel.appendChild(el("div", "hub-cov__meta", (RELEASE_BASIS[r.release_basis] || "")
    + (r.release_confidence ? " · " + r.release_confidence : "")));
  rel.title = r.release_why || "";
  tr.appendChild(rel);
  tr.appendChild(el("td", "hub-cov__nowrap", r.published ? shortDate(r.published) : "–"));
  var fr = el("td", "hub-cov__fresh");
  fr.appendChild(statusPill(r.freshness));
  fr.appendChild(el("div", "hub-cov__meta", r.freshness_why || ""));
  tr.appendChild(fr);
  if (cov.mode === "review") {
    var td = el("td");
    var b = el("button", "hub-dash__csv", cov.open === r.id ? "Close" : "Edit");
    b.type = "button";
    b.addEventListener("click", function () {
      cov.open = cov.open === r.id ? null : r.id;
      draw(pane);
    });
    td.appendChild(b);
    tr.appendChild(td);
  }
  return tr;
}

/* -------------------------------------------------------------- editor */

function editorRow(r, settings, pane) {
  var tr = el("tr", "hub-cov__editor-row");
  var td = el("td");
  td.colSpan = 7;
  var box = el("div", "hub-cov__editor");
  var hub = r.hub_set || {};

  var areaBox = el("fieldset", "hub-cov__areas");
  areaBox.appendChild(el("legend", null, "Capability areas"));
  var chosen = (hub.areas !== undefined ? hub.areas : r.areas) || [];
  settings.areas.forEach(function (a) {
    var lab = el("label", "hub-cov__check");
    lab.title = (a.definition || "") + (a.owner ? " Product manager: " + a.owner + "." : "");
    var c = el("input");
    c.type = "checkbox";
    c.value = a.name;
    c.checked = chosen.indexOf(a.name) >= 0;
    lab.appendChild(c);
    lab.appendChild(document.createTextNode(" " + a.name));
    areaBox.appendChild(lab);
  });
  box.appendChild(areaBox);

  var side = el("div", "hub-cov__editor-side");
  var relLab = el("label", "hub-cov__field", "Release");
  var rel = el("select", "hub-cov__select");
  var auto = el("option", null, "Automatic" + (hub.release ? "" : " (" + releaseOf(r) + ", "
    + (RELEASE_BASIS[r.release_basis] || "").toLowerCase() + ")"));
  auto.value = "";
  rel.appendChild(auto);
  releaseNames(settings).forEach(function (n) {
    var o = el("option", null, n === NA ? "n/a: not on the release train" : n);
    o.value = n;
    if (hub.release === n) o.selected = true;
    rel.appendChild(o);
  });
  relLab.appendChild(rel);
  side.appendChild(relLab);
  var why = [];
  why.push("Areas now: " + (AREA_BASIS[r.areas_basis] || "") + (r.areas_why ? " (" + r.areas_why + ")" : ""));
  why.push("Release now: " + (r.release_why || ""));
  if (r.product_version) why.push("Product Version column: " + r.product_version);
  if (r.suggestion) why.push("AI suggested: " + (r.suggestion.areas || []).join(", ")
    + " (" + r.suggestion.confidence + ") " + (r.suggestion.reason || ""));
  why.forEach(function (w) { side.appendChild(el("div", "hub-cov__meta", w)); });

  var actions = el("div", "hub-cov__actions");
  var save = el("button", "hub-cov__save", "Save");
  save.type = "button";
  save.addEventListener("click", function () {
    var areas = Array.prototype.slice.call(areaBox.querySelectorAll("input:checked"))
      .map(function (i) { return i.value; });
    send(r, { areas: areas, release: rel.value || null }, pane);
  });
  actions.appendChild(save);
  if (!hub.areas && r.areas && r.areas.length) {
    var ok = el("button", "hub-dash__csv", "Confirm as shown");
    ok.type = "button";
    ok.title = "Keep these areas, marked reviewed";
    ok.addEventListener("click", function () {
      send(r, { areas: r.areas, release: rel.value || null }, pane);
    });
    actions.appendChild(ok);
  }
  if (hub.areas !== undefined || hub.release) {
    var reset = el("button", "hub-dash__csv", "Back to automatic");
    reset.type = "button";
    reset.addEventListener("click", function () { send(r, { areas: null, release: null }, pane); });
    actions.appendChild(reset);
  }
  side.appendChild(actions);
  box.appendChild(side);
  td.appendChild(box);
  tr.appendChild(td);
  return tr;
}

function send(r, values, pane) {
  getJson("/api/coverage/tags/" + encodeURIComponent(r.id) + "?product="
    + encodeURIComponent(cov.product), {
      method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values)
    }).then(function (row) {
      if (row.forbidden) { report("Tagging needs Tag capability areas and releases.", true); return; }
      var list = cov.review.rows;
      for (var i = 0; i < list.length; i++) if (list[i].id === row.id) list[i] = row;
      cov.open = null;
      report("Saved: " + row.title);
      draw(pane);
    }).catch(function (err) { report("Could not save: " + err.message, true); });
}

/* --------------------------------------------------------------- about */

function aboutCard(settings, src) {
  var c = el("div", "hub-act__card");
  var det = el("details", "hub-cov__about");
  det.appendChild(el("summary", null, "About the data"));
  var p = function (t) { det.appendChild(el("p", null, t)); };
  p("What is counted: every " + settings.product + " video, Live Demo Kit and Video Demo Kit "
    + "the Hub lists to PTC people, from the Demo Catalog, Demo Video, GXC Video and "
    + "Consensus; archived and hidden demos are not"
    + ((settings.excluded_products || []).length ? ", nor demos showing only "
       + settings.excluded_products.join(", ") : "") + ". Counted once a month, on the first; "
    + "a reviewer can count again at once. A demo in two capability areas counts in both.");
  p("Release, first that applies: set on the Hub by a reviewer; \"n/a\" for products with "
    + "releases of their own (" + (settings.own_versions || []).join(", ") + "); the kit's "
    + "Product Version column; a version named in the title; otherwise the release current "
    + "on the publish date. A date up to " + settings.launch_window_days + " days before a "
    + "launch counts for the coming release (launch content), and any date that close to "
    + "a launch is low confidence. A release with no launch date yet is credited only when "
    + "it is named.");
  p("Capability areas, first that applies: set on the Hub by a reviewer; the demo's "
    + "products (Creo Simulation Live → Simulation & Analysis); an AI suggestion from the "
    + "title and description; words in the title. Only a reviewer's choice counts as "
    + "reviewed. The areas follow PTC's Creo packaging (Creo Design Packages and Solution "
    + "Capabilities, 2026) and the MCAD product management split, which names each area's "
    + "product manager.");
  var f = settings.freshness;
  p("Freshness: a video by its age — Fresh up to " + f.video_fresh_days + " days, Aging up "
    + "to " + f.video_aging_days + ", Stale after. A kit by how many releases it is behind "
    + "the current one — Fresh up to " + f.kit_fresh_behind + ", Aging up to "
    + f.kit_aging_behind + ", Stale after — because a kit's date is its files' last edit, "
    + "not when it was made. A demo confirmed Still current is Fresh while that lasts. An "
    + "area's status is its freshest demo's.");
  var t = el("table", "hub-cov__table");
  var head = el("tr");
  ["Release", "Launched", "Source"].forEach(function (h) { head.appendChild(el("th", null, h)); });
  t.appendChild(head);
  settings.releases.forEach(function (r) {
    var tr = el("tr");
    tr.appendChild(el("td", null, r.name));
    tr.appendChild(el("td", "hub-cov__nowrap", r.ga ? longDate(r.ga) : "not set"));
    tr.appendChild(el("td", null, r.source || ""));
    t.appendChild(tr);
  });
  det.appendChild(el("h4", null, "Launch dates used"));
  det.appendChild(t);
  det.appendChild(el("h4", null, "Capability areas"));
  var dl = el("dl", "hub-cov__defs");
  settings.areas.forEach(function (a) {
    dl.appendChild(el("dt", null, a.name));
    dl.appendChild(el("dd", null, (a.definition || "")
      + (a.owner ? " Product manager: " + a.owner + "." : "")));
  });
  det.appendChild(dl);
  if (src.snap) {
    det.appendChild(el("p", "hub-cov__meta", "This count: " + longDate(src.snap.as_of)
      + ", taken by " + (src.snap.taken_by || "the schedule") + "."
      + (src.snap.customised && src.snap.customised.length
        ? " Settings changed from the defaults: " + src.snap.customised.join(", ") + "." : "")));
  }
  if (cov.data && cov.data.can_configure) det.appendChild(adminTools());
  c.appendChild(det);
  return c;
}

/* For whoever runs the Hub's syncs: the settings as a file, and AI
 * suggestions imported from one, so Elio's answers change a file, not the
 * program. Both count from the next count. */
function adminTools() {
  var box = el("div", "hub-cov__admin");
  box.appendChild(el("h4", null, "Settings and suggestions"));
  box.appendChild(el("div", "hub-cov__meta", "Download the settings, change them (releases, "
    + "areas, own_versions, excluded_products, launch_window_days, freshness) and upload them; a key left out "
    + "keeps its default. AI suggestions: {\"items\": {demo id: {areas, confidence, reason}}}."));
  var row = el("div", "hub-cov__actions");
  var dl = el("button", "hub-dash__csv", "Download settings");
  dl.type = "button";
  dl.addEventListener("click", function () {
    getJson("/api/coverage/settings?product=" + encodeURIComponent(cov.product)).then(function (d) {
      var keep = {};
      ["releases", "earlier", "own_versions", "excluded_products", "launch_window_days",
       "freshness", "areas", "types"]
        .forEach(function (k) { keep[k] = d[k]; });
      var blob = new Blob([JSON.stringify(keep, null, 2)], { type: "application/json" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "coverage-settings-" + cov.product.toLowerCase() + ".json";
      document.body.appendChild(a);
      a.click();
      a.remove();
    }).catch(function (err) { report("Could not read the settings: " + err.message, true); });
  });
  row.appendChild(dl);
  row.appendChild(uploader("Upload settings", "PUT", "/api/coverage/settings", function () {
    return "Settings saved. They count from the next count.";
  }));
  row.appendChild(uploader("Import AI suggestions", "POST", "/api/coverage/suggestions",
    function (d) {
      return "Imported " + d.kept + " suggestions" + (d.unknown_ids.length
        ? "; " + d.unknown_ids.length + " ids are not " + cov.product + " demos" : "")
        + (d.unknown_areas.length ? "; unknown areas left out: " + d.unknown_areas.join(", ") : "")
        + ".";
    }));
  box.appendChild(row);
  return box;
}

function uploader(label, method, url, said) {
  var lab = el("label", "hub-dash__csv hub-cov__upload", label);
  var input = el("input");
  input.type = "file";
  input.accept = "application/json,.json";
  input.hidden = true;
  input.addEventListener("change", function () {
    var file = input.files && input.files[0];
    if (!file) return;
    file.text().then(function (text) {
      var body;
      try { body = JSON.parse(text); }
      catch (e) { report("That file is not JSON: " + e.message, true); return null; }
      return getJson(url + "?product=" + encodeURIComponent(cov.product), {
        method: method, headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      }).then(function (d) {
        if (d.forbidden) { report("This needs Run sync & migration.", true); return; }
        report(said(d));
        cov.review = null;
      });
    }).catch(function (err) { report(label + " failed: " + err.message, true); })
      .then(function () { input.value = ""; });
  });
  lab.appendChild(input);
  return lab;
}

/* --------------------------------------------------------------- utils */

var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function longDate(iso) {
  if (!iso) return "";
  var p = String(iso).slice(0, 10).split("-");
  return MONTHS[Number(p[1]) - 1] + " " + Number(p[2]) + ", " + p[0];
}

function shortDate(iso) {
  var p = String(iso).slice(0, 10).split("-");
  return MONTHS[Number(p[1]) - 1] + " " + p[0];
}

function csvCell(value) {
  var s = String(value == null ? "" : value);
  return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

function csv(name, header, rows) {
  var lines = [header.map(csvCell).join(",")].concat(rows.map(function (r) {
    return r.map(csvCell).join(",");
  }));
  var blob = new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  var link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name + "-" + cov.product.toLowerCase() + "-"
    + new Date().toISOString().slice(0, 10) + ".csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
}

export { loadCoverage };
