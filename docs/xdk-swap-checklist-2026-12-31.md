# XDK: swap and first kits on production (checklist)

Written 2026-12-31. Status: **agreed; only the partner setting is open (section 2).** Done so far: the first two lines of section 3.
General swap steps, sign-in checks and rollback stay in `SWAP-CHECKLIST.md`; this page holds only what is new.

> 中文导读：先补齐小功能 → 在 staging 验收 → swap（XDK 开关保持关）→ 完整同步 → 整理 6 个文件夹并把
> Demo Type 改成 XDK → 填启动链接 → 检查 → 最后才打开开关。**Demo Type 一定要在 swap 之后改**：
> 两个环境读同一个 SharePoint，现在的 production 不认识 XDK，提前改的话那几个 demo 会从 production 消失。

## 1. Where things stand (read 2026-12-31)

- Production v2026.3.259, no XDK. Staging v2026.3.265. No new setting to add; two new pinned packages (mammoth, cobble).
- Production lists all six as LDKs, customer facing, not closed to partners, with 0 views and 0 downloads recorded.
  By the Hub's rules partners can open them there; not tried with a partner account.

| Folder in Demo Catalog | App build | Where it is now | Also there |
|---|---|---|---|
| Bobcat - XDP | 6.0 GB | top | interactive script (7.6 MB), README, thumbnail |
| AI Overview - XDP | 8.1 GB | top | README, thumbnail |
| Hill Helicopters - XDP | 23.1 GB | top | README, thumbnail |
| Lamborghini - XDP | 10.9 GB | `4K ONLY/` | README, "XDP Note.txt", thumbnail |
| E&HT ADAS - XDP | 0.3 GB | `4K ONLY/` | README, "XDP Note.txt", thumbnail |
| Software-Defined Vehicle (SDV) - XDP | 0.7 GB | `4K ONLY/` | README, "XDP Note.txt", thumbnail |

"XDP Note.txt": the app needs a 4K display. Bobcat's Word script, two videos and 24 clips are only in "Bobcat - XDK Test".

## 2. Decided (Liwei, 2026-12-31)

1. Partners: not now. They may get complete kits later, to view and download, if Sebastian wants it. How: **open**.
   Proposed: the PTC Only setting every other demo has, on by default for an XDK and lifted kit by kit; the launch
   link stays hidden from partners. Not needed for the swap.
2. The other five have no launch link and nothing beyond their name and app files.
3. Bobcat: the folder "Bobcat - XDP" becomes the real kit; "Bobcat - XDK Test" is deleted afterwards.
4. The switch is turned on only after Christian's reply and Sebastian's files, or once Sebastian is back (week of
   2027-01-04). Until then it stays off, also after the swap.

## 3. Before the swap (staging)

- [x] App-only kit page: the App group open when it is the only one (70b252a, local).
- [x] User guide: XDKs named and explained, only for people who can see them (70b252a, local).
- [ ] Full test suite green; pushed; smoke test; the two changes looked at on staging.
- [ ] Christian's review of the test kit answered.
- [ ] Production `owned/` backed up and usage totals noted (`SWAP-CHECKLIST.md`, steps 7 and 7a).

## 4. Swap (Liwei)

- [ ] Swap staging and production in the Azure Portal.
- [ ] Sign-in enforced on both; production answers the new version; redeploy the same commit to staging
      (`SWAP-CHECKLIST.md`, steps 9 to 11).
- [ ] Production: Admin, XDKs switch is there and **off**.
- [ ] Production: a full SharePoint sync. "Bobcat - XDK Test" then shows to Administrators and Team Member, as a preview.

## 5. The six folders (SharePoint, after the swap)

Files are moved inside SharePoint, so no build is uploaded again.

- [ ] Every kit: the build, README and 4K note into `app/`; "4K display needed" in the description of the three.
- [ ] Bobcat: script zip into `Interactive script (HTML)/`; the Word script, videos and `clips/` copied from the test
      kit; one preview video ticked (the test kit has two ticked).
- [ ] Demo Type "Experiential Demo Kit" on all six. From here until the switch is on, ordinary staff do not see them.
- [ ] Sync production and staging.

## 6. Check on production, then open

- [ ] Bobcat's launch link entered (Manage tab; per environment, by Liwei); the other five have none. Linked demos entered, where wanted.
- [ ] Bobcat: thumbnail, preview video, Launch, Presenter view with 24 clips, files in groups, the build downloads.
- [ ] The five: thumbnail, App group with build and README, no empty section, no Presenter view button.
- [ ] A partner preview (Admin, view as) finds none of the six.
- [ ] "Bobcat - XDK Test" deleted, so there is one Bobcat.
- [ ] Switch on. Check as an ordinary PTC employee (view as): six XDKs listed.

## 7. When the missing files arrive

- [ ] Add them to the same folder in SharePoint: script zip in `Interactive script (HTML)/`, clips in `clips/`, videos and
      Word script at the top. The kit keeps its link, and the app build is not sent again.
- [ ] Preview video and picture: Edit on the Details card. Then a sync (two scheduled a day, or by hand in Admin).
- [ ] Presenter view plays every clip.

Deleting and creating the kit again also works but sends the build again: at the 5.7 MB/s measured on 2026-12-31,
Hill Helicopters' 23.1 GB takes about 68 minutes.

## 8. If something is wrong

- Only the XDKs: switch off. Nothing else changes.
- The whole build: swap back, **and** set the six Demo Types back to "Live Demo Kit"; the old build skips the XDK type.
