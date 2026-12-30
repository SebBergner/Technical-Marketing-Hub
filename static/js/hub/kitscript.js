/* What an XDK's script needs, read in the browser before anything is sent
 * (2026-12-30).
 *
 * The presenter view plays the clips a kit's script names. Checking them
 * after the upload would tell a PM about a missing clip only once a 6 GB app
 * build is in; the script is right here, so it is read here. The rules are
 * the server's (services/presenter_html.py, presenter_view.py): the
 * interactive script is a zip with a page whose JSON block (id="data") names
 * clips/<file>.mp4; the Word script's links name them by path. A .docx is a
 * zip too, so one small reader does both. Only a check: the server reads the
 * script again when the kit's page is opened. */

var MAX_ENTRY = 40 * 1024 * 1024;

function bytes(blob) {
  return blob.arrayBuffer().then(function (b) { return new DataView(b); });
}

function text(view, from, length) {
  return new TextDecoder("utf-8").decode(new Uint8Array(view.buffer, view.byteOffset + from, length));
}

/* The zip's entries: [{name, method, packed, size, at}]. */
function entries(file) {
  var tail = Math.min(file.size, 65557);
  return bytes(file.slice(file.size - tail)).then(function (v) {
    var end = -1;
    for (var i = v.byteLength - 22; i >= 0; i--) {
      if (v.getUint32(i, true) === 0x06054b50) { end = i; break; }
    }
    if (end < 0) throw new Error("not a zip");
    var size = v.getUint32(end + 12, true), at = v.getUint32(end + 16, true);
    return bytes(file.slice(at, at + size));
  }).then(function (v) {
    var out = [], p = 0;
    while (p + 46 <= v.byteLength && v.getUint32(p, true) === 0x02014b50) {
      var nameLen = v.getUint16(p + 28, true);
      out.push({ method: v.getUint16(p + 10, true), packed: v.getUint32(p + 20, true),
                 size: v.getUint32(p + 24, true), at: v.getUint32(p + 42, true),
                 name: text(v, p + 46, nameLen) });
      p += 46 + nameLen + v.getUint16(p + 30, true) + v.getUint16(p + 32, true);
    }
    return out;
  });
}

function readEntry(file, e) {
  if (e.size > MAX_ENTRY) return Promise.reject(new Error(e.name + " is too large to read"));
  return bytes(file.slice(e.at, e.at + 30)).then(function (h) {
    var from = e.at + 30 + h.getUint16(26, true) + h.getUint16(28, true);
    var blob = file.slice(from, from + e.packed);
    if (e.method === 0) return blob.text();
    if (e.method !== 8) throw new Error("unknown compression");
    return new Response(blob.stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
  });
}

function list(v) { return Array.isArray(v) ? v : []; }

/* The clips an interactive script names: file names without a folder, or
 * null when the zip holds no page the Hub can draw. */
function interactiveClips(file) {
  return entries(file).then(function (all) {
    var pages = all.filter(function (e) {
      return /\.html?$/i.test(e.name) && e.name.toLowerCase().indexOf("__macosx/") < 0;
    }).sort(function (a, b) {
      return a.name.split("/").length - b.name.split("/").length || (a.name < b.name ? -1 : 1);
    });
    var next = function (i) {
      if (i >= pages.length) return null;
      return readEntry(file, pages[i]).then(function (page) {
        var m = /<script\b[^>]*\bid\s*=\s*["']data["'][^>]*>([\s\S]*?)<\/script\s*>/i.exec(page);
        var data = null;
        try { data = m && JSON.parse(m[1]); } catch (e) { data = null; }
        var ok = data && Array.isArray(data.sections) && data.sections.length
          && data.sections.every(function (s) { return s && Array.isArray(s.tiles); });
        if (!ok) return next(i + 1);
        var names = {};
        data.sections.forEach(function (s) {
          s.tiles.forEach(function (t) {
            list(t && t.clips).forEach(function (c) {
              if (c && c.file) names["clips/" + c.file + ".mp4"] = true;
            });
          });
        });
        return Object.keys(names);
      });
    };
    return next(0);
  });
}

/* The clips a Word script links, by path in the kit. A link to a clip by its
 * page in the Hub is followed too, whichever kit it names. */
function wordClips(file) {
  return entries(file).then(function (all) {
    var rels = all.filter(function (e) { return e.name === "word/_rels/document.xml.rels"; })[0];
    if (!rels) return [];
    return readEntry(file, rels).then(function (xml) {
      var names = {};
      var doc = new DOMParser().parseFromString(xml, "application/xml");
      Array.prototype.forEach.call(doc.getElementsByTagName("Relationship"), function (r) {
        if (!/\/hyperlink$/.test(r.getAttribute("Type") || "")) return;
        var target = r.getAttribute("Target") || "";
        var hub = /#\/asset\/[^/?]+\/file\?(?:.*&)?path=([^&]+)/.exec(target);
        var path = hub ? hub[1] : target;
        if (!hub && (/^[a-z][a-z0-9+.-]*:/i.test(path) || /^[/#]/.test(path))) return;
        try { path = decodeURIComponent(path.split(/[?#]/)[0]); } catch (e) { return; }
        path = path.replace(/^(\.?\/)+/, "");
        if (/\.mp4$/i.test(path)) names[path] = true;
      });
      return Object.keys(names);
    });
  });
}

/* {kind: "html"|"word", clips: [paths]} for the script the presenter view
 * would use; `unreadable` when the interactive one holds no talk track and
 * there is no Word file; null when this browser cannot read a zip. */
function scriptNeeds(zip, word) {
  if (typeof DecompressionStream === "undefined") return Promise.resolve(null);
  var fromWord = function (skipped) {
    if (!word) return { unreadable: true, clips: [] };
    return wordClips(word).then(function (clips) {
      return { kind: "word", clips: clips, skipped: skipped };
    }, function () { return { unreadable: true, clips: [], word: true }; });
  };
  if (!zip) return Promise.resolve(fromWord(false));
  return interactiveClips(zip).catch(function () { return null; }).then(function (clips) {
    return clips ? { kind: "html", clips: clips } : fromWord(true);
  });
}

/* Which of them the kit has not got. `paths`: the kit's videos, by path in
 * it. The interactive script also finds a clip by its name in any folder. */
function missingClips(needs, paths) {
  var have = {}, names = {};
  paths.forEach(function (p) {
    have[p.toLowerCase()] = true;
    names[p.split("/").pop().toLowerCase()] = true;
  });
  return needs.clips.filter(function (p) {
    var low = p.toLowerCase();
    return !have[low] && !(needs.kind === "html" && names[low.split("/").pop()]);
  });
}

export { missingClips, scriptNeeds };
