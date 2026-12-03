# Plan: linking SharePoint videos to multi-video Consensus demos

Prepared 2026-12-01 for Liwei's discussion with Elio. Liwei and Elio agreed the rule on
2026-12-01 and added one case: a chapter uploaded again as its own demo (section 4.8).
**Built 2026-12-01, committed locally, not pushed.** What changed while building: section 10.
Chinese version: `docs/consensus-playlist-links-plan-2026-12-01.zh.md`. Discussion notes and
the first probe: `docs/consensus-playlist-links-2026-12-01.md`.

## 1. Why

From now on a demo video is uploaded to SharePoint, and the Hub shows that copy. The same
recording is often also in Consensus, sometimes as its own demo and often as one chapter of a
playlist ("Demonstration Spotlight"). The PTC NEXT Fall 2026 upload shows the gap:

- 17 videos uploaded to SharePoint on 2026-12-01;
- 16 of them are chapters of 7 Consensus demos: 4 playlists (Creo 5 chapters, Codebeamer 3,
  Windchill 3, IPE and PTC Ignition 2) and 3 single-video demos (PTC Jetstream, ServiceMax,
  PTC Orbit). "Customize Without Compromise (Windchill Extensions)" is in none.

Today (`backend/services/consensus_link.py`) one linked video hides its whole Consensus demo,
and its old Hub link opens that video. That is right for a single-video demo. For a playlist
it is wrong: linking one Creo chapter would hide the Spotlight, and the other four chapters
would lose their way in. Until this is built the 17 stay unlinked and both copies are listed.

## 2. The rule (agreed with Liwei, 2026-12-01)

1. A Consensus demo leaves the Hub only when **every** video in it is linked to a SharePoint
   video. A single-video demo is the case of one video, so it behaves as today.
2. Once it has left, its old Hub link opens the SharePoint video linked to its **first**
   chapter (that video's own page).
3. Until then both are listed. The Consensus demo shows its progress, e.g. "3 of 5 videos on
   SharePoint". Admin → Consensus links counts by video.
4. A linked video's page offers its Consensus demo, as today (Create DemoBoard works from the
   demo's uuid).

## 3. What Consensus tells us (measured 2026-12-01, read-only)

The V1 reports call `POST /api/reports/v1.0/demosDetails` (already in
`backend/integrations/consensus.py` `PATHS["demos_details"]`, a read path) returns every
published demo with its videos. The sync today uses V2 `demos/search` for the demo list and V1
`demo/search` for pictures. Neither gives chapters.

| Measured 2026-12-01 | Value |
|---|---|
| Published demos returned | 686, in 14 pages of 50 (the call refuses a page of 100) |
| Of them public, published, not archived (what the Hub may list) | 512: 399 single, 106 playlist ("standard"), 5 advanced, 2 flow |
| Chapters in those 106 playlists | 588, from 1 to 16 per playlist |
| Playlists where no chapter has a video | 16 |
| Playlists where some chapters have no video | 4 |
| Single demos with no video | 2 |
| Recordings that are in more than one listable demo | 17 (e.g. the four "Creo BMX Use Case" demos are also the four chapters of "Creo Behavioral Modelling Extension - Use cases") |
| The 16 Fall 2026 recordings in any other demo | none |

What each type gives:

- **single**: `mainVideo` {`videoUuid`, `duration`}.
- **standard** (playlist): `features` in order, each {`name`, `longVideoUuid`,
  `longVideoDuration`, optional `shortVideoUuid` / `shortVideoDuration`}. Most playlists also
  have a `mainVideo`, usually the first chapter's video again. The chapters are the list to use.
- **advanced** and **flow**: no video list of their own. They stay as today: never hidden by a
  SharePoint video.

The 512 above is the V1 count. Admin → Consensus links on production counted 459 listed
demos on 2026-12-01, after divested, retired and hidden demos are taken out. The two numbers
count different things.

Not checked: whether V2 has the same chapter list (no valid V2 token on the workstation), and
whether a chapter keeps its video uuid when someone edits the playlist in Consensus.

## 4. Design

### 4.1 What a link records: the recording

**Recommended.** The video folder's `ConsensusUUID` column holds the uuid of the
**recording**: a chapter's `longVideoUuid`, or a single demo's `mainVideo.videoUuid`. A single
demo's own uuid is still accepted, as today, and is read as its one recording. The Hub then
finds every demo that contains that recording.

- "All linked" is exact. The Hub knows which chapter each video is, so the page can say which
  chapters are missing.
- It survives reordering chapters in Consensus.
- One video, one recording. The existing check that refuses a second video carrying the same
  uuid (409) still holds.
- A recording in two demos counts for both (the BMX case). One SharePoint video then completes
  a single demo and one chapter of a playlist.
- No new SharePoint column, and nothing to migrate: production's column was empty on every
  folder on 2026-11-29, and Admin → Consensus links showed 0 links on 2026-12-01.

Alternatives considered:

- **Demo uuid plus a position.** This needs a second SharePoint column, and it breaks silently
  when someone reorders the playlist.
- **Demo uuid only, counting how many videos carry it.** This cannot tell which chapter is
  missing. It cannot catch two videos linked to the same chapter, and it would undo the
  "one uuid, one video" check.

### 4.2 Sync: keep each demo's videos

In `backend/integrations/consensus_sync.py`, next to `media_from_v1`, a `videos_from_v1`
reads `demosDetails` (14 calls) and gives, per demo uuid,
`videos: [{uuid, name, seconds, position}]`. `build_assets_v2` writes it on each Consensus
record, so it sits in the mirror with the rest (`replace_source_rows`, no `owned/` data).

- If the call fails, the sync does not fail. Each demo keeps the `videos` of the previous mirror
  record, and the sync report says so. A demo with no `videos` known is never hidden.
- Only published demos come back, and the Hub only lists published ones (`is_indexable`), so
  every listed demo has its list.
- The Consensus sync replaces its mirror wholesale on every run, so the first sync after the
  deploy adds `videos` everywhere. There is no mapping version to raise; that exists only for
  the SharePoint sync.

### 4.3 Catalogue: hide only when complete

`consensus_link.link(rows)` (called from `json_repo._build_mirror`) changes from "one claim
hides the demo" to:

1. Map each linked SharePoint video to its recording: a demo uuid is turned into its one video.
2. For each Consensus demo with a video list, mark which positions are linked. Only listed,
   non-GXC SharePoint videos count.
3. If every position is linked, the demo leaves the catalogue. Otherwise it stays and carries
   `sharepoint_progress: {linked, total, chapters: [{position, name, seconds, asset_id|null}]}`.
4. Each linked video carries `consensus_demos: [{id, title, url, position, of}]`. This is a list,
   because a recording can be in more than one demo. It replaces today's single
   `consensus_demo`; the front end reads both during the change.

A demo is **never hidden** when:

- any chapter has no video;
- the demo is advanced or flow;
- its video list is unknown;
- a chapter is linked only by a GXC video, because for anyone without GXC access the chapter
  would vanish.

An Advanced Video Demo (the separate A6 project) that names a playlist's demo uuid still stands
for the whole playlist and hides it, as today.

### 4.4 Old links

`json_repo.renamed_to` already sends a hidden Consensus demo's old link to the video that
claims it. It changes to: the video linked to position 1.

### 4.5 The link picker (a video's page → Manage)

`GET/PUT /api/assets/{id}/consensus-link` in `backend/routers/assets.py`:

- **Single demos** are listed as today. **Playlists** open into their chapters, e.g.
  "Creo 2027 Demonstration Spotlight › 5. Working Your Way, 2:18".
- **Suggestions** add the length: a chapter within 1 s of the video's length ranks high.
  Lengths matched all 16 Fall 2026 videos exactly. This is still only a suggestion; a person
  chooses. Length alone was measured unreliable on 2026-10-09, with about 7 coincidental
  matches within 2 s.
- **Saving** writes the recording uuid to `ConsensusUUID`, as now through Graph with the item's
  eTag, and in the Admin log. The 409 check compares recordings.

### 4.6 What people see

- **Consensus demo not yet complete, for those with Maintain content only:** a SharePoint tab
  beside Details and Manage says "3 of 5 videos on SharePoint" and lists the chapters, each with
  a link to its SharePoint video or "not on SharePoint yet". Nothing on the card or above the
  description (Liwei, 2026-12-01, section 10 point 6).
- **Linked video page:** "Video 5 of 5 in Creo 2027 Demonstration Spotlight", with Create
  DemoBoard for that demo, as today.
- **Admin → Consensus links** (`backend/routers/consensus_links.py`, `consensus_link.overview`):
  - counts by recording: chapters linked of chapters listed, and demos complete;
  - each demo row shows its chapters;
  - two new problems to look at: "a playlist's uuid on a video" (choose the chapter) and
    "recording no longer in Consensus" (the chapter was removed or its video replaced).

### 4.7 When Consensus changes later

| Change in Consensus | What the Hub does at the next sync |
|---|---|
| A chapter is added to a hidden playlist | The playlist comes back with its progress (e.g. 5 of 6). The old link opens it again. |
| A chapter is removed | Its linked video is flagged "recording no longer in Consensus"; the rest may complete the demo. |
| A chapter's video is replaced (new uuid) | The same as removed plus added: flagged, and the demo comes back until it is linked again. |
| Chapters are reordered | Nothing changes, except which video the old link opens (position 1). |
| The demo is unpublished, made private or archived | It leaves the Hub as today. The links are flagged "unknown". |

### 4.8 A chapter uploaded again as its own demo (Elio, 2026-12-01)

The case: a playlist is complete and hidden. Then someone uploads one of its videos to Consensus
again, as a single demo. That demo has a new demo uuid and a new video uuid. Its title follows
the Consensus naming convention. It can be the same file again, or an updated version of the
video.

**Measured 2026-12-01 (686 published demos, read-only).** Existing single demos are named in
one of two ways:

- the chapter's name, e.g. "Creo CSL" for that chapter of "Creo Highlights";
- the playlist's title followed by the chapter's name, e.g. "PTC NEXT - Spring 2026 - Creo
  Demonstration Spotlight Model-Based Definition".

With exactly these two forms (case and punctuation ignored), 30 chapter / single-demo pairs
exist today:

| Pair | Count |
|---|---|
| The same video (same video uuid) | 7 |
| Uploaded again, same length within 1 s | 22 |
| Same name, different length | 1 |

The one with a different length is chapter "PTC Ignition" of the IPE and PTC Ignition
Spotlight (138 s) and Tim Giles' "PTC Ignition" demo (300 s). It is a different video, created
before the playlist. Looser rules match unrelated demos: "the title ends with the chapter
name", or length alone, which gave 660 unrelated pairs.

**Recommended:**

1. **Extend the link; don't move it.** A SharePoint video linked to a chapter also stands for
   every single demo with the same name (one of the two forms) and the same length (within
   1 s). Those leave the Hub too, and the playlist stays complete. This needs no person:
   Admin → Consensus links lists each one so it can be checked (Liwei, 2026-12-01).
2. **Same name but a different length is never automatic.** It may be another video, as with
   PTC Ignition.
   - If it is newer than the SharePoint file, it is probably an updated version. The Consensus
     demo stays listed, because it has the newer content. Admin flags it: "Consensus may have
     a newer version: replace the SharePoint file". Once the SharePoint file is replaced and its
     length matches, point 1 takes over by itself.
   - If it is older, Admin only flags "same name, another video?".
3. **The video page** offers Create DemoBoard from the newest version: the latest `createdAt`
   among the demos the video stands for. It also offers the playlist.
4. **Old links.** A single demo hidden this way opens the SharePoint video.
5. **Dates.** Consensus gives each demo a `createdAt`, but no date per video. For SharePoint the
   Hub compares the video file's last-modified time.
6. **When a title does not follow the convention**, a person adds the uuid by hand.
   `ConsensusUUID` could hold several uuids separated by spaces. Optional; decide at build time.

To build: part of steps 2 (catalogue) and 5 (Admin) in section 6.

## 5. The 17 once built

Linking the 16, each to its chapter (`docs/PTC-NEXT-Fall-2026_consensus-map_2026-12-01.csv`):

| Consensus demo | Rows | Result |
|---|---|---|
| Creo 2027 Demonstration Spotlight | 6, 1, 2, 3, 4 | 5 of 5 → hidden, old link opens row 6 |
| Codebeamer 2027 Demonstration Spotlight | 7, 8, 9 | 3 of 3 → hidden |
| Windchill 2027 Demonstration Spotlight | 10, 12, 13 | 3 of 3 → hidden |
| IPE and PTC Ignition Demonstration Spotlight | 15, 16 | 2 of 2 → hidden |
| PTC Jetstream / ServiceMax / PTC Orbit (single) | 14 / 17 / 18 | hidden, as today |
| none | 11 (Windchill Extensions) | SharePoint only |

While part of a playlist is linked, the Spotlight stays listed with its progress.

## 6. Build steps

1. **Sync:** `videos_from_v1`; `videos` on Consensus records; keep the last known list on
   failure. Tests use a mock Consensus transport.
2. **Catalogue:** the new `link()`, with the never-hide cases; `consensus_demos` on videos;
   `sharepoint_progress` on demos; `renamed_to` follows position 1.
3. **Picker:** chapters in search and suggestions, length in the score, the recording check on
   save. Tests use a mock Graph transport only.
4. **Pages:** progress on the Consensus card and page, the chapter list, "video n of m" on the
   video page (`static/js/hub/detail.js`, `cards.js`).
5. **Admin → Consensus links:** counts by recording, chapters per demo, the two new problems
   (`static/js/admin/consensus_links.js`).
6. **Full test suite**, then a local review with a copy of production data in the scratchpad
   (never the real `data/runtime`).
7. Commit locally. Liwei reviews and says when to push to staging. Smoke test on staging. The
   production swap is Liwei's.
8. After the swap, link the 16 on production through the Manage tab and check:
   - the 7 demos leave the Hub;
   - their old links open the right video;
   - Admin → Consensus links shows 16 of 16.

Nothing in testing writes to SharePoint, Graph or Consensus. Reading `demosDetails` is a read
call.

## 7. Risks

- **The call is an old V1 report.** If Consensus changes or retires it, the Hub keeps the last
  known lists and hides nothing new. Worth asking Consensus whether V2 offers the same list.
- **Chapter video uuids may change when a playlist is edited** (not checked). Then the link
  shows a problem and the playlist comes back. Nothing is lost, but someone has to link again.
- **One more call per sync** (14 pages). The 2026-12-01 probe completed without errors, but
  its time was not measured.

## 8. Not in this plan

- Linking anything other than a video, such as a kit.
- Advanced Video Demos (A6 project), which are unchanged.
- Hiding a demo that has non-video chapters.
- Linking automatically by length without a person choosing.

## 9. Questions for Elio

1. Is the rule right: a Consensus playlist leaves the Hub only when every chapter is linked?
   Or should a playlist stay listed for good, as the place to create a DemoBoard?
2. Should a link record the recording (recommended, section 4.1) rather than the demo?
3. Should a playlist with a non-video chapter, or a chapter only on GXC, ever leave the Hub?
   (Recommended: never.)
4. Who links: the Manage tab per video, or should Admin → Consensus links also offer to link a
   whole playlist at once from the length matches, with a person confirming each one?
5. Does Elio know whether Consensus keeps a chapter's video uuid when the playlist is edited,
   and whether V2 has the chapter list?
6. Should the Fall 2026 Spotlights be linked as soon as this ships, or kept as they are for
   PTC NEXT?

## 10. Built 2026-12-01: what changed while building

Checked on a scratchpad copy of the 2026-11-28 production snapshot, with the 2026-12-01
`demosDetails` probe added and preview videos linked to Spring 2026 chapters (the Fall 2026
playlists are not in that snapshot):

- Creo Spring 2026 Spotlight with 2 of 11 chapters linked: listed, "2 of 11 videos on
  SharePoint" and the chapter list on its SharePoint tab.
- Codebeamer Spring 2026 Spotlight with 4 of 4 linked: hidden; its old link opens the video of
  chapter 1. The re-uploads named "<playlist> <chapter>" with the same length were hidden with
  it.

Changes against sections 4.5 and 4.8:

1. **A re-upload must also be in the same language.** Consensus's language versions of the
   Spring 2026 Spotlights (Japanese, German, French, Italian, Chinese) keep the English chapter
   names and lengths, but they are other videos (0 shared video uuids). The picker suggests only
   demos in the video's own language; a search still finds the others.
2. **Chapter names in suggestions.** A chapter name counts as "in the title" only when it has
   three words or more, or two with the same length. One word ("Introduction") never does.
   Otherwise "Introduction to Chalk" was suggested "Introduction to Codebeamer › 1. Introduction",
   and "Codebeamer AI Search Assistant" the chapter "AI Assistant".
3. **Not covered, on purpose:**
   - A single demo whose name follows neither form stays listed. Example: "PTC NEXT - Spring 2026 -
     Codebeamer Demonstration Spotlight Streams" for the chapter "Codebeamer Streams".
   - Sub-playlists built from re-uploaded copies stay listed until their own chapters are linked.
     Example: "... Creo Demonstration Spotlight AI", 3 chapters.
   - Matching chapters across playlists by name and length would also match the language
     versions: 508 such pairs (2026-12-01).
4. **Admin → Consensus links** takes about 5 s on its first load against this snapshot (32 s
   before tightening the suggestions); later loads 0.1 s.
5. A link to a playlist's own uuid is refused by the picker (422) and flagged "A whole playlist" in
   Admin. The "multiple uuids in one column" fallback (4.8 point 6) was not built.
6. **The progress moved to a SharePoint tab (Liwei, after the local review).** It was first
   shown to everyone, above the description ("2 of 11 videos on SharePoint" and the chapter
   list) and as a "2/11 on SharePoint" pill on the card, which would confuse people. It is now a
   third tab beside Details and Manage, only for those with Maintain content (the same people
   who see Manage and link videos); the card pill is gone for everyone. "Video n of m in
   <playlist>" on a linked video's page stays, for everyone. The API still returns
   `sharepoint_progress`; it is not secret.
7. **A playlist one link covers whole counts all its chapters (staging, 2026-12-02).** The
   Spring 2026 Codebeamer Spotlight, covered by an Advanced Video Demo, showed "complete" in
   Admin beside 4 chapters not linked, and 0 recordings linked. Each chapter without its own
   SharePoint video now shows the Advanced Video Demo (or the old whole-demo link) as its link.
