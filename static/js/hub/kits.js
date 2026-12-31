/* XDKs on the demo page (2026-12-18).
 *
 * A kit is a presenter's companion to a demo: recordings, a talk track,
 * clips and a link that launches the app (backend/services/
 * xdk.py). The server sends a kit only to PTC staff, and while
 * the Admin switch is off only to administrators and the people who can
 * create demos; this module draws what it is sent and never decides who may see it.
 *
 *   kitBox        under the description: on a kit, the demos it is for;
 *                 on a demo, its kits with their Launch buttons
 *   launchButton  a kit's primary action
 *   previewMark   "Preview" beside the title while the switch is off
 *   kitRow        Manage tab: the launch link and the demos it is for
 *   fileByPath    a script's link to a clip: #/asset/<id>/file?path=<path>
 *   kitSections   the files in groups, for the file list (clips/ and the
 *                 interactive script left out: kitFiles, kitCounts)
 */
import { el } from "../shared/dom.js";
import { fetchJSON } from "../shared/http.js";

var KIT = "xdk";

function isKit(asset) { return !!asset && asset.type === KIT; }

function launchHref(assetId) {
  return "/api/assets/" + encodeURIComponent(assetId) + "/launch";
}

function svgIcon(name) {
  var ns = "http://www.w3.org/2000/svg";
  var svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "orion-ico orion-ico--sm");
  var use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#" + name);
  svg.appendChild(use);
  return svg;
}

/* A new tab, with no referrer: the address can carry the XDP token. */
function launchButton(assetId, label, className) {
  var a = el("a", className || "btn-primary-sm vp-platform hub-kit__launch");
  a.href = launchHref(assetId);
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.appendChild(svgIcon("i-play"));
  a.appendChild(document.createTextNode(" " + label));
  return a;
}

function assetLink(link) {
  var a = el("a", "hub-kit__chip", link.title);
  a.href = "#/asset/" + encodeURIComponent(link.asset_id);
  return a;
}

/* Under the description. Empty and hidden when there is nothing to say. */
function kitBox(host, asset) {
  host.innerHTML = "";
  host.className = "hub-kit";
  if (isKit(asset)) {
    var demos = asset.for_demos || [];
    host.style.display = demos.length ? "" : "none";
    if (!demos.length) return;
    host.appendChild(el("span", "hub-kit__label", "Enablement for"));
    demos.forEach(function (d) { host.appendChild(assetLink(d)); });
    return;
  }
  var kits = asset.xdks || [];
  host.style.display = kits.length ? "" : "none";
  if (!kits.length) return;
  host.classList.add("hub-kit--box");
  var head = el("div", "hub-kit__head");
  head.appendChild(el("b", null, "Presenter enablement"));
  head.appendChild(el("span", "hub-kit__note", "PTC staff only"));
  host.appendChild(head);
  kits.forEach(function (k) {
    var row = el("div", "hub-kit__row");
    row.appendChild(assetLink(k));
    var actions = el("div", "hub-kit__actions");
    if (k.launch_label) {
      actions.appendChild(launchButton(k.asset_id, k.launch_label, "btn-ghost hub-kit__btn"));
    }
    var open = el("a", "btn-ghost hub-kit__btn", "Open kit");
    open.href = "#/asset/" + encodeURIComponent(k.asset_id);
    actions.appendChild(open);
    row.appendChild(actions);
    host.appendChild(row);
  });
}

/* Whether the Admin switch is on, asked once per page load. */
var switchState = null;
function kitsSwitchedOn() {
  if (!switchState) {
    switchState = fetch("/api/status")
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { return !!(d && d.hub_settings && d.hub_settings.show_xdks); })
      .catch(function () { return true; });
  }
  return switchState;
}

/* Beside the title: while the switch is off, only administrators and the
 * people who can create demos see kits, and they should know nobody else
 * does. */
function previewMark(meta, asset, pill) {
  if (!isKit(asset) && !(asset.xdks || []).length) return;
  kitsSwitchedOn().then(function (on) {
    if (on || meta.querySelector(".hub-kit__preview")) return;
    var p = pill("Preview: XDKs are hidden from users", "upload");
    p.classList.add("hub-kit__preview");
    p.title = "Admin → Hub display → XDKs is off: only administrators "
      + "and people who can create demos see kits until it is turned on.";
    meta.appendChild(p);
  });
}

/* The file a script links to by its path in the kit ("clips/Market_1.1.mp4"),
 * matched the way the page's sections match files: sub-folder and name,
 * case ignored. */
function fileByPath(asset, path) {
  var want = String(path || "").replace(/^\/+/, "").toLowerCase();
  return (asset.resources || []).find(function (f) {
    return ((f.subfolder ? f.subfolder + "/" : "") + (f.name || "")).toLowerCase() === want;
  }) || null;
}

/* ── an XDK's files, in groups (Liwei, 2026-12-21) ─────────────────── */

/* Sub-folders the file list leaves out, for everybody (Liwei and Seb,
 * 2026-12-22): the clips the script plays, and the interactive script the
 * presenter view is drawn from. Presenter view still finds them; Download
 * Kit opens the SharePoint folder that holds them. */
function hiddenFolder(name) {
  var n = String(name || "").toLowerCase();
  return n === "clips" || n.indexOf("interactive script") === 0;
}

/* The files the kit's page lists: everything but the hidden sub-folders. */
function kitFiles(asset) {
  return (asset.resources || []).filter(function (f) {
    return !(f.subfolder && hiddenFolder(String(f.subfolder).split("/")[0]));
  });
}

/* kitFiles counted by kind, the shape of an asset's resource_counts. */
function kitCounts(asset) {
  var counts = {};
  kitFiles(asset).forEach(function (f) {
    var k = f.kind || "other";
    counts[k] = (counts[k] || 0) + 1;
  });
  return counts;
}

function folderTitle(name) {
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/* Groups by where a file sits in the folder, not by what the script links:
 * the top of the folder holds the documents and the long videos (a .zip
 * there is a document like any other: no "full package", Liwei 2026-12-22,
 * since kits will not come with one and the Hub does not make one); each sub-folder (clips/) is a group of its own, closed until
 * opened, so 24 clips do not make one long list. Empty groups are left out.
 * The shape is detail.js's story sections: {title, text, files, open}. */
function kitSections(asset) {
  var top = { doc: [], video: [] };
  var folders = {};
  var order = [];
  kitFiles(asset).forEach(function (f) {
    if (f.subfolder) {
      var name = String(f.subfolder).split("/")[0];
      if (!folders[name]) { folders[name] = []; order.push(name); }
      folders[name].push(f);
    } else if (f.kind === "video") {
      top.video.push(f);
    } else {
      top.doc.push(f);
    }
  });
  var out = [
    { title: "Documents", files: top.doc, open: true, text: [] },
    // "Videos", not "Walkthrough and enablement videos": a file's name says
    // nothing reliable about which it is, and a kit may have only one
    // (Liwei, 2026-12-22).
    { title: "Videos", files: top.video, open: true, text: [] }
  ];
  order.forEach(function (name) {
    out.push({ title: folderTitle(name), files: folders[name], open: false, text: [] });
  });
  out = out.filter(function (s) { return s.files.length; });
  // A kit that is only its app so far (Liwei, 2026-12-31): nothing else to
  // read first, so its one group is not a closed drawer.
  if (out.length === 1) out[0].open = true;
  return out;
}

/* ── Manage tab ───────────────────────────────────────────────────── */

function kitRow(asset, r, setState, manageButton, refresh) {
  var demos = asset.for_demos || [];
  setState(r.state, asset.launch_label ? asset.launch_label : "No launch link",
           demos.length ? "For " + demos.map(function (d) { return d.title; }).join(", ")
                        : "Not linked to a demo yet");
  var edit = manageButton("Edit…");
  edit.addEventListener("click", function () {
    var open = r.row.querySelector(".hub-kit__form");
    if (open) { open.remove(); return; }
    r.row.appendChild(kitForm(asset, refresh));
  });
  r.actions.appendChild(edit);
  return r.row;
}

/* The demos a kit is for: chips and a search. `chosen` ([{asset_id, title}])
 * is changed in place. The Manage tab's form, and the upload page
 * (kitupload.js). */
function demoPicker(chosen, max) {
  var box = el("div");
  var list = el("div", "hub-kit__chosen");
  box.appendChild(list);
  var draw = function () {
    list.innerHTML = "";
    if (!chosen.length) list.appendChild(el("span", "hub-kit__note", "None yet."));
    chosen.forEach(function (d, i) {
      var chip = el("span", "hub-kit__chip");
      chip.appendChild(document.createTextNode(d.title + " "));
      var x = el("button", "hub-kit__remove", "×");
      x.type = "button";
      x.title = "Remove " + d.title;
      x.addEventListener("click", function () { chosen.splice(i, 1); draw(); });
      chip.appendChild(x);
      list.appendChild(chip);
    });
  };
  draw();

  var search = el("input", "hub-manage__input");
  search.type = "search";
  search.setAttribute("aria-label", "Add a demo");
  search.placeholder = "Add a demo: search by title";
  box.appendChild(search);
  var found = el("div", "hub-kit__found");
  box.appendChild(found);
  var timer = null;
  search.addEventListener("input", function () {
    clearTimeout(timer);
    var q = search.value.trim();
    if (q.length < 2) { found.innerHTML = ""; return; }
    timer = setTimeout(function () {
      fetchJSON("/api/assets?page_size=8&q=" + encodeURIComponent(q)).then(function (d) {
        found.innerHTML = "";
        (d.items || []).filter(function (a) {
          return a.type !== KIT && !chosen.some(function (c) { return c.asset_id === a.id; });
        }).forEach(function (a) {
          var b = el("button", "hub-kit__pick", a.title);
          b.type = "button";
          b.addEventListener("click", function () {
            if (max && chosen.length >= max) {
              found.textContent = "At most " + max + " demos.";
              return;
            }
            chosen.push({ asset_id: a.id, title: a.title });
            draw();
            found.innerHTML = "";
            search.value = "";
          });
          found.appendChild(b);
        });
        if (!found.children.length) found.appendChild(el("span", "hub-kit__note", "No demo matches."));
      }).catch(function (err) { found.textContent = err.message; });
    }, 250);
  });
  return box;
}

function kitForm(asset, refresh) {
  var form = el("div", "hub-manage__form hub-kit__form");
  form.appendChild(el("label", "hub-manage__lead", "Launch link (https; optional)"));
  var url = el("input", "hub-manage__input");
  url.type = "url";
  url.setAttribute("aria-label", "Launch link");
  url.placeholder = "https://xdp-hub.ptcxc.com/launch/…";
  url.value = asset.launch_url || "";
  form.appendChild(url);

  form.appendChild(el("p", "hub-manage__lead", "Enablement for these demos"));
  var chosen = (asset.for_demos || []).map(function (d) {
    return { asset_id: d.asset_id, title: d.title };
  });
  form.appendChild(demoPicker(chosen));

  var err = el("p", "hub-manage__err");
  var bar = el("div", "hub-manage__formbar");
  var save = el("button", "hub-manage__btn hub-manage__btn--primary", "Save");
  save.type = "button";
  var cancel = el("button", "hub-manage__btn", "Cancel");
  cancel.type = "button";
  bar.appendChild(save);
  bar.appendChild(cancel);
  form.appendChild(bar);
  form.appendChild(err);
  cancel.addEventListener("click", function () { form.remove(); });
  save.addEventListener("click", function () {
    save.disabled = cancel.disabled = true;
    err.textContent = "";
    fetchJSON("/api/assets/" + encodeURIComponent(asset.id) + "/enablement", {
      method: "PUT",
      body: { launch_url: url.value.trim() || null,
              for_demos: chosen.map(function (c) { return c.asset_id; }) }
    }).then(function () {
      refresh();
    }).catch(function (e) {
      save.disabled = cancel.disabled = false;
      err.textContent = e.message;
    });
  });
  return form;
}

export {
  demoPicker, fileByPath, hiddenFolder, isKit, kitBox, kitCounts, kitRow, kitSections, kitsSwitchedOn,
  launchButton, previewMark
};
