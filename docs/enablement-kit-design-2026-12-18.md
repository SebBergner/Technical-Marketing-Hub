# Enablement Kit: a new asset type (design, 2026-12-18)

> **Renamed 2026-12-21: XDK, Experiential Demo Kit** (Liwei, after Liwei's manager asked for a name that
> matches LDK and VDK; XDP is the Experiential Demo Platform). Done before the type reached staging, so
> nothing was migrated: type value `xdk`, `backend/services/xdk.py`, `owned/xdks.json`, Admin switch
> `show_xdks`. SharePoint's Demo Type choice is to read "Experiential Demo Kit"; the Hub also accepts
> "Enablement Kit" until it does. The Hub says "XDK" where it says "LDK", and "Experiential Demo Kit (XDK)"
> where it says "Live Demo Kit (LDK)". VDK's "Virtual" / "Video" mismatch is left as it is (Liwei).
> The sections below keep the old name as written on 2026-12-18.

Request: Serge / Sebastian, discussed with Liwei on 2026-12-17. Source folder:
`C:\Work\TDD Hub\New Type Request_ Enablement Kit\`. Status: **design only, nothing built.**
All ten open questions were answered by Liwei on 2026-12-18; the decisions are in section 9 and the
sections below already follow them.

## 1. What was asked

> New asset type "Enablement Kit" for the XDP demo: scripted video recording, linked from the IPL demos,
> plus a link to the platform where Andre's and Cath's team stream the app. PTC only, not customer facing.
> (Requirement.txt, paraphrased)

The first kit is **Bobcat XDP**. What the folder holds (measured 2026-12-18 from the files themselves):

| Item | Facts |
|---|---|
| XDP Hub launch link | `https://xdp-hub.ptcxc.com/launch/bobcat-industrial-interactive-app?s=…` The `s=` parameter looks like an access token (not verified with the XDP team). |
| `Bobcat Industrial XDP Walkthrough.mp4` | 17:18, 139.6 MB (duration read from the MP4 header, not played) |
| `Pune XDP Presenter Enablement  Bobcat XDP-20261209_063439-Meeting Recording.mp4` | 87:00, 711.4 MB (Teams recording of 2026-12-09) |
| `Bobcat_IPL_Talk_Track.docx` | 2.8 MB. 30-minute talk track "as delivered at PTC NEXT Barcelona": sections 0–7, 28 tiles, 31 embedded images, a "Tile to clip" table at the end |
| `clips.zip` | 24 MP4 clips, 6.4 MB in total, under `clips/`; plus `__MACOSX/` resource forks to drop. The doc says none of them has audio |

The script links to its clips: 72 hyperlinks to 24 distinct targets, all relative (`clips/Market_1.1.mp4`).
Each of the 24 targets matches one clip in the zip, and each clip is linked. The link text says
`Market/1.1.mp4` while the target is `clips/Market_1.1.mp4`. Clip numbering is not the doc's section numbering
(`EngineeringData_3.x` = section 3 Collaboration, `Prototype_3.x` = section 4, `Manufacturing_4.x` = section 5,
`Service_5.x` = section 6).

Bobcat in the Hub today (production snapshot of 2026-11-28, not live):
- `bobcat-intelligent-product-lifecycle`: VDK, Demo Catalog folder
- `page-industrial-bobcat-e17z-intelligent-product-lifecycle`: VDK, Demo Catalog page (one of the 4 story pages)
- 9 `video-bobcat-*` videos in Demo Video (6 walkthrough chapters and 3 overviews)
- `bobcat-data`: CAD dataset

## 2. How it differs from what we have

| | Video | LDK / VDK | **Enablement Kit** |
|---|---|---|---|
| Main action | Play | Download Kit | **Launch the app on XDP Hub** (external) |
| Audience | Customer-facing or internal | Mostly customer-facing | **Presenters only: PTC staff, never partners or customers** |
| Stands alone | Yes | Yes | **No. It is the companion of a demo** (Bobcat IPL) |
| Content | One video | A folder of files | Folder: 2 long videos, a script, 24 clips that the script links to |

Two things in the code don't fit as they are:
- **PTC Only today locks only the files.** A partner still sees the card, the title, the description and the
  page, and from Advanced Search the files are hidden. (`assets.py:195-206`, `tests/test_content_access.py:63-72`)
  An enablement kit carries a launch link with a token, so it must not exist for partners at all.
- **Related demos are untyped.** (`owned/related_picks.json`) "This kit is the enablement for that demo" needs
  its own link, shown in its own place on the demo page, rather than as one more related tile.

## 3. Options considered

1. **A Demo Catalog folder with a new Demo Type "Enablement Kit".** This is recommended.
   - It reuses everything a kit already has:
     - the upload wizard, including chunked Graph upload sessions for the 711 MB file
     - sync and identity
     - file preview, playback through Graph, and Download Kit
     - metadata edit and archive
   - The kit's files stay in SharePoint, as every other kit's do.
   - What it needs in SharePoint: one new choice value on the Demo Catalog's Demo Type column (Liwei adds it).
2. **Experience Asset videos in Demo Video** (subtypes *Presenter Support* and *XDP Clip* already exist).
   This would add 26 separate tiles to the catalogue, 24 of them one-second stills. It has no folder to hold
   the script, and nothing ties the pieces together. Rejected.
3. **A Hub-owned bundle, like Advanced Video Demos** (`owned/collections.json`). Its members must be video
   assets in their own right, so this has the same tile problem as option 2, and the Hub has no file store
   for the docx. Rejected.

## 4. Design (option 1)

### 4.1 SharePoint layout

```
Demo Catalog/Bobcat XDP/                    Demo Type = Enablement Kit, Customer Facing = No
  Bobcat Industrial XDP Walkthrough.mp4     PreviewVideo ✓ (hero player)
  Bobcat XDP Presenter Enablement (Pune, 2026-12-09).mp4
  Bobcat_IPL_Talk_Track.docx                links already rewritten to the Hub (4.6)
  clips/Market_1.1.mp4 … Service_5.5.mp4    24 files, original names kept (decision 7)
```

### 4.2 Type and mapping

- Add `AssetType.ENABLEMENT_KIT = "enablement_kit"` (`models.py:19`). Its label is "Enablement Kit" and its
  plural is "Enablement Kits".
- Map the new Demo Type value:
  - `sharepoint_mapping.TYPE_MAP`: `"Enablement Kit" → enablement_kit`
  - `demo_pages.PAGE_TYPE_MAP`: add the same value
  - `sync.py:282-345`: it then admits the folder with no further change
- Add the type to `json_repo.FILTER_TYPES` as the last entry.
- Add it to `metadata_edit` (`target_key`, `KIT_TYPES`) and to `edit.js editable()`, so its metadata can be edited.

### 4.3 Who sees it: the kit is not in the catalogue for anyone without PTC Only access

- **Server**
  - Every enablement kit is `internal=True`, `customer_facing=False`. This is forced in `_build_mirror` by type,
    whatever the folder says.
  - For users without `Perm.INTERNAL` (all partners), kits are dropped the same way GXC rows are dropped for
    users without View GXC (`deps.get_repo`, `json_repo._load_mirror` and `_filter`). That covers lists,
    search, facets, related demos, thumbnails, `get` (404), file routes and `/api/v1/search`.
  - The reverse link on a demo page (4.4) is computed after that filter, so a partner never sees it.
- **Upload**: the wizard fixes Customer Facing = No and PTC Only for this kind (`upload_internal.json`).
- **Not done for kits**: Consensus linking, DemoBoard, and Share externally.

### 4.4 The link to its demo(s)

- Store the links in a new owned file, `owned/enablement_kits.json`:
  ```json
  {"bobcat-xdp": {"launch_url": "https://xdp-hub.ptcxc.com/launch/...",
                  "for_demos": ["bobcat-intelligent-product-lifecycle"],
                  "by": "user:…", "at": "2026-12-…"}}
  ```
  - Add it to `_CATALOGUE_OWNED`.
  - A renamed folder gives a new id, and the links must be set again (`adopt_new_ids` covers GXC only).
- **Kit → demo**: `Asset.for_demos` holds the summaries of the demos the kit is for.
- **Demo → kit**: `Asset.enablement_kits` is computed in `_asset`.
- **Editing**: on the kit's Manage tab, with Maintain permission. Each change goes to the Admin log.

### 4.5 Launch link

- `Asset.launch_url` comes from the same owned file. It is optional and must be https; any host is
  accepted (decision 2).
- Button label: "Launch on XDP Hub" when the host is `xdp-hub.ptcxc.com`, otherwise "Launch app".
  A kit without a link has no launch button.
- The button calls a new route, `GET /api/assets/{id}/launch`. The route:
  - checks access,
  - records a `launch` usage event (a new value in `USAGE_EVENTS`),
  - increments `stats.launches` (the counter exists today and nothing increments it),
  - replies 302 to the XDP URL.
- The button opens in a new tab with `rel=noopener noreferrer`.
- The URL is never written to logs or to usage events.

### 4.6 The script's links to the clips

The Hub already has a file deep link, `#/asset/<id>/file/<item_id>`, and since 35f8968 the whole address,
fragment included, survives sign-in. Item ids only exist after the upload, though, and the Hub has no
"replace one file in a kit" flow. Rewriting the docx after upload would therefore mean replacing it by hand
in SharePoint.

Proposal:
- **A path-based deep link**: `#/asset/<id>/file?path=clips/Market_1.1.mp4`.
  - `detail.js` resolves it against `resources` by `subfolder/name`, the same key the overview sections use
    (`detail.js:1616`), and opens the file preview.
  - It also keeps working when a clip is re-uploaded, because the item id changes and the path doesn't.
- **A local script**, `scripts/relink_docx.py <in.docx> <out.docx> --kit-id bobcat-xdp --base https://tmh.ptcxc.com`.
  - It rewrites every relationship target `clips/<name>` into the Hub link.
  - It leaves the visible text and everything else untouched.
  - It fails if a target has no matching file in the clips folder.
  - `--dry-run` prints the mapping.
  - It makes no network calls.
- **Order of work**:
  1. Run the script with the kit id the folder name will give (`slugify("Bobcat XDP")` → `bobcat-xdp`).
  2. Upload the kit.
  3. After the sync, check that the id matches. Re-run only if it doesn't.
- The links point at **production**: staging and production read the same SharePoint, and presenters use
  production.

### 4.7 Hub UI

- **Labels**
  - Add the type to every type map the subagent found:
    - `cards.js TYPE_CHIP`, `util.js TYPE_LABELS`, `vm.js TYPE_LONG`
    - `nav.js NAV_TYPE`/`UNAVAILABLE`, `filters.js typeLabels`, `home.js`, `dashboard.js`, `playlists.js`
    - `admin/util.js TYPE_WORD`, `hub.css .hub-type--enablement_kit`
    - `index.html` (sidebar, type filter), `guide.js`
  - That is 12 hand-kept copies. They are folded into one `static/js/shared/types.js` first, in a
    separate commit that changes nothing on screen; the new type is then added there (decision 10).
- **Sidebar "Browse by type"**: an "Enablement Kits" item, shown only to users with PTC Only access.
- **Kit page**
  - Primary button: **Launch on XDP Hub**.
  - A line "Enablement for: Bobcat – Intelligent Product Lifecycle" that links to the demo.
  - The hero player plays the walkthrough. The PTC Only pill is always on.
  - Files are grouped as *Enablement videos*, *Script* and *Clips*, taken from the folder layout. The page
    has no Length.
- **Demo page** (e.g. the Bobcat IPL VDK): for PTC staff only, a small "Presenter enablement" box.
  It shows the kit's title, **Launch on XDP Hub**, and **Open kit**.
- **Cards**: the type chip, plus the existing PTC Only pill.

### 4.8 Upload wizard (phase 2)

Add the kind `enablement_kit` to the `DEMO_CATALOG` target, with `demo_type="Enablement Kit"`
(`upload_targets.py:127-145`). The `resolve()` step already refuses a kind whose Demo Type value is missing
in SharePoint.

Extra fields:
- **Launch URL**: optional (decision 2)
- **Enablement for**: a picker over LDK, VDK and video assets
- **Customer Facing**: fixed to No, and hidden
- **Narrated audio**: Yes

Folder upload already keeps sub-folders, so `clips/` arrives intact.

### 4.9 Reporting and checks

- **Content dashboard and usage breakdowns**: add the type label, and count `launch` events per kit.
- **Coverage**: leave kits out. Its unit is customer-facing demos.
- **Content health**: two new checks:
  - "Enablement kit without a launch link"
  - "Enablement kit not linked to any demo"
- The search-term synonyms get "Enablement Kit" in the Asset type group.

## 5. Phases

- **Phase 1** (enough to publish Bobcat XDP):
  - 4.2 type and mapping
  - 4.3 visibility
  - 4.4 the links, set from the Manage tab
  - 4.5 launch
  - 4.6 deep link and script
  - 4.7 UI
  - tests
- **Phase 2**:
  - 4.8 wizard kind
  - 4.9 checks and dashboard
  - (Request forms: not changed, decision 9)

## 6. Tests to add

- `TYPE_MAP` maps "Enablement Kit"
- Every kit is internal and not customer-facing, whatever SharePoint says
- For a partner, every route returns 404 or leaves the kit out:
  - list, search, facets, related, get, files, launch, `/api/v1/search`
- A partner sees no `enablement_kits` on the demo page
- Launch records one event and one `launches`, and returns 302 to the stored URL
- Launch is refused for a kit without a URL
- Editing the links writes the owned file and the Admin log.
- `relink_docx`:
  - rewrites all 72 targets
  - leaves the text untouched
  - fails on a missing clip
- Front end: resolving the path deep link

## 7. Bobcat XDP rollout

Phase 1 ships behind an Admin switch, **Admin → Hub settings → Enablement Kits** (`show_enablement_kits`,
off by default; staging and production keep their own settings). While it is off only View Admin sees
kits, with a "Preview" pill on the kit and demo pages; everyone else gets 404 and no kit in lists, search,
facets or the demo's enablement box. So phase 1 is pushed to staging like any other change, and a slot
swap brings the code to production without showing anything.

Since 2026-12-18 Jorge has uploaded the Bobcat package to the Hub as an **LDK** (Sebastian's call, so
Sales has it now). Moving it over to the new type:

1. In production, check the LDK's folder name: it gives the kit's id (`bobcat-xdp` only if the folder
   is "Bobcat XDP"). Not known yet.
2. Run `scripts/relink_docx.py <talk track> <out> --kit-id <that id> --files clips.zip --dry-run`, then for
   real (measured on the original file 2026-12-18: 72 links, 24 clips, all found in clips.zip; only
   `word/_rels/document.xml.rels` changes).
3. Replace the docx in the kit's SharePoint folder with the relinked one.
4. Change its Demo Type to "Enablement Kit" (Hub Edit dialog, which offers LDK / VDK / Enablement Kit for
   a kit, or SharePoint).
5. After the sync, on the kit's Manage tab set the launch link and "Enablement for: Bobcat IPL".
6. Check as admin with the switch off (Preview pill), then turn the switch on and check as a PTC user and
   as a partner test account.

## 8. Not checked

- Whether the `s=` token is personal or shared, and whether it expires.
- Whether partners who can open the Demo Catalog in SharePoint can read its columns (said in question 4,
  not measured). The decision to keep the link in the Hub doesn't depend on it.
- Whether a 711 MB, 87-minute file plays acceptably through Graph in the Hub's player. The largest video in
  the Hub today was not measured.
- Whether Word Online, Word desktop and Teams all open `https://tmh.ptcxc.com/#/…` links with the fragment
  intact.
- The Admin switch's toggle on the Admin page (local Admin shows the old login view; the switch was set
  through `PUT /api/admin/hub-settings` locally, and `renderHubSettings` drew both headings when called).

## 9. Decisions (Liwei, 2026-12-18)

1. **Who sees kits**: all PTC staff (the "Access PTC Only content" permission). Partners don't see kits at
   all (4.3). Every kit is not customer-facing.
2. **Kits other than XDP**: the launch link is optional and may be any https host. The button reads
   "Launch on XDP Hub" for `xdp-hub.ptcxc.com`, otherwise "Launch app".
3. **Bobcat XDP links to** the VDK `bobcat-intelligent-product-lifecycle` only. More can be added later on
   the kit's Manage tab.
4. **Launch link and demo links** are kept in the Hub, in `owned/enablement_kits.json`, edited on the
   Manage tab with Maintain permission, and logged in the Admin log.
5. **SharePoint**: Liwei has added "Enablement Kit" to **both** Demo Type columns of the Demo Catalog
   (not yet checked read-only from here). The first kit's folder is "Bobcat XDP", so its Hub id is expected
   to be `bobcat-xdp`.
6. **The 87-minute recording** is uploaded as it is, renamed to
   "Bobcat XDP Presenter Enablement (Pune, 2026-12-09).mp4". The walkthrough is the preview video.
7. **Clip names** stay as they are (`Market_1.3.mp4` …).
8. **Script links**: path links (`#/asset/bobcat-xdp/file?path=clips/…`, on tmh.ptcxc.com), written into
   the docx before upload by `scripts/relink_docx.py`.
9. **Request New Asset and New Asset Inquiry**: not changed for now.
10. **Front-end type maps**: folded into one shared module in a separate commit, before the new type
    is added.

## 10. Presenter view (2026-12-21)

Asked by Liwei on 2026-12-21: show the talk track in the Hub and play a clip beside it when its link is
clicked, instead of Word in one tab and each clip in another.

Why the Hub draws the script itself: SharePoint's Office viewer does not run inside another site's frame
(`detail.js`, PREVIEWABLE_KINDS), and a click inside a frame from another origin never reaches the Hub.

**Decisions (Liwei, 2026-12-21)**
1. A separate page, opened from the kit's page: button **Presenter view**, address
   `#/asset/<kit>/presenter/<script item id>`. One button per Word script in the kit.
2. Enablement Kits only.
3. Opening the view counts once: a `preview` event of the script with `source: "presenter"`.
   Clips played in it count nothing.
4. A clip stops on its last frame: no next clip on its own and no loop. Previous / Next clip are buttons.
5. The 1-second clips (Market_1.1 and 1.2) are the content owners' choice, not the Hub's.

**How it works**
- `GET /api/assets/{id}/presenter/{item}`: the .docx from Graph, converted with mammoth
  (pinned 1.13.1), cleaned to a short list of tags (`presenter_view.clean`), cached under
  `mirror/private/presenter/<key>` (key: kit, item id, size, modified time). JSON with the HTML.
- Links in the script:
  - to a video of the kit, relative (`clips/Market_1.1.mp4`, from the script's folder) or the Hub's
    path link to this kit, play in the view;
  - to a heading (the table of contents) scroll the script;
  - http(s) elsewhere open in a new tab;
  - anything else, and a path with no file in the kit, become plain text (the path is listed as missing).
- Pictures: `GET .../presenter/{item}/img/{n}`, from the cache (Bobcat: 33 pictures; page 68 KB, not 3.9 MB inline).
- Clips: `GET /api/assets/{id}/files/{item}/clip`, `/play` without the event; a kit's videos only.
- Every route goes through `get_repo`: a partner, or anyone while the switch is off and they are not
  View Admin, gets a 404.

**Measured on 2026-12-21** (local preview, the real talk track, original and relinked): 96 clip links to
24 clips, none missing; 33 pictures, none broken; 40 table-of-contents entries.
Clip lengths 10–63 s, except Market_1.1 and 1.2 (1 s). All 960×540, no audio.

**Not checked:** playback through Graph's signed URL on staging (locally the clips came from a static
server); Word features mammoth drops (text boxes, colours, fonts, the Title and TOC styles); a phone.

## 11. Kit page: buttons and files (2026-12-21)

Liwei, 2026-12-21:
- **Presenter view** is a green primary button like **Launch on XDP Hub**, right after it
  (Launch, Presenter view, then Download Kit).
- **Files in groups**, by where they sit in the kit folder (`kits.js kitSections`), not by what the script links:

  | Group | What | Shown |
  |---|---|---|
  | ~~Full package~~ | ~~a .zip at the top of the folder~~ (removed 2026-12-22, section 17) | |
  | Documents | other files at the top that are not videos | open |
  | Walkthrough and enablement videos (**Videos** since 2026-12-22) | videos at the top | open |
  | Script clips | `clips/`; any other sub-folder is a group named after it | closed |

- ~~**Download Kit** downloads the full package (`/files/<zip>/download`, counted as a download)~~
  Since 2026-12-22 (section 17) Download Kit opens the SharePoint folder, as on any demo.
  Before that it downloaded the full package (`/files/<zip>/download`, counted as a download)
  when the kit has one; otherwise it opens the SharePoint folder as before.
- Upload convention for an XDK (full package dropped 2026-12-22, section 17): the script and the long videos at the top of the folder,
  the clips in `clips/`, the local app build and its setup README in `app/` (added 2026-12-21, section 14). A package that also holds the 87-minute recording is about 850 MB.

## 12. Existing XDP kits: to move into the XDK type later (recorded 2026-12-21)

Six Demo Catalog folders for the XDP stations exist today as **LDKs** (read-only Graph listing,
2026-12-21). All were created on 2026-12-18:

| Folder | Demo Type (`Demo_x0020_Type`, what the Hub reads) | Twin column (`Demo_x0020_Type0`) |
|---|---|---|
| AI Overview - XDP | Live Demo Kit | Enablement Kit (old value, kept after the choice was renamed) |
| Bobcat - XDP | Live Demo Kit | Live Demo Kit |
| E&HT ADAS - XDP | Live Demo Kit | Live Demo Kit |
| Hill Helicopters - XDP | Live Demo Kit | Live Demo Kit |
| Lamborghini - XDP | Live Demo Kit | Live Demo Kit |
| Software-Defined Vehicle (SDV) - XDP | Live Demo Kit | Live Demo Kit |

**Decision (Liwei, 2026-12-21):** leave them as they are for now. Once the XDK type is complete, move
them into it (Demo Type "Experiential Demo Kit"), retiring the LDK entries rather than keeping both.
Until then nothing in SharePoint changes, the twin column's old value on "AI Overview - XDP" included.

SharePoint, 2026-12-21: the Demo Type choice "Enablement Kit" was renamed "Experiential Demo Kit" in
both Demo Catalog Demo Type columns (classic column settings, in Chrome). Graph read back: both columns
list it; no item uses it in `Demo_x0020_Type`; the 4 "AI Overview - XDP" rows above still read
"Enablement Kit" in the twin column, because a renamed choice does not rewrite existing values.
Demo Video, GXC Video and Gallery_Brightcove_Test never had the choice.


## 13. Bobcat - XDP checked; a test kit in SharePoint (2026-12-21)

**Bobcat - XDP does not fit the XDK layout,** so its Demo Type was left at Live Demo Kit. Its folder holds
`Bobcat Build 2.2 Windows.zip` (6018 MB, the XDP app build), `Bobcat-IPL_Interactive-Script.zip` (7.6 MB),
`Hub thumbnail.jpg` and `XDP App Local Setup README.md`, with no sub-folders. The script zip carries an HTML
talk track whose clip addresses are built by JavaScript (`'clips/' + cl.file + '.mp4'`), a plain-text copy,
and `clips/`, `posters/`, `screens/`; no .docx. The presenter view needs a .docx at the folder root and the
clips as separate files in `clips/`, so it cannot open this kit. A Demo Type change would also have dropped
the kit from production, whose v2026.3.259 does not map "Experiential Demo Kit".

**Test kit "Bobcat - XDK Test"** (Demo Catalog, created 2026-12-21 with Liwei's approval; kit id
`bobcat-xdk-test`), built from the requester's material in the XDK layout:

| Where | File |
|---|---|
| root | `Bobcat XDK - Script and Clips.zip` (8.8 MB: the docx and `clips/`), the full package |
| root | `Bobcat_IPL_Talk_Track.docx`, the requester's original, relative `clips/...` links |
| root | `Bobcat Industrial XDP Walkthrough.mp4` (140 MB), `Pune XDP Presenter Enablement ... Meeting Recording.mp4` (711 MB) |
| root | `Hub thumbnail.jpg` (copied from Bobcat - XDP, HubThumbnail ticked) |
| `clips/` | the 24 clips |
| `app/` | `Bobcat Build 2.2 Windows.zip` (**a 214-byte placeholder** for the 6 GB build, Liwei's), `XDP App Local Setup README.md` (added 2026-12-21) |
| `Interactive script (HTML)/` | `Bobcat-IPL_Interactive-Script.zip`, Jorge's HTML talk track, same bytes as in Bobcat - XDP (added 2026-12-21) |

Columns copied from Bobcat - XDP (description prefixed "TEST ... not for use", Segment, Language, Owned By);
both Demo Type columns "Experiential Demo Kit"; the Image column not copied (Graph cannot write its type).
No launch link yet: added in staging Admin when wanted.

Staging v2026.3.260 after a manual sync, 2026-12-21: the kit is type `xdk`, Preview pill, PTC Only; files
in four groups (Full package, Documents, Walkthrough and enablement videos, Script clips closed); Download
Kit takes the zip; the presenter view found 96 clip links, 33 pictures and 24 clips; Market_1.2 played and
stopped on its last frame, Next clip played Market_1.3 (25.8 s), no loop, no console errors. Production was
not checked: v2026.3.259 skips the unknown type, so the folder should not appear there.

Second staging check, 2026-12-21, after adding Jorge's material: Files (32) in six groups, Full package,
Documents, Walkthrough and enablement videos, Script clips, App, Interactive script (HTML), the last three
closed; Download Kit still takes the kit zip, not the app. No code changed: the page titles a sub-folder group
with the folder's own name, so the folder was named "Interactive script (HTML)". No Launch button yet: the
launch link lives per environment in `owned/xdks.json`, and none has been entered for this kit on staging.

Delete the test folder once Bobcat - XDP itself is moved into the XDK type.

## 14. The local app is part of an XDK (Liwei, 2026-12-21)

Liwei looked at the six XDP folders in SharePoint: they hold the XDP app's local build, its setup README and
a short script, not the kit material the type was designed around. **Reading:** whoever uploaded them had
one kind of XDK resource, running the app locally, and uploaded only that. It is one part of an XDK, not
the whole of one.

**A complete XDK holds all of these:**

| Part | Example (Bobcat) |
|---|---|
| Videos: walkthrough and presenter enablement | `Bobcat Industrial XDP Walkthrough.mp4`, the Pune enablement recording |
| Documents: the script (.docx, links to `clips/`) and any others | `Bobcat_IPL_Talk_Track.docx` |
| The script's clips | `clips/*.mp4` |
| ~~The full package: one zip of the kit material~~ (dropped 2026-12-22, section 17) | ~~`Bobcat XDK - Script and Clips.zip`~~ |
| The interactive script (HTML), in `Interactive script (HTML)/` (added 2026-12-22, section 16) | `Bobcat-IPL_Interactive-Script.zip` |
| **The app package: the local build of the XDP app**, in `app/` | `app/Bobcat Build 2.2 Windows.zip` (6018 MB) |
| **The app's setup instructions**, in `app/` | `app/XDP App Local Setup README.md` |

**Decision (Liwei, 2026-12-21): the app goes in an `app/` sub-folder,** the build and its setup README
together, never at the top of the folder. Why: the page puts every .zip at the top of the folder under
"Full package", and Download Kit takes the first one it finds (`kits.js fullPackage`), so a 6 GB app build
at the top could be what Download Kit hands out instead of the kit. In `app/` it needs no code change: the
page already shows any sub-folder as a group named after it, closed, so it appears as its own "App" group,
after the top-level groups. Open: whether that group wants its own line of text (as "Script clips" has) or a button.

Kit folder layout, complete:

```
<Demo> - XDK/
  <Demo>_Talk_Track.docx            script, links to clips/...
  <other documents>
  <Demo> Walkthrough.mp4            walkthrough and enablement videos
  <Demo> Presenter Enablement.mp4
  Hub thumbnail.jpg
  clips/                            the script's clips (hidden on the page)
  Interactive script (HTML)/        the generator's zip; presenter view reads it (hidden on the page)
  app/                              the local app build and its setup README
```

**Questions for the meeting with the XDP uploaders (2026-12-22):**
1. Where is the complete material for each of the six demos (AI Overview, Bobcat, E&HT ADAS, Hill
   Helicopters, Lamborghini, SDV): videos, script, clips, launch link? Who owns each?
2. Does every demo have a .docx script with clip links, or are some HTML only, like Bobcat's
   `Bobcat-IPL_Interactive-Script.zip`? The presenter view reads .docx only.
3. Is there one app build per demo, or one XDP app for several demos? Windows only? Which version is current,
   and who replaces it when a new build comes out?
4. The app build and its README go in the kit's `app/` sub-folder (decided): can they upload it there,
   or is the build too large or updated too often for that and better kept elsewhere and linked?
5. ~~The full package: the kit material only, as in the test kit, with the app apart in `app/`; agreed?~~
   Dropped 2026-12-22 (section 17): kits will not come with one.
6. Who uploads the finished kits, and do they follow the folder layout above?

**Hold (Liwei, 2026-12-21):** the six XDP folders in SharePoint are not usable as XDKs as they are. Nothing
goes to production until the sources of all the material are confirmed in that meeting.

## 15. Uploading an XDK: not built yet (recorded 2026-12-21)

What exists is the viewing side only: the type, the kit page (Launch, Presenter view, Download Kit, files in
groups), the presenter view, the launch link and linked demos in the Manage tab, the Admin switch.

**The upload page (Create New Demo) has no XDK.** `upload_targets.DEMO_CATALOG` offers two kinds, Live
Demo Kit and Virtual Demo Kit. What it already does that an XDK needs (read from the code, 2026-12-21):
- a dropped folder keeps its sub-folders (`upload.js`, `uploads.py` → `ensure_subfolders`), so `clips/`
  and `app/` arrive as they are;
- files go straight to SharePoint in upload sessions, in chunks, so large files are possible in principle.
  **Not tested** with a 6 GB app build.

Today's way round: upload as an LDK, then Edit → Demo type "Experiential Demo Kit" on the kit page
(`metadata_edit.KIT_TYPES`). Until that edit it shows as an LDK, production included.

**To decide after the meeting of 2026-12-22 (nothing built):**
1. An XDK kind in the upload form (Demo Type "Experiential Demo Kit").
2. Layout checks before the upload starts (no full package since 2026-12-22, section 17): a .docx script at the
   top; a `clips/` folder; the app build and its README in `app/`, not at the top. Which of these block the
   upload and which only warn.
3. Launch link and linked demos asked in the form, instead of filled in the Manage tab afterwards.
4. Fields that may not apply to an XDK: Customer facing (an XDK is PTC only anyway), Narrated audio.
5. Who uploads, and whether the form is the way they upload at all (the answer to meeting question 6).

**Upload rules agreed (Liwei, 2026-12-22; for the upload page, nothing built):**

| What the PM uploads | Where it goes | How the kit page shows it |
|---|---|---|
| Word script (.docx), if they have one | top of the folder | Documents, for people to download |
| Interactive script (the generator's .zip) | `Interactive script (HTML)/` | hidden; Presenter view is drawn from it, or from the Word script when there is no readable one (section 16) |
| Videos (.mp4) | top of the folder | **Videos** (one group, whatever the files are called) |
| The script's clips | `clips/`, all of them | hidden; played by Presenter view |
| The app build (.zip) and its setup README (.md) | `app/`, always its own folder | App (closed) |
| Any other .zip | top of the folder | Documents |
| The thumbnail | chosen by the PM in the upload form | the kit's picture, not in the file list |

Later, not now: making the Word script from the interactive script, for kits that come with HTML only.

## 16. Presenter view from the interactive script; clips hidden (Liwei and Seb, 2026-12-22)

Liwei and Seb looked at the test kit together on 2026-12-22. Spectrum will provide the full material for
the other five XDP kits (videos, scripts and the rest) once the sources are confirmed.

**Decisions**
1. The file list hides `clips/` and `Interactive script (HTML)/` **for everybody**, administrators
   included. The Files tab and the summary count only what is listed (`kits.js kitFiles`, `kitCounts`).
   Presenter view still finds the clips; Download Kit opens the SharePoint folder that holds them
   (the full package that held them was dropped the same day, section 17).
2. The presenter view is drawn from the **interactive script** when the kit has one; the Word talk track
   stays in Documents for people to download. The Word file was made from the same page, so this removes
   one conversion step for the people who make kits.
3. The zip stays as uploaded, in `Interactive script (HTML)/`; the server reads it and caches the result.
4. Stills from the zip are shown: the clip posters, the station photos per section and tile, the stand
   layout.
5. Spectrum's other kits are expected to come from the same generator. Where a zip holds no readable data,
   the view falls back to the kit's Word script.

**What the page in the zip is** (read 2026-12-22, `Bobcat_IPL_Talk_Track.html`, 55,670 bytes): a
generator's output with an empty body. The whole script is one JSON block,
`<script type="application/json" id="data">`: 8 sections, 28 tiles; per tile the number, title, persona,
length, the line to say while clicking (`move`), an on-screen prompt, the narration (`say`), clips
(`file`, `secs`, `note`, `poster`), station photos and the PTC products. A script in the page draws it.

**How it works** (`backend/services/presenter_html.py`)
- The kit's interactive script is the first .zip in a sub-folder whose name starts with
  "Interactive script". Presenter view opens it instead of the Word script (one button).
- The server downloads the zip (100 MB at most; Bobcat's is 7.6 MB), finds the page with the JSON block
  and draws the script itself. **The page's own script never runs in the Hub.** Every field is escaped;
  the narration keeps only inline tags (`em`, `strong`, `b`, `i`, `u`, `br`, `sub`, `sup`), and
  `<em class="beat">` stage directions are shown in blue. The page's own heading and introduction, up to
  its sections, go through the same cleaner as a Word script.
- Each clip plays the kit's own `clips/<file>.mp4` (or a video of that name anywhere in the kit) in the
  view's player, with Previous / Next as before. A clip not in the kit is shown greyed, "not in the kit",
  and listed as missing.
- A bar of section buttons stays at the top of the script; a click jumps to the section below the bar.
- Cache: `mirror/private/presenter/<key>`, the key made from the zip's id, size, modified time and the
  kit's clips, so a clip added later redraws the page. A zip with no readable data is remembered as such,
  so the fallback to Word does not download it again.
- Counting is unchanged: one `preview` event per opening, of the file actually shown (the zip, or the
  Word script after a fallback).

**Measured on 2026-12-22** (local preview, the real zip from Bobcat - XDP, scratch data): 8 sections,
28 tiles, 24 clip cards matched to 24 clips, none missing; 33 pictures; a section jump lands 7 px below the
bar; Market_1.3 played in the player; no console errors. Tests: `tests/test_presenter_html.py` (15).

**Not checked:** staging (it needs a push); a zip from another generator (none available); a phone.

Correction: earlier on 2026-12-22 I said in chat that the page had 25 tiles. It has 28, as section 1 says.

## 17. No full package (Liwei, 2026-12-22)

Kits will not come with a zip of their material: Spectrum and future PMs are not expected to provide one,
and the Hub must not look as if it made one. So the kit page has no "Full package" any more:
- `kits.js`: `fullPackage` and the "Full package" group are gone. A .zip at the top of a kit folder is
  listed under Documents like any other file.
- `detail.js`: **Download Kit opens the kit's SharePoint folder**, as on every other demo (SharePoint's own
  "Download" there zips the folder). Its "Download the full package: …" tooltip is gone.
- Test kit "Bobcat - XDK Test": `Bobcat XDK - Script and Clips.zip` (8,811,935 bytes) deleted from its
  root on 2026-12-22 at Liwei's request, through Graph; it is in the site's recycle bin. Nothing else in the
  folder changed. Root now: the Word script, the two videos, `Hub thumbnail.jpg`, `clips/`, `app/`,
  `Interactive script (HTML)/`.
- Local preview (scratch data): Files groups Documents and Walkthrough and enablement videos (renamed
  Videos the same day, section 15); Download Kit
  points at the SharePoint folder; no console errors.

**Not checked yet:** staging (needs a push and a sync to drop the deleted file from the mirror).
