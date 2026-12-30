# Uploading an XDK: design draft (2026-12-30)

Status: **draft for discussion, nothing built.** Written while waiting for Christian's review of the test kit
and Spectrum's material for the other five XDP kits. Mockup: `docs/xdk-upload-mockup-2026-12-30.html`
(static page, open it in a browser). Background: `docs/enablement-kit-design-2026-12-18.md` sections 15–17.

## 1. Where we start

The upload page ("Create New Demo", `#/upload`, `static/js/hub/upload.js`) is a four-step wizard:

1. **Where**: platform (SharePoint), library (Demo Catalog or Demo Video), kind (LDK, VDK, Video).
2. **Details**: the library's metadata (`upload_targets.py`: title, description, products, segment,
   customer facing, narrated audio, publish date, product version, language, owned by) and "PTC Only".
3. **Files**: one drop zone; files or whole folders, sub-folders kept. With two or more videos the person
   picks the preview video (PreviewVideo column).
4. **Check and upload**: a summary, then each file goes from the browser straight to SharePoint in chunks;
   an interrupted upload can be continued from "My uploads". The Hub writes the metadata and the demo is
   published, no review.

What it cannot do for an XDK today:
- no XDK kind (Demo Type "Experiential Demo Kit");
- nothing tells the PM where each part of a kit goes, and nothing checks it;
- no thumbnail choice at upload: HubThumbnail is ticked in SharePoint by hand (as for the test kit) or a
  picture is chosen later on the Details card;
- no launch link or linked demos: those are typed into the kit's Manage tab afterwards, per environment.

Workaround today: upload as an LDK, then Edit → Demo type.

## 2. The rules the form must follow (agreed 2026-12-22, design doc section 15)

| Part | Goes to | Kit page |
|---|---|---|
| Word script (.docx), if any | top of the folder | Documents |
| Interactive script (the generator's .zip) | `Interactive script (HTML)/` | hidden; Presenter view is drawn from it |
| Videos (.mp4) | top of the folder | Videos |
| All the script's clips | `clips/` | hidden; Presenter view plays them |
| App build (.zip) and its setup README (.md) | `app/`, always | App (closed) |
| Other documents, other zips | top of the folder | Documents |
| Thumbnail | chosen in the form | the kit's picture, not listed |

No full package (section 17): the form must not offer or suggest one.

## 3. Proposal

Same wizard, same upload machinery. What changes is step 3 for an XDK, plus a few fields in step 2.

### Step 1 · Where
- Demo Catalog gets a third kind: **Experiential Demo Kit (XDK)** (`KindSpec("xdk", ..., "Experiential Demo Kit")`).
- Offered only to people who can see XDKs: while the Admin switch `show_xdks` is off, administrators only,
  the same rule as the kit pages. Otherwise a PM could create a kit nobody but admins can open.

### Step 2 · Details
Same fields as a kit, with these differences:

| Field | For an XDK |
|---|---|
| PTC Only | **always on, locked**: an XDK is PTC staff only |
| Customer facing | not asked; written as No |
| Narrated audio | not asked (open question A) |
| Launch link (https) | **new, optional**: the XDP Hub link the Launch button opens |
| Linked demos | **new, optional**: the LDK/VDK demos this kit is for (search by name) |

Launch link and linked demos are not SharePoint columns: they live in `owned/xdks.json` on each
environment (section 10). Written at upload, they land only on the environment the upload was made from
(open question B).

### Step 3 · Files: one box per part
Instead of one drop zone, the XDK form shows one box per part. Each box says where its files go and
takes only what belongs there; the PM never types a folder name.

| Box | Takes | Required | Goes to |
|---|---|---|---|
| Thumbnail | one image (.jpg, .png, .webp) | yes (open question C) | top, ticked HubThumbnail |
| Script | a Word script (.docx) and/or the interactive script (.zip) | at least one | .docx at the top, .zip in `Interactive script (HTML)/` |
| Videos | .mp4 (any video type) | no | top; pick the preview video when there are two or more |
| Clips | a folder or many .mp4 | if there is a script | `clips/` (a dropped folder's own sub-folders are flattened: open question D) |
| App | the build (.zip) and its README (.md) | no | `app/` |
| Other documents | anything else | no | top |

A **"drop a whole folder" shortcut** stays: the form sorts the files into the boxes by the rules in
section 2 (`clips/` → Clips, `app/` → App, `Interactive script (HTML)/` → Script, images named
"thumbnail" → Thumbnail, .mp4 at the top → Videos, the rest → Other documents) and shows the result,
so the PM can move anything that landed in the wrong box.

### Checks
Live, in the browser, before anything is sent:

| Check | Blocks the upload | Only warns |
|---|---|---|
| No thumbnail | ✓ (if C = required) | |
| No script at all | | ✓ "Presenter view will not be offered" |
| A script but no clips | | ✓ |
| Clips that are not .mp4 | ✓ | |
| Interactive script not a .zip | ✓ | |
| App build without its README, or the reverse | | ✓ |
| A file over 2 GB | | ✓ "will take long; the upload can be continued if it stops" |
| No launch link | | ✓ "no Launch button until one is added in Manage" |

After the upload, on the "done" screen, the server opens the kit's presenter view once (the same code
as the page, `presenter_html` / `presenter_view`) and reports: "Presenter view: 24 of 24 clips found",
or the clip names the script needs and the upload did not have. Not counted as a view.

### Step 4 · Check and upload
The summary shows the kit **as a folder tree**, as it will be in SharePoint, and the kit page groups it
will produce (Documents, Videos, App; hidden: clips, interactive script). Upload as today.

## 4. Open questions

A. **Narrated audio**: drop it for XDKs, or keep it for the videos? (Clips have no audio.)
B. **Launch link per environment**: an upload on staging writes the link to staging only. Options:
   (1) ask in the form and say clearly it must be added again on production; (2) do not ask at upload,
   keep Manage as the only place; (3) move the link into a SharePoint column so both environments read it
   (needs a new Demo Catalog column, which only a site owner can add).
C. **Thumbnail required?** Liwei: "the PMs choose the thumbnail when they upload". Required means every
   XDK has a picture from day one; optional leaves the Hub's usual picture for a kit without one, and a
   picture can still be chosen later on the kit's Details card (A1).
D. **Clips in sub-folders** (Market/1.1.mp4 in the generator's own layout): flatten into `clips/`
   (names must then be unique), or keep the sub-folders? The interactive script names clips by file
   (`Market_1.1`), so flat works for Bobcat.
E. **Large app builds** (Bobcat 6 GB): upload through the form, or keep builds elsewhere and link them
   (meeting question 2)? Upload sessions allow it, but a 6 GB browser upload has **never been tested**.
F. **Adding to an existing kit**: uploads only ever create a new folder (upload_targets rule). A new app
   build or a corrected script would need an "add or replace files in my kit" path, which the Hub does not
   have for any kit today. In scope, or SharePoint by hand?
G. **Who may upload an XDK**: anyone with Upload, or a smaller group (the XDP team, Spectrum, PMs)?
H. **Word from HTML** (later): when a kit has only the interactive script, should the upload make the Word
   script? Parked by Liwei 2026-12-22.

## 5. Rough size of the work (if agreed as proposed)

- Backend: the XDK kind and its field rules in `upload_targets.py`; a layout check in `clean_files` for the
  xdk kind (paths and extensions, mirroring the browser's checks); launch link and linked demos written to
  `owned/xdks.json` through `services/xdk.py` (if B = 1); thumbnail ticked after upload (`HubThumbnail`,
  as `mark_preview` does for the preview video); the post-upload presenter check.
- Front end: step 3's boxes and the folder sorter, the checks, the tree summary (`upload.js`).
- Tests: the layout rules, the switch gating the kind, PTC Only forced, the thumbnail tick, the presenter
  check, with Graph mocked as in `tests/test_uploads.py`.
- Not measured: how long a 6 GB upload takes, or whether it survives the company proxy.
