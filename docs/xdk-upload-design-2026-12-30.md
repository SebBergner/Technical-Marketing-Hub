# Uploading an XDK: design (2026-12-30)

Status: **built on 2026-12-30, local only: not pushed, never run against SharePoint.** What was built, and where it differs from
the proposal, is section 7; it wins over sections 3 to 5, which are kept as they were proposed. Decisions: section 6.
Mockup: `docs/xdk-upload-mockup-2026-12-30.html`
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

## 3. Proposal (as first written; see sections 6 and 7 for what holds)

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

## 6. Decisions (Liwei, 2026-12-30)

| | Question | Decision |
|---|---|---|
| A | Narrated audio | **Not asked** for an XDK. |
| B | Launch link per environment | **Kept per environment.** Users should not create content on staging: when someone on **staging** picks the XDK kind, the form shows a **warning box** first. |
| C | Thumbnail required? | **Optional.** |
| D | Clips in sub-folders | **Keep the structure** the PM uploads under `clips/` (no flattening). |
| E | Large app builds | **Upload through the form** for now; test it, and change the approach only if it fails. |
| F | Changing an existing kit | **An XDK is edited on its Details card like an LDK or VDK** ("Detail Edit"). |
| G | Who may upload an XDK | Team Member, GXC and Administrators; **revised the same day: Team Member and Administrators only** (see below). |
| H | Word from HTML | Only if the work is small. **Measured as about two days: not done**; PMs upload both scripts themselves unless Spectrum asks for it. |

Notes on the decisions, from the code (2026-12-30):

- **D needs a code change beyond the form.** Presenter view matches a clip by `clips/<file>.mp4`, or else by
  the bare file name anywhere in the kit (`presenter_html._Drawer.clip_file`), so `clips/Market/Market_1.1.mp4`
  is still found. Two clips with the same file name in different sub-folders would match the first one only;
  the upload check should warn about duplicate clip names.
- **F already exists in part.** The Details card's Edit works for XDKs since 2026-12-18
  (`metadata_edit.target_key` accepts `xdk`; `edit.js` and `detail.js` offer it): title is fixed, every
  other kit field, Demo type, owner and the picture (B5) can be changed. Launch link and linked demos are in
  the Manage tab. What Edit does **not** do for any kit is add, replace or remove **files**: see question 2 below.
- **G**: the upload page today needs "Create new demo" (`Perm.UPLOAD`). Limiting the XDK kind to three
  groups means a new permission, given once to those groups by name the way `INTRODUCED_FOR` gave
  Maintain content to "Team Member". Production's groups are named "Team Member" and "GXC" (point 4 below).
- **B**: staging is recognised by the deployment's `custom_domain` setting (`dev-tmh.ptcxc.com`), a slot
  setting, so the same code shows the box on staging only.

**H, measured 2026-12-30.** The Word talk track Bobcat came with has a title, a table of contents,
Heading 1/2 sections, 29 tables, 112 hyperlinks to `clips/` and 33 pictures (read from the .docx). Making
one from the interactive script's data means:
1. a new runtime dependency, python-docx (installed locally, not in `requirements.txt`);
2. drawing that layout: headings, a TOC field, one table per tile, pictures from the zip, and hyperlinks,
   which python-docx has no API for (raw XML);
3. a server step after the upload: read the zip back from SharePoint, build the .docx, upload it into the
   kit folder, a new write path with its own failure cases;
4. tests, and a side-by-side look against the original Word file.

Estimate: about two working days, most of it in 2 and 3. **Not small, so not now** (Liwei's rule). **Decided (Liwei, 2026-12-30): not done.** PMs upload the interactive script and the
Word script themselves; the Hub makes no Word file unless Spectrum finds it necessary. Cheaper
alternative to ask first: the Word file was made from the same page by its authors; if their generator can
export Word too, PMs upload both and the Hub needs nothing.

**Confirmed by Liwei, 2026-12-30 (second round):**
1. The staging box **warns only**: the person can confirm and carry on (useful for testing). XDK kind only.
2. F: **no file editing** in the Hub. Files of an existing kit are changed in SharePoint; the next sync
   shows them. Edit stays as it is.
3. While "Show XDKs" is off, **the people allowed to upload XDKs see XDKs too** (with the Preview mark),
   besides administrators.
4. G revised: **GXC does not upload.** Uploading an XDK stays with the people who have "Create new demo"
   (on production: Administrators and Team Member), so no new permission is needed. GXC sees XDKs
   **only once "Show XDKs" is switched on**, like every PTC employee; nothing special for GXC.

The questions as they were asked:

**Still to confirm before building:**
1. The staging warning: a box the person can dismiss and carry on (for testing), or one that stops the
   XDK upload on staging altogether? Only for the XDK kind, or for every kind?
2. F: files. Should an XDK's Edit also **add, replace or remove files** (a new app build, a corrected
   script)? No kit can do that in the Hub today; it is a new feature, with SharePoint writes to existing
   folders, which upload_targets' rules forbid at present ("existing content is never modified or deleted").
3. G and the Admin switch: while "Show XDKs" is off only administrators see XDKs, so a Team Member or GXC
   uploader could not open the kit they just made. Should the people allowed to upload XDKs also see them
   while the switch is off, or is the switch turned on before PMs start uploading?
4. G: **GXC cannot upload anything today.** Read on production, 2026-12-30 (Admin access, read only): groups
   Administrators (3 members), Team Member (26, has "Create new demo"), GXC (30, has "Access GXC videos" but
   **not** "Create new demo"), Report owners (12). So GXC members cannot open the upload page at all. Options:
   give GXC "Create new demo" (they could then upload LDKs, VDKs and videos too), or a new "Upload XDKs"
   permission that opens the upload page with the XDK kind only.

## 7. As built (2026-12-30)

**Where:** `static/js/hub/kitupload.js` (the XDK's steps), `kitscript.js` (reads the script in the browser), `upload.js`
(the shared wizard), `backend/services/xdk.py` (`check_files`, `layout`, `folder_key`), `upload_targets.py` (the `xdk`
kind), `routers/uploads.py`. Tests: `tests/test_xdk_upload.py`.

**Changed from the proposal, after checking it against the code:**

| Proposal | Built | Why |
|---|---|---|
| The server opens Presenter view after the upload and reports missing clips | The browser reads the script **before** anything is sent and names the missing clips | A missing clip would otherwise show only after a 6 GB build is in |
| Files sent in the order they were added | The `app/` files go **last** | If a large build stops, the rest of the kit is already in |
| Continue: choose the same folder again | Continue lists what is missing and takes files or folders, in several goes, matched by path or by name and size | With boxes the files come from different places; matching on one folder's paths would fail. Applies to every kind |
| Launch link written with the metadata | Kept in `owned/xdks.json` under the **folder's id** from the start, moved to the kit's own entry when edited, dropped if the upload is cancelled | It can carry a token and the upload record is readable by others; the kit has no id until a sync reads it |
| The kind is there or the whole library is refused | A library without the "Experiential Demo Kit" choice still takes the other kinds | LDK and VDK uploads must not depend on the XDK choice |

**Rules enforced by the server too** (so by API uploads): only the top, `clips/`, `app/` and
`Interactive script (HTML)/`; clips are .mp4; one interactive .zip; the thumbnail is a JPG, PNG or WebP of at most
5 MB at the top; a clip is never the preview video; Customer facing is written as No, Narrated audio is not written.

**Visibility:** while "Show XDKs" is off, whoever has "Create new demo" and PTC Only access sees XDKs, besides
administrators. GXC members do not.

**Checked locally** with Bobcat's real script, clips and walkthrough video and an in-memory SharePoint: a whole folder sorted into
the boxes, 24 of 24 clips found (interactive script), a removed clip named (both scripts), an upload stopped at the
app build and continued, the LDK and multi-video wizards still working.

**Not checked:**
- (tried since, see below: a small real upload and one of 6 GB);
- a file that stops part-way **starts again from its beginning** on Continue. For 6 GB that is the main risk;
- a sign-in that ends during an upload of several hours.

**First real upload, 2026-12-31** (staging v2026.3.264, Liwei's approval, 31 small files, 11.1 MB, folder
"XDK Upload Test 2026-12-31" in the Demo Catalog). It stopped at the third file, the Word script:

- SharePoint writes the library's columns into an Office file as it arrives: 2,825,417 bytes sent, 2,844,010
  there, the 48 other parts of the document byte for byte the same. The Hub asked for the exact size and
  refused it. Every kind of upload with an Office file was affected, not only XDKs.
- Continue could not get past it: the file was in SharePoint, so a new upload session answered 409. The same
  would follow any connection lost between a file's last byte and its confirmation.

Fixed: an Office file is accepted by name (`upload_writer.arrived`); a file already there and whole is confirmed,
not sent again and never overwritten (`file_session` returns its `item_id`). The thumbnail and the interactive
script had arrived normally.

**Finished the same day** on staging v2026.3.265 with Continue: 29 files in 110 s, the Word file confirmed without
being sent again. Read back from SharePoint: all 31 files in their places, sizes equal except the Word file's;
HubThumbnail on the picture and PreviewVideo on the walkthrough, on nothing else; Demo Type, dates, Customer facing
No, owner and submitter written. On staging: type `xdk`, PTC Only, Launch app and Presenter view shown, clips and the
interactive script not listed, all 24 clips played, no console errors; the launch link saved as typed, and in neither
the upload record nor the Admin log. Production (v2026.3.259) answers 404 for the kit.
The test folder was then deleted (Liwei, 2026-12-31; SharePoint recycle bin) and staging no longer lists it.

**6 GB, the same day** (Liwei's approval; folder "XDK Upload Test 6 GB 2026-12-31"): a file of 6,018,223,244 bytes, the
size of Bobcat's real build, made of random bytes in the browser and sent through the page as `app/`, plus a README.
17 min 41 s from Create demo to the last byte, 5.7 MB/s on average, 575 requests, none failed or repeated. SharePoint's quickXorHash
equals the one computed from what was sent. Published and listed under App; the first and last bytes read back. So the
form does for a build of this size (decision E), on Liwei's connection that morning; another connection was not measured.
This test folder was deleted too (Liwei, 2026-12-31; recycle bin).

**Not tried:** a 6 GB upload that is interrupted (by design it starts that file again); linking demos on a real upload;
choosing the whole folder with the real file dialog.
