/* Create New Demo for an XDK (2026-12-30; docs/xdk-upload-design-2026-12-30.md).
 *
 * The same wizard as any kit (upload.js), with two steps of its own:
 *
 *   Metadata  a launch link and the demos the kit is for; PTC Only is
 *             always on; "Customer facing" and "Narrated audio" not asked
 *   Files     a box per part instead of one drop zone. Each box says where
 *             its files go in the kit's folder, so nobody types a folder
 *             name; a whole folder dropped at once is sorted into the boxes,
 *             and any file can be moved to another
 *
 * What a kit should have but lacks is said while it can still be added, the
 * clips the script plays included (kitscript.js), and most of it only warns.
 * The server checks the places again (services/xdk.py: check_files), whose
 * folder names come with the form (`layout`). */

import { button, el, isVideo, previewChoice, size, up, walkDrop } from "./upload.js";
import { demoPicker } from "./kits.js";
import { missingClips, scriptNeeds } from "./kitscript.js";
import { dialog } from "../shared/dialog.js";

var KIT = "xdk";
var BIG = 2e9;
var BOXES = [
  { key: "thumbnail", title: "Thumbnail", one: true, accept: ".jpg,.jpeg,.png,.webp",
    help: "The kit's picture in the Hub. Optional; one JPG, PNG or WebP, at most 5 MB." },
  { key: "script", title: "Script", accept: ".docx,.zip",
    help: "The Word script (.docx) and the interactive script (.zip). Presenter view uses the "
      + "interactive one; people download the Word one." },
  { key: "video", title: "Videos", accept: "video/*,.mp4,.mov,.m4v,.webm,.wmv,.avi,.mkv",
    help: "The walkthrough, a recorded enablement session, any other video." },
  { key: "clip", title: "Clips", accept: ".mp4", folders: true,
    help: "Every clip the script plays (.mp4), sub-folders kept. Not listed on the kit's page: "
      + "Presenter view plays them." },
  { key: "app", title: "App", folders: true,
    help: "The app build (.zip) and its setup README (.md)." },
  { key: "other", title: "Other documents",
    help: "Anything else: slides, PDFs, other zips." }
];
//: The app last: if a build of several GB stops, everything else is in.
var SEND_ORDER = ["thumbnail", "script", "clip", "video", "other", "app"];

function isKitUpload() { return up.kind === KIT; }

function newKit() { return { launch: "", demos: [], left: [], needs: null, needsFor: "" }; }

function ext(name) {
  var at = name.lastIndexOf(".");
  return at < 0 ? "" : name.slice(at + 1).toLowerCase();
}

function base(path) { return path.split("/").pop(); }

function inBox(key) { return up.files.filter(function (f) { return f.box === key; }); }

function kitVideos() { return inBox("video"); }

/* ── where a file goes ────────────────────────────────────────────────── */
function below(rel, folder) {
  var parts = rel.split("/");
  if (parts.length > 1 && parts[0].toLowerCase() === folder.toLowerCase()) parts.shift();
  return parts.join("/");
}

function pathIn(box, rel) {
  var l = up.layout, e = ext(rel);
  if (box === "thumbnail") return l.thumbnail + "." + (e === "jpeg" ? "jpg" : e);
  if (box === "clip") return l.clips + "/" + below(rel, l.clips);
  if (box === "app") return l.app + "/" + below(rel, l.app);
  if (box === "script" && e === "zip") return l.script + "/" + base(rel);
  return base(rel);
}

/* Left by the operating system or by Word, never part of a kit. */
function junk(rel) {
  return /(^|\/)(\.[^/]*|thumbs\.db|desktop\.ini|~\$[^/]*)$/i.test(rel) || /(^|\/)__macosx\//i.test(rel);
}

/* The box a file of a whole folder belongs in; null: none, and it is said. */
function sorted(rel) {
  var name = base(rel), e = ext(name);
  var top = rel.indexOf("/") >= 0 ? rel.split("/")[0].toLowerCase() : "";
  if (top === up.layout.clips) return "clip";
  if (top === up.layout.app) return "app";
  if (top.indexOf("interactive script") === 0) return e === "zip" ? "script" : null;
  if (up.layout.thumbnail_ext.indexOf(e) >= 0 && /thumb/i.test(name)) return "thumbnail";
  if (isVideo(name)) return "video";
  if (e === "docx") return "script";
  if (e === "zip" && /interactive|talk.?track/i.test(name)) return "script";
  if (e === "zip" && /(^|[^a-z])(build|app)([^a-z]|$)/i.test(name)) return "app";
  if (e === "md" && /readme/i.test(name)) return "app";
  return "other";
}

/* A folder chosen or dropped by itself is the kit (or the clips): what
 * counts is what is below it. */
function belowRoot(found) {
  var first = found.length && found[0].rel.split("/")[0];
  var one = found.length && found.every(function (f) {
    return f.rel.indexOf("/") >= 0 && f.rel.split("/")[0] === first;
  });
  if (one) found.forEach(function (f) { f.rel = f.rel.split("/").slice(1).join("/"); });
  return found;
}

function put(found, box) {
  found.forEach(function (f) {
    if (junk(f.rel)) return;
    var to = box || sorted(f.rel);
    if (!to) {
      up.kit.left.push(f.rel + ": the interactive script is one .zip file, not loose files.");
      return;
    }
    if (to === "thumbnail" && (box || !inBox("thumbnail").length)) {
      up.files = up.files.filter(function (x) { return x.box !== "thumbnail"; });
    } else if (to === "thumbnail") {
      to = "other";
    }
    var path = pathIn(to, f.rel);
    if (up.files.some(function (x) { return x.path.toLowerCase() === path.toLowerCase(); })) {
      up.kit.left.push(f.rel + ": there is already a " + path + ".");
      return;
    }
    up.files.push({ box: to, rel: f.rel, path: path, size: f.file.size, file: f.file });
  });
}

function moveTo(f, box) {
  var path = pathIn(box, f.rel);
  up.kit.left = [];
  if (box === "thumbnail" && inBox("thumbnail").length) {
    up.kit.left.push("The kit has a thumbnail already: remove it first.");
    return;
  }
  if (up.files.some(function (x) { return x !== f && x.path.toLowerCase() === path.toLowerCase(); })) {
    up.kit.left.push(f.rel + ": there is already a " + path + ".");
    return;
  }
  f.box = box;
  f.path = path;
}

/* ── the checks ───────────────────────────────────────────────────────── */
/* What stops the upload about one file, or "". */
function wrong(f) {
  var e = ext(f.path);
  if (!f.size) return "Empty file.";
  if (/["*:<>?\\|#%]/.test(f.path)) return 'SharePoint refuses " * : < > ? \\ | # % in a name.';
  if (f.box === "thumbnail") {
    if (up.layout.thumbnail_ext.indexOf(e) < 0) return "A JPG, PNG or WebP picture, please.";
    if (f.size > up.layout.max_thumbnail) return "At most 5 MB.";
  }
  if (f.box === "script" && e !== "docx" && e !== "zip") return "A script is a .docx or a .zip.";
  if (f.box === "clip" && e !== "mp4") return "A clip is an .mp4 file.";
  if (f.box === "video" && !isVideo(f.path)) return "Not a video.";
  return "";
}

function scripts() {
  var s = inBox("script");
  return { zips: s.filter(function (f) { return ext(f.path) === "zip"; }),
           words: s.filter(function (f) { return ext(f.path) === "docx"; }) };
}

function some(names) {
  return names.slice(0, 5).join(", ") + (names.length > 5 ? " and " + (names.length - 5) + " more" : "");
}

/* {blocks, warns, good}: sentences for under the boxes. */
function kitChecks() {
  var blocks = [], warns = [], good = [];
  var s = scripts(), clips = inBox("clip"), app = inBox("app");
  if (up.files.some(wrong)) blocks.push("Fix or remove the files marked in red.");
  if (s.zips.length > 1) blocks.push("Only one interactive script (.zip).");
  if (kitVideos().length > 1 && !previewChoice()) blocks.push("Choose the preview video.");

  var needs = up.kit.needs;
  if (!s.zips.length && !s.words.length) {
    warns.push("No script: the kit will have no Presenter view.");
  } else if (needs && needs.unreadable) {
    warns.push("The Hub cannot read this script, so the kit may have no Presenter view.");
  } else if (needs) {
    if (needs.skipped) {
      warns.push("The .zip holds no talk track the Hub can show: Presenter view will use the Word script.");
    }
    var missing = missingClips(needs, clips.concat(kitVideos()).map(function (f) { return f.path; }));
    if (missing.length) {
      warns.push("The script plays " + needs.clips.length + " clips; " + missing.length
        + " not here: " + some(missing.map(base)) + ".");
    } else if (needs.clips.length) {
      good.push("Presenter view: all " + needs.clips.length + " clips the script plays are here.");
    } else {
      warns.push("The script links no clips.");
    }
  } else if (!clips.length) {
    warns.push("A script but no clips.");
  }
  if (s.zips.some(function (f) { return f.size > up.layout.max_script_zip; })
      || s.words.some(function (f) { return f.size > up.layout.max_script_word; })) {
    warns.push("The Hub reads an interactive script up to " + size(up.layout.max_script_zip)
      + " and a Word script up to " + size(up.layout.max_script_word)
      + ": Presenter view will not open a larger one.");
  }
  if (s.words.length > 1) warns.push("Two or more Word scripts: Presenter view uses one of them.");

  var seen = {}, twice = {};
  clips.forEach(function (f) {
    var n = base(f.path).toLowerCase();
    if (seen[n]) twice[base(f.path)] = true;
    seen[n] = true;
  });
  twice = Object.keys(twice);
  if (twice.length) {
    warns.push("The same clip name in two sub-folders: " + some(twice)
      + ". Presenter view may play the wrong one.");
  }
  var build = app.some(function (f) { return ext(f.path) === "zip"; });
  var readme = app.some(function (f) { return /readme/i.test(base(f.path)); });
  if (build && !readme) warns.push("An app build without its README.");
  if (readme && !build) warns.push("A README without the app build.");
  up.files.filter(function (f) { return f.size > BIG; }).forEach(function (f) {
    warns.push(base(f.path) + " is " + size(f.size) + ": keep this page open until it is in. If it "
      + "stops, Continue sends that file again from its start; the others are kept.");
  });
  if (!up.kit.launch.trim()) {
    warns.push("No launch link: the kit has no Launch button until one is added (step 2, or the "
      + "kit's Manage tab).");
  }
  return { blocks: blocks, warns: warns, good: good };
}

/* Read the script again only when it changed; `done` redraws the checks. */
function readScript(done) {
  var s = scripts();
  var zip = s.zips[0], word = s.words[0];
  var key = [zip, word].map(function (f) {
    return f ? f.path + "|" + f.size + "|" + f.file.lastModified : ""; }).join("#");
  if (key === up.kit.needsFor) return;
  var kit = up.kit;
  kit.needsFor = key;
  kit.needs = null;
  if (!zip && !word) return;
  scriptNeeds(zip && zip.size <= up.layout.max_script_zip ? zip.file : null, word && word.file)
    .then(function (needs) {
      if (kit.needsFor !== key) return;
      kit.needs = needs;
      done();
    }, function () { /* a check that cannot be made says nothing */ });
}

function drawChecks(host, checks) {
  host.innerHTML = "";
  [["blocks", "block"], ["warns", "warn"], ["good", "ok"]].forEach(function (k) {
    checks[k[0]].forEach(function (t) {
      host.appendChild(el("p", "hub-kitup__msg hub-kitup__msg--" + k[1], t));
    });
  });
}

/* ── step 2: launch link and demos ────────────────────────────────────── */
/* What is wrong with the launch link as typed, or "" (none is fine). */
function launchProblem() {
  var v = up.kit.launch.trim();
  if (!v) return "";
  if (/\s/.test(v)) return "The launch link cannot contain spaces.";
  try {
    if (new URL(v).protocol === "https:") return "";
  } catch (e) { /* not an address at all */ }
  return "The launch link must be an https:// address.";
}

function kitDetails(onChange) {
  var box = el("div", "hub-kitup__details");
  box.appendChild(el("p", "hub-kitup__locked", "PTC Only, always: PTC staff see an XDK, partners "
    + "never do, and it is not customer facing."));
  var row = el("label", "hub-up__field");
  row.appendChild(el("span", "hub-up__label", "Launch link"));
  var input = el("input");
  input.type = "url";
  input.autocomplete = "off";
  input.placeholder = "https://…";
  input.value = up.kit.launch;
  row.appendChild(input);
  row.appendChild(el("span", "hub-up__help", "Optional: the address the kit's Launch button "
    + "opens. Kept on this site only: staging and production each have their own."));
  var bad = el("span", "hub-up__err", launchProblem());
  row.appendChild(bad);
  input.addEventListener("input", function () {
    up.kit.launch = input.value;
    bad.textContent = launchProblem();
    onChange();
  });
  box.appendChild(row);
  var demos = el("div", "hub-up__field");
  demos.appendChild(el("span", "hub-up__label", "Enablement for these demos"));
  demos.appendChild(demoPicker(up.kit.demos, up.layout.max_demos));
  demos.appendChild(el("span", "hub-up__help", "Optional: the LDKs, VDKs or videos this kit is "
    + "for. Their pages show it."));
  box.appendChild(demos);
  return box;
}

/* ── step 3: the boxes ────────────────────────────────────────────────── */
function chooser(label, opts, take) {
  var input = el("input");
  input.type = "file";
  input.hidden = true;
  input.multiple = !opts.one;
  if (opts.accept) input.accept = opts.accept;
  if (opts.folder) input.webkitdirectory = true;
  var b = button(label);
  b.addEventListener("click", function () { input.click(); });
  input.addEventListener("change", function () {
    var found = Array.prototype.map.call(input.files, function (f) {
      return { rel: (opts.folder && f.webkitRelativePath) || f.name, file: f };
    });
    take(opts.folder ? belowRoot(found) : found);
  });
  var span = el("span");
  span.appendChild(input);
  span.appendChild(b);
  return span;
}

function droppable(node, take) {
  node.addEventListener("dragover", function (e) {
    e.preventDefault();
    e.stopPropagation();
    node.classList.add("over");
  });
  node.addEventListener("dragleave", function (e) {
    if (!node.contains(e.relatedTarget)) node.classList.remove("over");
  });
  node.addEventListener("drop", function (e) {
    e.preventDefault();
    e.stopPropagation();
    node.classList.remove("over");
    walkDrop(e.dataTransfer.items, function (files) {
      take(belowRoot(files.map(function (f) { return { rel: f.hubPath || f.name, file: f }; })));
    });
  });
}

function whereTo(key) {
  var l = up.layout;
  return { thumbnail: "top of the folder", script: ".docx at the top · .zip in " + l.script + "/",
           video: "top of the folder", clip: l.clips + "/", app: l.app + "/",
           other: "top of the folder" }[key];
}

function fileRow(f, redraw) {
  var row = el("div", "hub-kitup__file");
  var name = el("span", "hub-up__path", f.box === "clip" || f.box === "app"
    ? f.path.split("/").slice(1).join("/") : base(f.rel));
  name.title = f.path;
  row.appendChild(name);
  row.appendChild(el("span", "hub-up__muted", size(f.size)));
  var move = el("select", "hub-kitup__move");
  move.setAttribute("aria-label", "Move " + base(f.rel) + " to");
  BOXES.forEach(function (b) { move.appendChild(new Option(b.title, b.key)); });
  move.value = f.box;
  move.addEventListener("change", function () { moveTo(f, move.value); redraw(); });
  row.appendChild(move);
  var x = el("button", "hub-kitup__x", "×");
  x.type = "button";
  x.setAttribute("aria-label", "Remove " + base(f.rel));
  x.addEventListener("click", function () {
    up.files.splice(up.files.indexOf(f), 1);
    up.kit.left = [];
    redraw();
  });
  row.appendChild(x);
  var bad = wrong(f);
  if (bad) {
    row.classList.add("bad");
    row.appendChild(el("span", "hub-up__err hub-kitup__why", bad));
  }
  return row;
}

function drawBox(b, take, redraw) {
  var card = el("section", "hub-kitup__box");
  card.dataset.box = b.key;
  var head = el("div", "hub-kitup__head");
  head.appendChild(el("b", null, b.title));
  head.appendChild(el("span", "hub-kitup__dest", whereTo(b.key)));
  card.appendChild(head);
  card.appendChild(el("p", "hub-up__help", b.help));
  var mine = inBox(b.key);
  var many = mine.length > 6;
  var list = el("div", "hub-kitup__files");
  mine.forEach(function (f) { list.appendChild(fileRow(f, redraw)); });
  if (many) {
    // 24 clips are one line until asked for; one that is wrong opens them.
    var more = el("details", "hub-kitup__many");
    more.open = up.kit["open_" + b.key] || mine.some(wrong);
    more.addEventListener("toggle", function () { up.kit["open_" + b.key] = more.open; });
    more.appendChild(el("summary", null, mine.length + " files · "
      + size(mine.reduce(function (s, f) { return s + f.size; }, 0))));
    more.appendChild(list);
    card.appendChild(more);
  } else if (mine.length) {
    card.appendChild(list);
  }
  if (b.key === "video" && mine.length > 1) card.appendChild(previewPick(mine, redraw));
  var picks = el("div", "hub-up__picks");
  var into = function (found) { take(found, b.key); };
  picks.appendChild(chooser(b.one ? "Choose a picture" : "Choose files",
                            { one: b.one, accept: b.accept }, into));
  if (b.folders) picks.appendChild(chooser("Choose a folder", { folder: true }, into));
  picks.appendChild(el("span", "hub-up__muted", "or drop here"));
  card.appendChild(picks);
  droppable(card, into);
  return card;
}

function previewPick(videos, redraw) {
  var pick = el("div", "hub-up__preview");
  var label = el("span", "hub-up__label", "Preview video");
  label.appendChild(el("i", "hub-up__req", " *"));
  pick.appendChild(label);
  videos.forEach(function (v) {
    var row = el("label", "hub-up__radio");
    var radio = el("input");
    radio.type = "radio";
    radio.name = "hubUpPreview";
    radio.checked = up.preview === v.path;
    radio.addEventListener("change", function () { up.preview = v.path; redraw(); });
    row.appendChild(radio);
    row.appendChild(document.createTextNode(" " + v.path));
    pick.appendChild(row);
  });
  return pick;
}

function kitFilesStep(box, nav) {
  var host = el("div", "hub-kitup");
  box.appendChild(host);
  var checks, next;
  var redraw = function () {
    if (!host.isConnected && host.childNodes.length) return;
    host.innerHTML = "";
    var whole = el("div", "hub-up__drop hub-kitup__whole");
    whole.appendChild(el("b", null, "Have the kit in one folder already?"));
    whole.appendChild(el("span", "hub-up__help", "Drop it here, or choose it: its files are "
      + "sorted into the boxes below. Move any that landed in the wrong one."));
    whole.appendChild(chooser("Choose the kit's folder", { folder: true }, take));
    droppable(whole, take);
    host.appendChild(whole);
    up.kit.left.slice(0, 6).forEach(function (t) {
      host.appendChild(el("p", "hub-kitup__msg hub-kitup__msg--warn", "Left out — " + t));
    });
    if (up.kit.left.length > 6) {
      host.appendChild(el("p", "hub-kitup__msg hub-kitup__msg--warn",
        "Left out — " + (up.kit.left.length - 6) + " more."));
    }
    var grid = el("div", "hub-kitup__boxes");
    BOXES.forEach(function (b) { grid.appendChild(drawBox(b, take, redraw)); });
    host.appendChild(grid);
    checks = el("div", "hub-kitup__checks");
    checks.setAttribute("aria-live", "polite");
    host.appendChild(checks);
    var bar = el("div", "hub-up__bar");
    var back = button("Back");
    back.addEventListener("click", nav.back);
    next = button("Next: check and upload", true);
    next.addEventListener("click", nav.next);
    bar.appendChild(back);
    bar.appendChild(next);
    bar.appendChild(el("span", "hub-up__muted", up.files.length + " file"
      + (up.files.length === 1 ? "" : "s") + " · "
      + size(up.files.reduce(function (s, f) { return s + f.size; }, 0))));
    host.appendChild(bar);
    check();
    readScript(check);
  };
  var check = function () {
    var c = kitChecks();
    drawChecks(checks, up.files.length ? c : { blocks: [], warns: [], good: [] });
    next.disabled = !up.files.length || c.blocks.length > 0;
  };
  function take(found, key) {
    up.kit.left = [];
    put(found, key);
    redraw();
  }
  redraw();
}

/* ── step 4: the folder it will be ────────────────────────────────────── */
function kitSummary(box) {
  var tree = el("div", "hub-kitup__tree");
  tree.appendChild(el("b", null, up.target.library + " / " + (up.values.title || "").trim()));
  var line = function (text, note, deep) {
    var row = el("div", deep ? "hub-kitup__in" : null, text);
    if (note) row.appendChild(el("i", null, note));
    tree.appendChild(row);
  };
  up.files.filter(function (f) { return f.path.indexOf("/") < 0; }).forEach(function (f) {
    line(f.path, f.box === "thumbnail" ? "thumbnail" : f.path === previewChoice() ? "preview video" : "");
  });
  var l = up.layout;
  [[l.clips, "not listed: Presenter view plays them"], [l.script, "not listed: Presenter view uses it"],
   [l.app, "listed under App"]].forEach(function (d) {
    var inside = up.files.filter(function (f) { return f.path.indexOf(d[0] + "/") === 0; });
    if (!inside.length) return;
    line(d[0] + "/", inside.length + " file" + (inside.length === 1 ? "" : "s") + " · " + d[1]);
    if (d[0] !== l.clips) inside.forEach(function (f) { line(f.path.slice(d[0].length + 1), "", true); });
  });
  box.appendChild(tree);
  var checks = el("div", "hub-kitup__checks");
  drawChecks(checks, kitChecks());
  box.appendChild(checks);
}

/* What the kit adds to the request, and its files in the order they go. */
function kitRequest() {
  up.files.sort(function (a, b) { return SEND_ORDER.indexOf(a.box) - SEND_ORDER.indexOf(b.box); });
  var picture = inBox("thumbnail")[0];
  return { thumbnail: picture ? picture.path : null, launch_url: up.kit.launch.trim() || null,
           for_demos: up.kit.demos.map(function (d) { return d.asset_id; }) };
}

/* ── on staging ───────────────────────────────────────────────────────── */
/* Kits belong on the live site; staging is for trying things out. The person
 * may go on (Liwei, 2026-12-30). */
function warnStaging(opener, goOn) {
  var backdrop = el("div", "hub-kitup__backdrop");
  var box = el("div", "hub-kitup__dialog");
  var title = el("h3", "hub-up__h", "This is the staging site");
  title.id = "hubKitStaging";
  box.appendChild(title);
  box.appendChild(el("p", null, "It is for testing. An XDK created here is written to the real "
    + "Demo Catalog in SharePoint, but its launch link and linked demos stay on staging and have "
    + "to be entered again on the live site."));
  box.appendChild(el("p", null, "To add a kit people will use, create it on the live Technical "
    + "Marketing Hub."));
  var bar = el("div", "hub-up__bar");
  var stay = button("Cancel", true);
  var on = button("Continue on staging");
  bar.appendChild(stay);
  bar.appendChild(on);
  box.appendChild(bar);
  backdrop.appendChild(box);
  document.body.appendChild(backdrop);
  var close = function () { modal.close(); backdrop.remove(); };
  var modal = dialog(box, { labelledBy: title.id, onEscape: close, initialFocus: stay }).open(opener);
  stay.addEventListener("click", close);
  on.addEventListener("click", function () { close(); goOn(); });
  backdrop.addEventListener("click", function (e) { if (e.target === backdrop) close(); });
}

export { isKitUpload, kitChecks, kitDetails, kitFilesStep, kitRequest, kitSummary, kitVideos,
         launchProblem, newKit, warnStaging };
