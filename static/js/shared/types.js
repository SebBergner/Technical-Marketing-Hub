/* The catalogue's asset types, named once (2026-12-18).
 *
 * Until now each page kept its own copy of "ldk -> LDK", twelve of them,
 * and adding a type meant finding every one. The backend's list is
 * `AssetType` in backend/models.py; a value here that the backend does not
 * send is harmless, a value the backend sends that is missing here falls
 * back to the video entry (as cards always did).
 *
 * Fields:
 *   icon     the sprite id on chips and cards
 *   one      the short singular: the card chip, Admin lists, playlists
 *   plural   the short plural: Advanced Search's type select, the Dashboard
 *   long     the detail page's "Asset type" fact
 *   nav      the sidebar's label for it (index.html), when it has one
 *   word     the Home page's sentence words [one, many]
 *
 * Colours stay in CSS (`.hub-type--<value>`, static/css/hub.css). */

var TYPES = [
  { value: "video", icon: "i-video", one: "Video", plural: "Videos", long: "Video",
    nav: "Videos", word: ["video", "videos"] },
  { value: "ldk", icon: "i-box", one: "LDK", plural: "LDKs", long: "Live Demo Kit (LDK)",
    nav: "LDKs", word: ["LDK", "LDKs"] },
  { value: "vdk", icon: "i-monitor", one: "VDK", plural: "VDKs", long: "Video Demo Kit (VDK)",
    nav: "VDKs", word: ["VDK", "VDKs"] },
  { value: "cad_model", icon: "i-layers", one: "CAD Dataset", plural: "CAD Datasets",
    long: "CAD Dataset", nav: "CAD Dataset", word: ["CAD dataset", "CAD datasets"] },
  { value: "vm", icon: "i-monitor", one: "Virtual Machine", plural: "Virtual Machines",
    long: "Virtual Machine", nav: "Virtual Machines", word: ["virtual machine", "virtual machines"] },
  // PTC staff only, behind an Admin switch (backend/services/enablement_kits.py,
  // 2026-12-18): the server sends kits only to whoever may see them, so
  // nothing here needs to hide them.
  { value: "enablement_kit", icon: "i-users", one: "Enablement Kit", plural: "Enablement Kits",
    long: "Enablement Kit (PTC staff only)", nav: "Enablement Kits",
    word: ["Enablement Kit", "Enablement Kits"] }
];

//: The order the Home page and the Dashboard list types in.
var TYPE_ORDER = TYPES.map(function (t) { return t.value; });

function mapOf(pick) {
  var out = {};
  TYPES.forEach(function (t) { out[t.value] = pick(t); });
  return out;
}

//: value -> [icon, short label], the card chip.
var TYPE_CHIP = mapOf(function (t) { return [t.icon, t.one]; });
//: value -> short singular.
var TYPE_WORD = mapOf(function (t) { return t.one; });
//: value -> short plural.
var TYPE_LABELS = mapOf(function (t) { return t.plural; });
//: value -> long name.
var TYPE_LONG = mapOf(function (t) { return t.long; });
//: value -> [one, many] for sentences.
var TYPE_SENTENCE = mapOf(function (t) { return t.word; });
//: value -> its colour class.
var TYPE_CLASS = mapOf(function (t) { return "hub-type--" + t.value; });
//: sidebar label -> value.
var NAV_TYPE = {};
TYPES.forEach(function (t) { if (t.nav) NAV_TYPE[t.nav] = t.value; });

export {
  TYPES, TYPE_ORDER, TYPE_CHIP, TYPE_WORD, TYPE_LABELS, TYPE_LONG, TYPE_SENTENCE,
  TYPE_CLASS, NAV_TYPE
};
