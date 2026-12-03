# 计划：SharePoint 视频与多视频 Consensus demo 的链接

2026-12-01 为 Liwei 与 Elio 的讨论准备。2026-12-01 Liwei 与 Elio 确认了规则，并补充了一种情况：
章节视频又被单独上传成一个 demo（见 4.8）。**2026-12-01 已开发，本地提交，未推送。** 开发中的调整见第 10 节。英文版：`docs/consensus-playlist-links-plan-2026-12-01.md`。讨论记录和第一次
探测：`docs/consensus-playlist-links-2026-12-01.md`。

## 1. 为什么要做

以后 demo 视频都上传到 SharePoint，Hub 展示 SharePoint 的那一份。同一段录像往往在 Consensus 里也有：
有时是一个独立的 demo，更多时候是某个播放列表（"Demonstration Spotlight"）里的一个章节。
PTC NEXT Fall 2026 这次上传就暴露了这个问题：

- 2026-12-01 上传了 17 个视频到 SharePoint；
- 其中 16 个是 7 个 Consensus demo 里的章节：
  - 4 个播放列表：Creo 5 个章节，Codebeamer 3 个，Windchill 3 个，IPE and PTC Ignition 2 个；
  - 3 个单视频 demo：PTC Jetstream、ServiceMax、PTC Orbit。
- "Customize Without Compromise (Windchill Extensions)" 不在任何 demo 里。

现在的逻辑（`backend/services/consensus_link.py`）是：一个视频链接后，整个 Consensus demo 就从 Hub 隐藏，
它的旧 Hub 链接改为打开这个视频。这对单视频 demo 是对的，对播放列表就不对了：链接 Creo 的一个章节，
整个 Spotlight 就被隐藏，另外 4 个章节就找不到入口了。开发完成之前，17 个视频保持不链接，两边都会显示。

## 2. 规则（与 Liwei 讨论确定，2026-12-01）

1. Consensus demo 里的**每一个**视频都链接到 SharePoint 视频后，这个 demo 才从 Hub 隐藏。单视频 demo 就是
   只有一个视频的情况，行为和现在一样。
2. 隐藏之后，它的旧 Hub 链接打开链接到**第一个**章节的那个 SharePoint 视频（那个视频自己的页面）。
3. 没链接齐之前两边都显示。Consensus demo 上标注进度，例如"5 个视频中 3 个已在 SharePoint"。
   Admin → Consensus links 按视频计数。
4. 已链接视频的页面照常提供它的 Consensus demo（Create DemoBoard 用 demo 的 uuid）。

## 3. Consensus 能提供什么（2026-12-01 实测，只读）

V1 的报表接口 `POST /api/reports/v1.0/demosDetails` 会返回每个已发布的 demo 和它包含的视频。代码里已经有这个接口：
`backend/integrations/consensus.py` 的 `PATHS["demos_details"]`，并且列为只读调用。
现在的同步用 V2 `demos/search` 取 demo 列表，用 V1 `demo/search` 取缩略图，两者都拿不到章节。

| 2026-12-01 实测 | 数值 |
|---|---|
| 返回的已发布 demo | 686 个，14 页，每页 50（每页 100 会被拒绝） |
| 其中公开、已发布、未归档（Hub 可以显示的） | 512 个：单视频 399，播放列表（standard）106，advanced 5，flow 2 |
| 这 106 个播放列表的章节数 | 共 588 个，每个列表 1 到 16 个 |
| 所有章节都没有视频的播放列表 | 16 个 |
| 部分章节没有视频的播放列表 | 4 个 |
| 没有视频的单视频 demo | 2 个 |
| 同一段录像出现在多个可显示 demo 里 | 17 段（例如 4 个 "Creo BMX Use Case" demo，同时也是 "Creo Behavioral Modelling Extension - Use cases" 的 4 个章节） |
| Fall 2026 的 16 段录像出现在其他 demo 里 | 没有 |

各类型返回的内容：

- **single**：`mainVideo` {`videoUuid`, `duration`}。
- **standard**（播放列表）：`features` 按顺序排列，每项是 {`name`, `longVideoUuid`, `longVideoDuration`}，
  可选 `shortVideoUuid` / `shortVideoDuration`。大多数播放列表还有 `mainVideo`，通常就是第一个章节的视频。
  计数以章节为准。
- **advanced** 和 **flow**：没有自己的视频列表。保持现状：不会被 SharePoint 视频隐藏。

上面的 512 是 V1 的数字。2026-12-01 生产环境 Admin → Consensus links 显示 459 个，那是去掉已剥离产品、
已退役、已隐藏的 demo 之后的数字。两个数字统计的范围不同。

未检查：V2 是否有同样的章节列表（工作站上没有有效的 V2 token）；在 Consensus 里编辑播放列表后，
章节的视频 uuid 会不会变。

## 4. 方案

### 4.1 链接记录什么：录像本身

**推荐做法。** 视频文件夹的 `ConsensusUUID` 列记录**录像**的 uuid，也就是章节的 `longVideoUuid`，
或单视频 demo 的 `mainVideo.videoUuid`。单视频 demo 自己的 uuid 仍然接受（和现在一样），按它唯一的那段录像处理。
Hub 再去找包含这段录像的所有 demo。

- "全部链接齐"能精确判断。Hub 知道每个视频是哪个章节，所以能显示缺的是哪几个。
- 在 Consensus 里调整章节顺序不受影响。
- 一个视频对应一段录像。现有的"同一个 uuid 不能给第二个视频"（409）的检查照样成立。
- 同一段录像在两个 demo 里时，两边都算（BMX 的情况）。一个 SharePoint 视频可以同时补齐一个单视频 demo
  和某个播放列表的一个章节。
- 不需要新的 SharePoint 列，也没有旧数据要迁移：2026-11-29 生产环境每个文件夹的这一列都是空的，
  2026-12-01 Admin → Consensus links 显示 0 个链接。

考虑过的其他做法：

- **demo uuid 加位置：** 需要第二个 SharePoint 列，而且有人调整播放列表顺序时会悄悄出错。
- **只记 demo uuid，数有几个视频带它：** 不知道缺的是哪个章节，发现不了两个视频链到同一个章节，
  还要取消"一个 uuid 一个视频"的检查。

### 4.2 同步：保存每个 demo 的视频

在 `backend/integrations/consensus_sync.py` 里，`media_from_v1` 旁边加一个 `videos_from_v1`：读取 `demosDetails`
（14 次调用），按 demo uuid 给出 `videos: [{uuid, name, seconds, position}]`。`build_assets_v2` 把它写到每条 Consensus
记录上，和其他字段一起放在 mirror 里（`replace_source_rows`，不涉及 `owned/`）。

- 调用失败时同步本身不算失败。每个 demo 沿用上一次 mirror 记录里的 `videos`，同步报告里注明。
  不知道视频列表的 demo 一律不隐藏。
- 接口只返回已发布的 demo，而 Hub 也只显示已发布的（`is_indexable`），所以每个显示的 demo 都有视频列表。
- Consensus 同步每次都整体替换它的 mirror，所以部署后第一次同步就会给所有 demo 加上 `videos`。
  不需要改映射版本，映射版本只有 SharePoint 同步才有。

### 4.3 目录：链接齐才隐藏

`consensus_link.link(rows)`（由 `json_repo._build_mirror` 调用）从"一个链接就隐藏"改为：

1. 每个已链接的 SharePoint 视频换算成录像：如果填的是 demo uuid，就换成它唯一的视频。
2. 对每个有视频列表的 Consensus demo，标出哪些位置已链接。只有正在显示、非 GXC 的 SharePoint 视频才算。
3. 所有位置都链接了，demo 才离开目录。否则保留，并带上
   `sharepoint_progress: {linked, total, chapters: [{position, name, seconds, asset_id|null}]}`。
4. 每个已链接的视频带上 `consensus_demos: [{id, title, url, position, of}]`。用列表是因为一段录像可能在多个 demo 里。
   它取代现在单个的 `consensus_demo`，过渡期间前端两个都读。

以下情况 demo **永远不隐藏**：

- 有章节没有视频；
- advanced 或 flow 类型；
- 视频列表未知；
- 某个章节只被 GXC 视频链接（没有 GXC 权限的人会看不到这个章节）。

Advanced Video Demo（A6 的另一个项目）如果填了播放列表的 demo uuid，仍然代表整个播放列表并隐藏它，和现在一样。

### 4.4 旧链接

`json_repo.renamed_to` 现在会把已隐藏 Consensus demo 的旧链接转到认领它的视频。改为：转到链接了第 1 个位置的视频。

### 4.5 链接选择器（视频页面 → Manage）

`backend/routers/assets.py` 里的 `GET/PUT /api/assets/{id}/consensus-link`：

- **单视频 demo** 照常列出；**播放列表**展开成章节，例如
  "Creo 2027 Demonstration Spotlight › 5. Working Your Way, 2:18"。
- **建议**加上时长：与视频时长相差 1 秒以内的章节排在前面。Fall 2026 的 16 个视频时长全部精确对上。
  但这仍然只是建议，由人来选：2026-10-09 实测过只靠时长不可靠，2 秒以内的巧合约 7 个。
- **保存**时把录像 uuid 写进 `ConsensusUUID`：和现在一样通过 Graph、带 eTag，记入 Admin 日志。409 检查改为比较录像。

### 4.6 用户看到的变化

- **未链接齐的 Consensus demo（只给有 Maintain content 权限的人看）**：在 Details 和 Manage 右边的
  SharePoint tab 里显示"5 个视频中 3 个已在 SharePoint"，并列出各章节：每个章节链到它的 SharePoint
  视频，或显示"尚未上传到 SharePoint"。卡片上和描述上方都不显示（Liwei，2026-12-01，见第 10 节第 6 条）。
- **已链接视频的页面**：显示"Creo 2027 Demonstration Spotlight 的第 5 / 5 个视频"，Create DemoBoard 照旧。
- **Admin → Consensus links**（`backend/routers/consensus_links.py`、`consensus_link.overview`）：
  - 按录像计数：已链接章节数 / 显示中的章节总数，以及已链接齐的 demo 数；
  - 每个 demo 行显示它的章节；
  - 新增两类需要处理的问题："视频上填的是播放列表的 uuid"（需要选具体章节），
    "录像已不在 Consensus"（章节被删除或视频被替换）。

### 4.7 Consensus 之后有变化时

| Consensus 里的变化 | 下次同步后 Hub 的处理 |
|---|---|
| 已隐藏的播放列表新增一个章节 | 播放列表重新出现，显示进度（例如 6 个中 5 个），旧链接重新打开它 |
| 删除一个章节 | 链到它的视频标记为"录像已不在 Consensus"；其余章节可能因此链接齐 |
| 替换某章节的视频（新 uuid） | 等同于删除加新增：标记问题，demo 重新出现，直到重新链接 |
| 调整章节顺序 | 不受影响；只有旧链接打开哪个视频（第 1 个位置）会跟着变 |
| demo 取消发布、设为私有或归档 | 和现在一样离开 Hub；相关链接标记为 "unknown" |

### 4.8 章节视频又被单独上传成一个 demo（Elio，2026-12-01）

情况是这样的：一个播放列表已经链接齐并隐藏，之后有人把其中一个视频在 Consensus 里又单独上传，成为一个单视频 demo。
它有新的 demo uuid 和新的视频 uuid，标题遵循 Consensus 的命名规则。重新上传的可能是同一个文件，也可能是这个视频的更新版本。

**2026-12-01 实测（686 个已发布 demo，只读）。** 现有的单视频 demo 有两种命名方式：

- 和章节名相同，例如 "Creo Highlights" 里的章节 "Creo CSL"；
- 播放列表标题加章节名，例如 "PTC NEXT - Spring 2026 - Creo Demonstration Spotlight Model-Based Definition"。

只按这两种形式匹配（忽略大小写和标点），目前共有 30 对"章节 / 单视频 demo"：

| 情况 | 数量 |
|---|---|
| 同一段视频（视频 uuid 相同） | 7 |
| 重新上传，时长相差 1 秒以内 | 22 |
| 名字相同，时长不同 | 1 |

时长不同的那一对，是 IPE and PTC Ignition Spotlight 的章节 "PTC Ignition"（138 秒）和 Tim Giles 的 "PTC Ignition" demo
（300 秒）。它们是两段不同的视频，Tim 的那个比播放列表创建得更早。更宽松的规则会匹配到不相关的 demo：
例如"标题以章节名结尾"，或者只看时长（会匹配出 660 对不相关的）。

**建议：**

1. **补充链接，不转移链接。** 链接到某个章节的 SharePoint 视频，同时代表所有同名（符合上面两种形式之一）且时长相差
   1 秒以内的单视频 demo。这些 demo 也会离开 Hub，播放列表仍然算链接齐。这一步不需要人工处理，
   但会在 Admin → Consensus links 里逐个列出，方便检查（Liwei，2026-12-01）。
2. **名字相同但时长不同，不自动处理。** 它可能是另一段视频，就像 PTC Ignition。
   - 如果它比 SharePoint 文件新，很可能是更新版本。这个 Consensus demo 继续显示，因为它的内容更新。
     Admin 页提示"Consensus 可能有更新的版本：请替换 SharePoint 文件"。SharePoint 文件替换后时长对上了，第 1 条就会自动生效。
   - 如果它比 SharePoint 文件旧，Admin 页只提示"名字相同，是否是另一段视频？"。
3. **视频页面**的 Create DemoBoard 使用最新的版本，也就是它所代表的 demo 中 `createdAt` 最晚的那个。播放列表也照常提供。
4. **旧链接。** 以这种方式隐藏的单视频 demo，旧链接打开这个 SharePoint 视频。
5. **日期。** Consensus 只给每个 demo 一个 `createdAt`，没有每个视频的日期。SharePoint 这边比较的是视频文件的最后修改时间。
6. **标题不符合命名规则时**，由人手动添加 uuid。`ConsensusUUID` 可以存多个 uuid，用空格分开。这一条可选，开发时再定。

开发上，这部分属于第 6 节的第 2 步（目录）和第 5 步（Admin）。

## 5. 开发完成后这 17 个视频的结果

16 个视频各自链接到对应章节（`docs/PTC-NEXT-Fall-2026_consensus-map_2026-12-01.csv`）：

| Consensus demo | 行号 | 结果 |
|---|---|---|
| Creo 2027 Demonstration Spotlight | 6, 1, 2, 3, 4 | 5/5 → 隐藏，旧链接打开第 6 行 |
| Codebeamer 2027 Demonstration Spotlight | 7, 8, 9 | 3/3 → 隐藏 |
| Windchill 2027 Demonstration Spotlight | 10, 12, 13 | 3/3 → 隐藏 |
| IPE and PTC Ignition Demonstration Spotlight | 15, 16 | 2/2 → 隐藏 |
| PTC Jetstream / ServiceMax / PTC Orbit（单视频） | 14 / 17 / 18 | 隐藏，和现在一样 |
| 无 | 11（Windchill Extensions） | 只有 SharePoint 版本 |

播放列表只链接了一部分时，Spotlight 继续显示并标注进度。

## 6. 开发步骤

1. **同步：**
   - 加 `videos_from_v1`，Consensus 记录带上 `videos`；
   - 调用失败时保留上次的列表；
   - 测试用模拟的 Consensus 传输层。
2. **目录：**
   - 新的 `link()`，含"永不隐藏"的情况；
   - 视频带 `consensus_demos`，demo 带 `sharepoint_progress`；
   - `renamed_to` 指向第 1 个位置。
3. **选择器：**
   - 搜索和建议里加入章节，评分加入时长；
   - 保存时按录像检查；
   - 测试只用模拟的 Graph 传输层。
4. **页面：** Consensus 卡片和页面的进度、章节列表，视频页面的"第 n / m 个视频"
   （`static/js/hub/detail.js`、`cards.js`）。
5. **Admin → Consensus links：** 按录像计数、每个 demo 的章节、两类新问题（`static/js/admin/consensus_links.js`）。
6. **跑完整测试**，然后在本地用 scratchpad 里的一份生产数据副本检查（不用真正的 `data/runtime`）。
7. **提交与部署：**
   - 本地提交；
   - Liwei 检查后决定何时推送到 staging；
   - staging 跑 smoke test；
   - 生产 swap 由 Liwei 操作。
8. **swap 之后：** 在生产环境通过 Manage 页链接这 16 个视频，然后检查：
   - 7 个 demo 离开 Hub；
   - 旧链接打开正确的视频；
   - Admin → Consensus links 显示 16/16。

测试过程中不会写入 SharePoint、Graph 或 Consensus。读取 `demosDetails` 是只读调用。

## 7. 风险

- **用的是 V1 的旧报表接口。** 如果 Consensus 修改或停用它，Hub 会沿用最后一次的列表，不会再新隐藏任何 demo。
  值得问一下 Consensus，V2 有没有同样的列表。
- **编辑播放列表后章节视频 uuid 可能会变**（未检查）。那样链接会显示为问题，播放列表重新出现。
  不会丢东西，但需要有人重新链接。
- **每次同步多一组调用**（14 页）。2026-12-01 的探测没有出错，但没有计时。

## 8. 不在本计划内

- 链接视频以外的内容（例如 kit）。
- Advanced Video Demo（A6 项目），保持不变。
- 隐藏含非视频章节的 demo。
- 不经人确认、只按时长自动链接。

## 9. 需要和 Elio 确定的问题

1. 规则是否合适：播放列表的每个章节都链接后才离开 Hub？还是播放列表永远保留，作为创建 DemoBoard 的入口？
2. 链接记录录像（推荐，见 4.1），而不是记录 demo，是否同意？
3. 含非视频章节、或某章节只有 GXC 版本的播放列表，是否允许离开 Hub？（建议：不允许。）
4. 由谁来链接：每个视频在 Manage 页单独链接？还是 Admin → Consensus links 也提供按时长匹配、
   一次链接整个播放列表的功能（每项由人确认）？
5. Elio 是否知道：编辑播放列表后 Consensus 是否保留章节的视频 uuid；V2 有没有章节列表？
6. Fall 2026 的 Spotlight 是开发完成后马上链接，还是 PTC NEXT 期间保持现状？

## 10. 2026-12-01 开发完成：开发中的调整

在 scratchpad 里用 2026-11-28 生产快照的副本检查：补上 2026-12-01 `demosDetails` 探测到的视频列表，并把几个预览视频链接到
Spring 2026 的章节（快照里还没有 Fall 2026 的播放列表）：

- Creo Spring 2026 Spotlight 链接了 11 个章节中的 2 个：继续显示，SharePoint tab 里显示"2 of 11 videos on SharePoint"和章节列表。
- Codebeamer Spring 2026 Spotlight 4 个章节全部链接：已隐藏，旧链接打开第 1 个章节对应的视频。
  按"播放列表标题 + 章节名"命名、时长相同的重新上传版本也一起隐藏了。

相对第 4.5 节和第 4.8 节的调整：

1. **重新上传版本还必须语言相同。** Spring 2026 Spotlight 的各语言版本（日、德、法、意、中）章节名和时长都与英文版相同，
   但用的是不同的视频（视频 uuid 0 个相同）。选择器只推荐与视频同语言的 demo，搜索仍能找到其他语言的。
2. **建议里的章节名。** 章节名有三个词或以上，或者两个词且时长相同，才算"出现在标题里"；只有一个词的（如 "Introduction"）
   不算。否则 "Introduction to Chalk" 会被推荐 "Introduction to Codebeamer › 1. Introduction"，
   "Codebeamer AI Search Assistant" 会被推荐章节 "AI Assistant"。
3. **有意不处理的情况：**
   - 名字不符合两种形式的单视频 demo 继续显示。例如章节 "Codebeamer Streams" 对应的
     "PTC NEXT - Spring 2026 - Codebeamer Demonstration Spotlight Streams"。
   - 用重新上传的视频组成的子播放列表，在它自己的章节被链接之前继续显示。例如 "... Creo Demonstration Spotlight AI"，3 个章节。
   - 跨播放列表按名字和时长匹配章节，会把各语言版本也匹配上：共 508 对（2026-12-01）。
4. **Admin → Consensus links** 用这份快照第一次加载约 5 秒（收紧建议之前是 32 秒），之后 0.1 秒。
5. 选择器拒绝链接播放列表本身的 uuid（422），Admin 页标记为"A whole playlist"。4.8 第 6 条（一列存多个 uuid）没有开发。
6. **进度移到 SharePoint tab（Liwei 本地查看后决定）。** 最初所有人都能看到：描述上方显示
   "2 of 11 videos on SharePoint"和章节列表，卡片上有"2/11 on SharePoint"标签，容易让人困惑。现在改成
   Details 和 Manage 右边的第三个 tab，只有 Maintain content 权限的人能看到（也就是能看到 Manage、
   负责链接视频的人）；卡片标签对所有人都去掉了。已链接视频页面上的"Video n of m in <playlist>"保留，
   所有人可见。API 仍然返回 `sharepoint_progress`，这不是敏感信息。
7. **整体链接的播放列表，所有章节都算已链接（staging，2026-12-02）。** Spring 2026 Codebeamer Spotlight
   由一个 Advanced Video Demo 整体链接，Admin 里显示"已完成"，但 4 个章节都是未链接，已链接录像数为 0。
   现在没有单独 SharePoint 视频的章节，会显示这个 Advanced Video Demo（或旧的整体链接）作为它的链接。
