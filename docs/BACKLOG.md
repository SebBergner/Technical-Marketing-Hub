# Technical Marketing Hub — 待办清单

更新于 2026-11-18（11/17 周会后的改动见 "11/17 周会之后" 一节；以下第一行是 10/30 的旧状态：staging v2026.3.168，production 仍是 v2026.3.123；第 1–3 周、"去掉审核"、Seb 的 8 项 High、GXC、权限合并和技术债都已上 staging，等下周切换）。来源：9/2–10/7 的会议笔记、管理层 10/02 的六项要求、
Serge / Seb / Elio 的意见、2026-10-16 的全面代码扫描、FY27 Summit 的 Hub 讨论（10/20 那周）、
Serge 10/23 的会议，以及常见内部内容门户的做法。

每一项写明：**来源**、**现状**、**做法**、**要先定的事**、**工作量**、**依赖**。
工作量是粗估，按"开发 + 测试 + 上 staging"计。

SharePoint 里的数据清理（kit 日期、Demo Type、标错的 LDK/VDK、旧版 VM）由团队负责，
不在本清单内，见文末。

---

## 团队效率（2026-11-11 Liwei 定）

### 先做
1. **Swap 后自动冒烟测试**：swap 之后跑一遍只读检查，包括版本号、资产总数和各类型数量、搜索、产品下拉、User guide 视频等，两分钟内出报告。Liwei 提供一个 API token。
2. **内容管理页**：从 Admin 里分出来，单独成一页，专门放和内容有关的管理工具：
   - 内容健康检查：没有 Demo Type、缺 Product/Segment、旧产品名、空文件夹、文件放在库的根目录、重复的压缩包，并按 Demo Owner 列出；
   - 搜不到的报告：结果为 0 或很少的搜索词；
   - 现在的 Content to review 等。

3. ~~**Hub 搜索支持前缀和容错**~~（11/12 已做：按 production 的 586 次搜索计算，0 结果从 25% 降到 15%。以下为原计划）：Content health -> Searches 的数据显示，很多"搜不到"其实是词没打完或拼错，比如 lambo（Lamborghini，30 天 12 次）、Jestream（Jetstream）、asso/assoc（Associativity）、automotiv。做法：
   - 单个词时允许前缀匹配，至少 4 个字母；
   - 允许错一个字母，至少 5 个字母；
   - 排序时完全匹配优先；
   - 用 production 的搜索记录对比改动前后的 0 结果比例。

### My Hub（11/12 Liwei 定，替代原 A3 / "My page"）
- **第 1 期（11/12 已做，本地）**：侧边栏最上方新增 "My Hub"（#/me），只有本人能看到。包括：
  - Recently viewed：最近看过的 20 个，partner 也有；
  - Favorites：卡片右上角和 demo 页标题旁都有星标；
  - My requests：从 Demo Requests 列表按 Requester 读回状态，6 个状态依次是 New、Triaged、Scoped、In production、Delivered、Declined；交付后显示 DeliveredAsset；
  - My feedback：从 Get help 搬过来；
  - My demos：Create New Demo 页面只保留"等你处理"的条目。
- **第 2 期（11/12 已做，只上 staging，不 swap）**：播放列表。
  - demo 页的 Save 菜单：可以选 Favorites 和自己的播放列表，也能直接新建；
  - My Hub 里的 My playlists，带封面；
  - 播放列表页 #/playlist/…：自己的列表可以改名、排序、移除、删除；Copy link 分享；别人的列表可以 Save a copy；看不到的 demo 只显示数量；
  - partner 和地址不会作为创建者名字显示。
- **11/12 补充（只上 staging）**：
  - 表格视图加星标列；
  - My feedback 在状态还是 Open 时可以 Edit，Hub Tasks 那一行会注明 "Edited by its sender"；
  - My requests 不能修改（团队可能已经在做），但可以 "Add a note"：写进 Demo Requests 的 Notes 列，带日期和署名，追加在原有内容后面；Delivered 或 Declined 之后不能再加（Liwei 定）；
  - My demos 不变，在 demo 页用 metadata edit。
- **第 3 期**：设置区，包括 S1 新内容邮件订阅等。**11/13 Liwei 定：先不做，等 Seb 的意见**（频率、订阅名单存哪里、partner 能否订阅、发信账号，见 S1）。设置区目前只有 S1 这一项，所以第 3 期整体押后。
- **My Hub 收尾（11/13）**：第 1、2 期和 11/12 补充，加上 Favorites 搜索、列表 Show all、User Guide 的 My Hub 一步、What's new 弹窗（每天最多一次，Don't show again），**11/13 已 swap 到 production（v2026.3.211）**；staging 已重新部署同一版本。swap 后检查：两边匿名都跳登录，冒烟 0 失败，使用量和 swap 前一致（views 1339、downloads 634）。剩下：在 production 编辑一条自己的 Open 反馈，确认 Hub Tasks 那一行写了 "Edited by its sender"（staging 没接 Hub Tasks，没测过）；如果在 staging 给真实请求加过测试备注，到 Demo Requests 删掉。Demo Video 改名迁移现在可以做了（等 Christine 的表）。

### 要先和 IT 沟通
- **AI 补全 metadata 和搜索**：上传时根据标题、描述和视频转录，建议 Product、Segment、Video Type 和关键词；按视频内容搜索。要先确认公司的 AI 使用政策和数据流向（Azure OpenAI / Copilot）。
- **Teams 里搜 Hub**：消息扩展或机器人，在对话里输入关键词就返回 demo 卡片。要 IT 允许发布 Teams 应用。

### 暂不做
- 每周新内容推送：新内容还不多。
- 内容到期提醒：暂时不需要。

---

## 11/17 周会之后（11/17–11/18，都已上 staging，v2026.3.218；production 仍是 v2026.3.211）

来源：11/17 的 TMH 每周反馈会（Seb、Elio、Liwei）。交接文档：`docs/HANDOVER-meeting-2026-11-17-changes.md`、`docs/HANDOVER-view-overlap-bugs-2026-11-17.md`（本地，未提交）。

### 已做
| 项 | 提交 | 说明 |
|---|---|---|
| 最近看过只留 10 个（Seb、Elio） | `8620cfd` | 旧文件读取时就截到 10 个 |
| 星标 = 收藏，Save 按钮只管播放列表（Seb） | `be2214f` | 按钮和提示都不再提 Favorites |
| 收藏卡片上直接加入播放列表（Seb） | `fba010f`、`fde737e` | 每张收藏卡片有 + 按钮，打开和 demo 页同一个菜单；按钮显示该 demo 是否已在某个列表里；partner 也能用 |
| `GET /api/v1/search`，给 Growth OS 用（Seb；Liwei 负责） | `0dc4062` | 文档 `docs/search-api.md`；用 API token 调用；按调用者的权限返回；不记入 Search insights |
| 两个整页同时出现在屏幕上 | `bcce27b` | `static/js/hub/views.js` 把所有整页只列一处（`closeOtherViews`），路由、申请表、`exitOverlays`、`openAssetDetail` 都调它；以后加页面只改这一处；浏览器里验过 209 次切换，Back 正常 |
| My Hub 改名 **My TMH**（会上定的名字） | `3cc44bb` | 只改界面文字；`#/me` 地址、`my_hub` 标识、文件名、CSS 类、已存数据都不变；欢迎弹窗 WHATS_NEW 的文字也改了 |

### 规则（Liwei 11/18）
- 欢迎弹窗的 `backend/welcome.VERSION` **只有 Liwei 说"这是大更新"才改**，改了会让所有人再看到一次，包括选了 "Don't show again" 的人。只改 WHATS_NEW 的文字没问题。

### 还没做
- **Elio 的 Creo 缩写表**：等他发。注意：在 Admin → Search terms 编辑过之后，保存的文件盖过 `search_terms.py` 的默认值，所以要在 Admin 页面里改，不是改代码。（会上 Seb 对 "IP" 的纠正是口误，不用改，Liwei 11/18 确认。）
- 会上决定不做：SharePoint 清理和 Consensus 迁移容量（Liwei 的建议，要团队支持）、改用 Azure Table Storage、About Us / 缩写说明区（没有负责人）、给 Growth OS 做 MCP（等搜索 API 稳定）、更新提示的 Got it / Don't show again（已经是会上说的样子）。

### 等 swap 前要看的
- production 还没有 11/13 之后的任何更新：My TMH、A9 View as、A16 功能使用、搜索 API、播放列表改动。swap 前在 staging 上用真实账号看一遍。
- 搜索 API 要给 Seb 一个 token（Admin → Users & groups → API tokens）。
- A9：PTC employees 预览下没有 GXC；Partners 预览下只有查看、预览、下载；Team Member 预览下点保存会弹只读提示。

---

## 压力测试反馈与 11/11 CK 汇报（11/08 整理）

来源：11/06 压力测试时 Hub Tasks 收到的反馈（#3–#26，11/06 只读读取），以及 Elio 和 Liwei 11/06 的会议纪要。
Serge 11/11（周三）会向 CK 和各部门负责人介绍 Hub：既是找现有内容的地方，也是申请新内容的地方。

### 已做（本地已提交，未上 staging）
- `0e27f1e`：VM 页面去掉 "Download Kit"；release note 的 "Download" 改成 "View"；浏览器标签页用 PTC 标志做图标（Hub、Admin、Migration 三个页面）。
- `a5bc5a0`：申请表重新开放，名称是 New Asset Inquiry，所有 PTC 员工都能提交，详见 A12；VM 页面的 "Open the full page in SharePoint" 改名为 "VM details"，只有维护内容的人能看到；"Download Cloud Portal Release Notes" 改为 "View ..."，用 Hub 预览打开同一个 PDF。原来的 SharePoint 分享链接就是 Nadia（#7）打不开的那个。

### staging 验证（11/08，v2026.3.182，Liwei 授权 Claude 写测试数据）
- Demo Requests 列表：AssetType 列已加上 "VDK"，选项现在是 Video、LDK、VDK。DistributionChannels 列加 Elio 的 7 个选项时被权限拦下，没有加；这一列允许填写其他值，所以不加也能写入。
- 测试申请 REQ-20261108-D86B7E 写进了 Demo Requests 第 154 行：AssetType 是 VDK，DistributionChannels 是 "Social"。之后已改为 Declined，TriageNotes 注明是测试，可以删除。
  - 发现：选 VDK/LDK 时表单隐藏了 Video details，但仍然提交了默认的 DesiredLength（"1–3 min"）。11/08 已修：只有视频才提交时长和客户这两项。
- Get help 测试反馈 88d960b62157：发出后撤回，Hub 里显示 Withdrawn。staging 没有接 Hub Tasks（`hub_tasks.on = false`），所以没有写进 Hub Tasks，也没有通知任何人。写 Hub Tasks 的部分只有单元测试，上 production 后才会真正写。
- Elio 发现的那条 "Windchill Arbortext Overview Presentation (VDK)"：用 Edit 从 Live Demo Kit 改成了 Virtual Demo Kit。SharePoint 里已生效（16:56 UTC），production 下次同步后也会显示为 VDK。

### 周三前 Liwei 要做的
1. SharePoint 的 Demo Requests 列表：
   - ~~AssetType 列加 "VDK" 选项~~（11/08 已加）；
   - DistributionChannels 列加 Elio 的 7 个选项（建议做，不加也能写进去）。
2. ~~Admin 里关掉 "Demos with only a SharePoint page"~~（11/08 Liwei 已关）。这样 22 个没有文件的 VDK/LDK 就不会显示（13 个 VDK、9 个 LDK，Avi 报的 #10–#13）。
3. ~~在 staging 上提交一条测试申请~~（11/08 已测，第 154 行，可删除）。
6. ~~在 staging 上看欢迎弹窗、User guide、表格缩略图~~（11/08 Liwei 已看）。没有 Demo Type 的 9 个 kit 暂时不管。
4. 上线后请 Nadia 再打开一次 Windchill release note（#7）。
5. ~~Elio 发现的那条标错类型的培训视频~~（11/08 已改为 VDK）。

### Liwei 11/08 的决定
| # | 问题 | 决定 / 结果 |
|---|---|---|
| 1 | Illustrate 合并（#8 Nadia）："Creo Illustrate" 23 条（算在 Creo 族下）、"PTC Illustrate" 4 条（自成一族） | **先不做**：下周开会确认放在哪个族下 |
| 2 | 资产类型修改 | **已做**：Edit 表单最上面加了 "Demo type"，只对 Demo Catalog 的 kit 显示，只能在 Live Demo Kit 和 Virtual Demo Kit 之间改（kit 只在 Demo Catalog；视频分在几个库里，不能改）。库里还有一个 "AR Experience" 选项，不提供。写回 Demo_x0020_Type，Hub 上立即显示，权限和 Edit 相同。**PM 忘了填 Demo Type 的文件夹不会出现在 Hub**，所以这个功能救不了它们：11/08 只读查了，Demo Catalog 顶层 753 个文件夹里 297 个没有 Demo Type，名字里带 VDK/LDK 的有 9 个，由 Liwei 或 PM 在 SharePoint 补：DEX VDK v.2、Onshape Vision - VDK、Creo Advanced Assembly Extension - VDK、Creo Advanced Assembly Extension - LDK、What's New in Mathcad Prime 11.0 - LDK v.1、What's New in Mathcad Prime 11.0 - VDK v.1、Creo Mechanism MDX and MDO Overview VDK v.1、EZ Tolerance Analysis VDK v.1、Creo Mold Analysis Overview VDK v.1 |
| 3 | 欢迎视频和帮助按钮 | **已做帮助部分**：右上角常驻 "?" 按钮，打开单独的使用说明页（#/guide），有 6 段：找内容、打开 demo、列表和表格、申请新内容、反馈问题、客户数据。和 Get help（#/help，报告问题）分开。11/10 已加上培训视频：放在 SharePoint Demo Video 库的 "TMH Training Video" 文件夹（没有 Demo Type，所以不会被同步成 demo），这一页最上面点播放才加载，播放文件夹里最新的视频；换视频只要在 SharePoint 里替换文件，不用部署。不计入 usage |
| 4 | 申请提交后的提醒 | **Liwei 以后做**（Power Automate 或 Seb 的邮箱） |
| 5 | 缩写搜索（#15 PLE、#17 IPE，Neal；#29 MBSE、IPL、EHT/E&HT） | **11/13 已做第一版，未推送**：Admin → Search terms，34 组，搜一个就同时搜同组其它词；Maintain content 可以增改删，改动进 Admin log。第一版来自目录里 "全称 (缩写)" 的写法和反馈；IPE = Industrial Product Engineering 由 Liwei 11/13 给出。请 Liwei、Elio 看一遍清单 |
| 6 | 导航加产品 logo（#26、#16，C10） | **先不做**：还没拿到 logo |
| 7 | 旧的 ThingWorx 视频（#20 Enrique） | **保留** |
| 8 | 撤回反馈（#24 Serge） | **已做**：Get help → My feedback 里，自己的、状态还是 Open 的反馈有 Withdraw 按钮（会先确认）。Hub Tasks 里那一行改成 Withdrawn，Hub 立即显示为 Withdrawn。团队已经处理过（不是 Open）的不能撤回 |
| 9 | "PTC people who used the Hub" 没有百分比（#22） | **已做（Claude 判断）**：原因是默认 30 天的"上一时段"在 10/16 之前，那时的记录没有人名，人数是 0，所以只显示 "new"。现在上一时段只要有一部分早于开始记录人名的那天，就不比较，写明 "No comparison: counted by name since Oct 16, 2026"；其他数字上一时段是 0 时显示 "from 0"，不再显示 "new" |
| 10 | GXC only 筛选（#5 Nadia） | **先不做**：开会确认 |
| 11 | 表格视图加缩略图（#25 Serge） | **已做**：第一列是 64×36 的小图，行不会变高；鼠标放上去在旁边弹出 256×144 的放大图（浮在页面上层，不会被表格裁掉）；点小图打开 demo。没有图片的显示和卡片一样的封面。CSV 导出不变 |

### 欢迎弹窗（Liwei 11/08，已做）
- 每个人第一次打开 Hub、接受 Customer Data Disclaimer 之后，弹出一个简短的欢迎页。内容：Hub 能做什么（找、打开和分享、申请），以及使用说明在右上角的 "?"。按钮是 "Open the user guide" 和 "Get started"，也可以用 X、Esc 或点外面关掉。关掉后右上角的 "?" 闪动 6 秒，旁边出现 "The user guide is here"。
- 按 SSO 账号记录在服务器上（`owned/welcome_seen.json`，`backend/welcome.py`），所以只弹一次，换浏览器、换设备也不会再弹。
- 11/08 区分两个帮助入口（Liwei：两个功能分开，左下角 Get help 位置不变）：右上角改成带书本图标的 "User guide" 按钮，手机宽度下只显示图标；左下角 Get help 的图标从 "?" 换成对话气泡。欢迎弹窗里写明："User guide" 用来查看使用说明，报告问题用 Get help。
- **以后有大更新时**：改 `backend/welcome.VERSION`，在 `WHATS_NEW` 里写几条更新内容。看过旧版的人会再弹一次，标题是 "What's new in the Hub"；新用户仍然看到欢迎页。

### CK review 之后做（11/08 定）
- 申请表的 "Video types needed"（按用途推荐剪辑风格），Elio 认为现在太复杂。
- 申请表的查重提示（A12：提交前列出最多 5 个相似的已有 demo），约 1 天。

### 不用拍板，排在周三之后
- 点缩略图就播放或打开详情（#19 Enrique），约 1 小时。
- 没有内容的产品显示 Serge 给的说明（#26）："Technical Marketing content related to this product does not yet exist in TMH"。Ignition 点进去也就不再是空白页。
- D23（选预览视频会改掉 kit 的日期）、D20（64 张卡片图片拿不到）、D22（Admin 显示 LOCAL、Consensus 用的是手动 token）。

### 数据清理（交给各 segment 的 Report owner，不改代码）
- #21 Hill Helicopters 这类 IPL 视频被分到了 ALM。
- #4 Consensus 上 PTC NEXT 的 Windchill 中文视频不可用。
- Generative Design Extension - VDK、Codebeamer zh-CN VDK：Hub 读到的文件都是 0 个。
- PTC Ignition 还没有内容（#9 Brooks）。
- Onshape 的内容大多没标 Product（#16）。

### 不处理
- #18（E&HT 里的 "&"）：结果是对的。
- #23（Funnel stage 计数是 0）：Serge 已经撤回，数字也正常。
- #3（GXC Promo 视频的缩略图）：已经记在 D20。
- 导航里去掉 Funnel stage：Serge 说了不算正式需求。

---

## 发布前（2026-10-28 与 Elio、Seb 开会定，取代下面的周计划）

> **11/03 更新（Liwei）：发布推迟。** 等 IoT/AR 相关的功能和数据都处理好再发布；"发布前不做新功能"作废。B10（GXC 不公开列出、随机 ID、个人分享链接、Lamborghini 仅限 GXC 组）改为发布前完成，建议顺序：B10 第一步 → 第二步，IoT 表到了随时插进来。交接说明见 `docs/HANDOVER-2026-11-03.md`。

High 的 8 项做完、测试、上线 production 后发布，目标是下周。范围也比原来大：本团队和 PTC 其他部门。上线后通知 Elio、Seb、Serge，Serge 发公告。
Low 的项目都放到发布之后。

| High（发布前） | 现状 | 要做的 |
|---|---|---|
| Usage dashboard：选择创建者 | Hub activity 有 "Whose demos were used most"，但点了没反应 | 点一个创建者，显示他的 demo 里最常用的内容 |
| Report an issue 改名为 Share feedback | demo 页右上角的 "Report an issue" 链接 | 改名，移到 demo 的操作按钮旁边；保持链接样式，不做成按钮。Admin 里要能看到提交的问题；第一版不发邮件 |
| 去掉侧边栏的 Share feedback | 侧边栏底部的 PTC 反馈表链接 | 去掉 |
| 测试归档 | A8 已完成，没在 staging 上真正归档过 | 推送后和 Liwei 一起：归档一个 demo，检查 SharePoint 里的 `_Archive`，再恢复 |
| PTC Only 与 Customer facing | "Internal" 标签和开关；Customer facing 来自 SharePoint 列 | "Internal" 改名为 "PTC Only"；PTC Only 的 demo 一律不是 customer facing（B8 的一部分） |
| 隐藏申请表 | 侧边栏的 Request New Asset（A12 暂停） | 隐藏入口和页面 |
| 隐藏 Value Roadmap 标签页 | demo 页的 Files / Value Roadmap 标签页 | 隐藏 |
| Consensus 用户名单 | 有 Consensus demo 的页面都显示 "Create DemoBoard" | 只给 Elio 名单上有 Consensus 许可证的人显示；名单是临时做法，名单变了 Elio 再发 |

**已定（Liwei 10/28）**：
- 选择创建者：点一个创建者后，"Most used content" 只显示他的 demo，上方有一个可清除的标签，切换期间时保持选择。
- Consensus 名单：在 Admin 上传 Elio 的 CSV（Consensus 的 ManageUsersReport：First Name、Last Name、Email、Role、Group…），
  每次上传替换整个名单。名单上的所有人都能看到 Create DemoBoard，不按 Role 筛（10 月版 263 人，19 个 partner）。
- PTC Only：标成 PTC Only 时把 SharePoint 的 CustomerFacing 写成 No，编辑器里这一项锁定；取消 PTC Only 时不自动改回。
- A13 相关推荐照常随这次推送上线。

**进度（10/30，staging v2026.3.168）**：High 的 8 项全部完成，都在 staging 上看过。
- Usage：可以点创建者。
- Share feedback：已移到操作栏，侧边栏的链接已去掉；Admin 里看问题用现有的 Admin → Report owners（点计数列出该 segment 的报告）。
- PTC Only：已改名，写 CustomerFacing No 并锁定。
- 申请表、Value Roadmap 标签页：已隐藏。
- Consensus 名单：在 Admin → Users & groups → Consensus licences 上传。

- Create DemoBoard 只看名单，不看权限：没有许可证的 Administrator 也看不到（Consensus 本来就要求本人有账号）。

推送后要做：
- ~~上传 Elio 的 CSV~~：staging 已上传（263 人，19 个 partner）；**production 切换后要再传一次**（数据按 slot 分开）。
- 测试归档和恢复：**10/30 通过**（Creo Parametric In Action，Liwei 操作）：文件夹移进 `_Archive`，只少了 Visitors 的 Read；恢复后回到根目录，ID 不变，权限和根目录一致。记录在 docs/archive-test-2026-10-30.md。

**10/29 新增（都在 v2026.3.163）**：
- Share feedback 分组：先 "Share something"（这个 demo 有用、想法），再 "Something isn't right"；Related demos 和页面正文分开显示。
- 编辑元数据只检查改动过的字段；没有 Owner 的 demo，问题发给它所在 segment 的负责人。
- Admin → Overview 加了 Brightcove migration 的入口（有 Run Brightcove migration 权限才显示）。
- **GXC 视频**：单独的 SharePoint 库 "GXC Video"；新权限 Access GXC videos（Administrators 自动有，其他人靠单独的 GXC 组，10/30 Liwei 定：不自动给 Team Member；partner 永远没有）。
  没有权限的人在 Hub 里完全看不到，打开链接也是 404；有权限的人看到的是 PTC Only、不是 customer facing。下载由 Admin → Content access 的开关控制，默认关。
  迁移时 GXC Gallery 的行进 GXC Video，Segment、Video Type、Products 先空着，以后用 Edit metadata 补。还没真正同步或迁移过（库是空的）。
- 团队组的名字按 production 改成 **Team Member**（之前代码里写的是 TDD Team）。

**10/30 新增（都在 v2026.3.168）**：
- Content to review 加了 Archived 视图，可以批量 Restore；Restore 都先确认。
- **权限合并（Liwei）**：18 项减到显示 12 项，分四组。Edit metadata、Manage content access、Review content、Archive content、See archived content 合成 **Maintain content**；Run Brightcove migration 并入 **Run sync & migration**；Request new asset 隐藏；View GXC 改名为 **Access GXC videos**；"Internal" 在 Admin 里都改成 PTC Only。已有的组自动转换。
- **Partner 白名单**：不管在哪个组，最多只有 View the Hub、Preview、Download、Request new asset。推翻了 10/07 "partner 被给了 Access internal content 就能打开" 的规则。
- **安全检查（按身份调用全部 230 个路由）**：没有发现 PTC Only 文件、GXC、已归档或隐藏 demo 泄露。关闭了 13 个对所有登录者开放的诊断和集成接口；通过 Consensus 分享要有许可证；只有 View Admin 的人在 Admin log 和个人活动里看不到 GXC ID。
- **技术债**：D2、D3、D5、D8、D10 第一轮、D12 完成；D1 手动备份完成；D6 决定保留。
- **Hub 能在手机上用**（768px 以下）。
- **View Admin（Liwei）**：能查看任何一位 PTC 员工看过和搜过什么，不改代码；Liwei 保证有这个权限的都是 TDD 内部人员。

**切换前（Liwei）**：请团队外的同事试登录、预览和手机；这个周末导入 GXC（先跑 1 个）；把 `enicolosi`、`sbergner` 加为 Administrators 的成员（他们现在只靠 `HUB_ADMIN_EMAILS`，切换后可能失去管理员）；再备份一次 `owned/`。
**切换后（Liwei，详见 docs/SWAP-CHECKLIST.md）**：跑一次完整同步、上传 Consensus 名单、建 GXC 组（30 人，SharePoint 组同步）、填 Report owners、建 Report owners 组（只给 View Admin）、选 Featured、改写公告。

Low（发布后）：Not indexed 状态（B8）、S1 邮件订阅、S5 Value Roadmap 索引（通过 API 推送）、A3 个人播放列表和收藏、
多个关键词用 OR 搜索、C1 Consensus 视频迁移、C3 Consensus 视频分享（公开链接）、
在 SharePoint 里创建 demo 页、搜索文档内容和字幕。

会议里的其他事项（不在 Seb 的 High 里）：去掉 segment 的 SCO 选项（10/28 已做，v2026.3.158：新建和编辑不再提供，筛选里不显示，Report owners 没有 SCO 卡片；那一个 SCO demo 保留原值，问题归 General）；按 segment 指定负责人来分派问题（10/29 已做：没有 Owner 的 demo 发给 segment 负责人）；
数据清理，补上发布日期和元数据；11/2 周一和 Myles 开会，催 Consensus 迁移的信息。

### 这次发布的范围变大（Liwei 10/30）：不只本团队，还有 PTC 其他部门

用户仍然都是 @ptc.com。Liwei 10/30 定：

1. **SharePoint 访问**：PTC 内部人员通过 Visitor 组能访问站点；没有权限的人本来就应该申请，所以 Open Video 和 Download Kit 保持原样。
2. **Hub activity**：所有 PTC 员工都能看，包括 "Most active people" 的姓名，这是 Serge 自己要的。
3. **PTC Only**：对所有 PTC 用户开放。**GXC** 只给 GXC 用户。
4. **Report owners**：这周末 Liwei 把 GXC Video 导入 TMH 之后添加。Report owners 按 slot 分开，切换后 production 上要填。
5. **还要验证**：Liwei 找一位其他部门的同事试登录和预览（预计没问题，Entra 对所有 PTC 员工开放）。

---

## 开发计划（2026-10-27 起；10/28 起由上面的发布前清单取代）

2026-10-26 定：按周分批，每批推到 staging 由 Liwei 验证，每周集中 swap 一次（避开周五）。每项开始前先用几句话确认做法。

| 周 | 内容 |
|---|---|
| 第 1 周（10/27） | S3 卡片日期、S4 表格视图 + CSV 导出、S2 Dashboard；顺带 A14 同步时间、D12 Zscaler 提示、筛选写进链接（S6 的前提） |
| 第 2 周（11/3） | A1 在 Details 卡片上编辑元数据（含 A4 Demo Owner、B5 第一步自动视频画面）、S1 邮件订阅、A11 product version 必填 |
| 第 3 周（11/10） | A8 归档移入 _Archive、A6 复查过期 demo、A2 Report asset（含 Report owners） |
| 第 4 周（原定 11/17，10/28 起提前开始） | A13 相关推荐 → A12 申请表改进 → A3 我的 Hub（收藏、最近看过、播放列表）→ A9 View as（10/28 定的顺序：A9 最后做，用来检查 partner 看到的 My Hub） |
| 随时插入 | S5 Value Roadmap 读取（等 Seb 的样例） |

暂不排期：A5（优化）、A10 和 B6（模板和介绍编辑，未来）、S6 导航（不急）、C 类（等别人）。开放给 Marketing 之前，D1 备份和 D2 关掉共享密码登录由 Liwei 在 Portal 里完成。

---

## Serge 会议（2026-10-23）：已定要做的

Serge、Elio、Seb、Liwei。下周开始开发前的最后一次会议，原 TMH Checkpoint 的 5 个话题都有了结论。
**推广顺序**：先把 Hub 在本团队里做稳，再开放给整个 Marketing，最后全 PTC；先收集反馈、确认关键功能可靠，
不急着发全员通知。Elio 已给 Brian Thompson、John Hennessy 演示过，反馈很好（他们要的功能大多已经有了）。

| 话题 | 结论 | 负责 | 工作量 |
|---|---|---|---|
| S1. 订阅新内容 | 先做最简单的个人邮件订阅：有新内容就发邮件；以后再按类别 | Liwei | Hub 1–1.5 天 + 流程半天 |
| S2. 公开 Dashboard | 使用数据 + 内容统计（各类型数量、最常用、历史趋势），标准图表，能截图汇报 | Liwei | 2–3 天 |
| S3. 卡片显示原始发布日期 | 标题下方显示；用原始发布日期，不用复制或导入日期 | Liwei | 半天 + 补数据 |
| S4. 卡片 / 表格切换 | 真正的表格，列可排序；导出看需要 | Liwei | 1–1.5 天（导出再半天） |
| S5. Value Roadmap 索引 | 新上传自动索引，重新索引要受控，存量分批；Hub 暂不直接接 AI | Seb + Liwei | 读取与显示 1–2 天（有样例后） |
| S6. Value Roadmap 导航 | Hub 里浏览 Process → Capability → 视频；以后 Pathfinder 带着预筛列表打开 Hub；不急 | Seb + Liwei | 数据到后 3–4 天 |

### S1. 订阅新内容（已定：个人邮件订阅）
- **结论**：先做"有新内容就给我发邮件"的个人订阅，一个开关即可；以后再扩展到按产品或类型订阅。取代原 A7。
- **做法**：Hub 里加一个 "Email me about new content" 开关（个人菜单或通知设置页，B1 设想的设置页可复用）。
  每次同步后 Hub 算出新出现的 demo，写进一个 SharePoint 列表（如 "Hub New Content"）；Power Automate
  监听这个列表，按订阅名单发邮件。和 Hub Tasks 同一套机制，Hub 不自建发信。
- **要定**：
  1. 频率：每有一个新 demo 发一封，还是当天新增合并成一封（建议每天最多一封）。
  2. 发信账号：Power Automate 用谁的账号或共享邮箱发。
  3. 订阅名单存哪里：SharePoint 列表（流程直接能读，建议）或 Hub 自己的数据。
  4. partner 能否订阅：邮件里只能列他们有权限看的内容；建议第一期只开放给 PTC 员工。
- **工作量**：Hub 侧 1–1.5 天；Power Automate 流程约半天（你来配置）。
- **10/26 备注**：押后处理，还需要讨论（Liwei）。
- **11/13 备注**：仍然押后，需要 Seb 的意见（Liwei）。

### S2. 公开 Dashboard（已定：使用 + 内容统计，对 PTC 员工公开）
- **结论**：Hub activity 只是使用数据；Serge 要的 Dashboard 还要有内容统计：内容有多全、各类型数量、
  最常用、历史趋势、类型之间的对比。内容统计放到 Dashboard 下；首页保留可点击的类型入口（Videos、VMs 等）。
  Serge 要**标准图表**，可以直接截图做汇报，不必每次找人导数据；Elio 问能否导出，Seb 说数据本来就是表格。
  创建者排行保留（Serge：良性竞争，推动使用）。取代 B4。
- **做法**：侧边栏 "Dashboard"（和 Hub activity 合并），三块：
  1. Library：各类型、产品、segment、语言的数量；年龄分布；每月新增。
  2. Usage：现有 Hub activity 的全部内容（浏览、下载、搜索、活跃用户、最常用、创建者排行），加上按类型对比。
  3. Trends：按月的使用和新增趋势。
  每个图表可导出 CSV；版面适合截图。数据来自现有 Admin 的 Content dashboard 和 Hub activity。
- **要定**：数据完整度（"未填写"的比例）是否公开（建议留在 Admin）；partner 不可见；趋势从哪天算起
  （使用记录开始的那天）。
- **工作量**：2–3 天。

### S3. 卡片显示原始发布日期（已定）
- **结论**：每张卡片在**标题下方**显示发布日期（不放在图片上），让人分清"真的是新发布的"和"只是标了 New"。
  Elio 提醒：迁移到新地方时系统日期会变成导入日，所以必须用**原始发布日期**；迁移的内容从来源系统
  （如 Consensus）取日期，不用 SharePoint 的复制日期。
- **做法**：卡片标题下一行 "Published Mar 2024"，表格视图同一列（可排序）。日期顺序：Original publish date →
  来源系统的发布日期（Consensus、Brightcove）→ 都没有时不显示具体日期。C1 迁移时把 Consensus 的日期写进
  Original publish date。Create New Demo 已经强制填 Original publish date。
- **数据**：许多 kit 的日期仍是批量上传日（如 104 个都是 2018-12-13），由团队在 SharePoint 补，
  或在 A1 的原地编辑里改。
- **要定**：只有批量上传日的 demo 显示什么（建议不显示具体日期，或只显示年份）。
- **工作量**：显示半天；补数据由团队。

### S4. 卡片 / 表格切换（已定）
- **结论**：要真正的表格（行、列、元数据），点列名排序，比如按发布日期排；不是一张张卡片。Liwei 确认是小改动。
  导出 CSV 看需要。
- **做法**：结果区右上角加视图切换。列：标题、类型、产品、segment、语言、发布日期 / 年龄、浏览量；
  点列名排序，点一行打开 demo；筛选和搜索对两种视图都生效；每人的选择记在自己的浏览器里。
- **工作量**：1–1.5 天；导出 CSV 半天（和 S2 的导出共用）。

### S5. Value Roadmap 索引（已定方向，Seb + Liwei）
- **结论**：
  1. **新上传自动索引**：Seb 现有的 AMP 流程已经按 Value Roadmap（2027 版）索引上传的视频；内容进 Hub 时
     把索引结果一起带进来。
  2. **重新索引要受控**：不让所有人随便点（耗 AI 额度、多人同时点会拖慢页面），限权限或排队。
  3. **Hub 暂不直接接 AI**：Hub 现在没有 AI，要接 Claude 得先解决费用（现在用 Seb 的个人信用卡；
     Seb 去解决公司付费）。存量几百个视频的费用比偶尔用高得多。
  4. **过渡方案**：Seb 在现有 Claude 会话里批量处理，产出索引文件，上传到 Hub；Value Roadmap 本身转成 JSON，
     不用每次重读 PDF。Liwei 研究这个方案。存量分批处理。
  5. AMP 用字幕 + 抽帧截图分析，产出描述、solution coverage、roadmap 主题、场景、value drivers、
     business initiatives；AI 选的 roadmap 条目可以人工改。画面分析不如字幕可靠。
  6. 内容先由内部产品专家（Neal、Elio、Scott 等）审核，再给外部 PM；这个流程由 Serge 和 Elio 建立。
- **Hub 要做的**：
  1. 和 Seb 定索引文件格式和放法（每个 demo 文件夹一个 JSON，9/8 定的方案；或一个批量文件在 Admin 上传），
     先要 1–2 个样例。
  2. 同步时读取；demo 页的 Value Roadmap 卡片显示内容；搜索和筛选加上 Process、Capability。
  3. Admin 里"导入索引文件"和"请求重新索引"（只有新权限的人能点，进队列，由 Seb 的流程处理）。
  4. 人工修改 AI 选的条目：放进 A1 的原地编辑。
- **要定**：文件格式；Value Roadmap 的层级（Process → Capability → Feature，Summit 也说粒度未定）；
  重新索引的权限和上限；AI 费用（Seb）。
- **工作量**：读取与显示 1–2 天（有样例后）；导入和重新索引请求 1 天；Hub 直接接 Claude 另算。
- 取代 C4。

### S6. Value Roadmap 导航（新，不急）
- **结论**：Serge 想在 Hub 里有一个 HTML 的 Value Roadmap 菜单：浏览流程和能力，选中后看到相关视频。
  场景：BDM 和客户讨论时，从"详细设计"这样的话题点到业务驱动、能力和支撑视频。Serge 已有开发中的原型
  （流程全景、portfolio 视图、能力选择）。Seb：以后 Pathfinder 可以带着预筛的列表打开 Hub（他在和 Martin 谈，
  Serge 作为直接相关方参与）。
- **做法**：侧边栏 "Value Roadmap"：左边是流程和能力的树（来自 roadmap JSON），右边是映射到选中节点的 demo
  （复用卡片和表格视图）。
- **Pathfinder 的前提：筛选条件写进链接**。现在 Hub 的筛选不在 URL 里（只有搜索词在），所以别的系统没法
  打开一份筛好的列表。这一步可以先做，顺便让任何筛选结果都能复制链接分享。约半天到 1 天。
- **依赖**：S5 的数据；Serge 的原型（参考结构）。
- **工作量**：数据到后 3–4 天；筛选进链接半天到 1 天。

---

## A. 可以直接开始（不依赖外部）

### A1. 在 Hub 里编辑元数据（"打标签"）
- **来源**：管理层 10/02 第 3 项 "Tag assets as needed"；workshop 上"请大家修日期、修元数据"。
- **现状**：后台有权限 `edit_metadata` 和写回接口（`backend/integrations/graph/writeback.py`、
  `/api/curation`），但**没有任何界面**。写回目前只填**空**列；列里已有不同的值时会停下、不写。
- **做法**：直接在 demo 页的 Details 卡片上原地编辑（Liwei 10/21：不需要 Admin 页面）。有 Edit metadata
  权限的人在 Details 表格右上角看到 "Edit"，点开后字段变成下拉框和输入框，没有权限的人看不到这个按钮。
  缩略图也在这里一起改（Liwei 10/21）：Automatic / Pick a frame / Upload an image，与 B5 共用同一套存储和
  组件，另加约半天。可改 Product、Segment、Language、
  Original publish date、Customer facing（Demo Video 另有 Video Type）。保存时先重读 SharePoint，
  用 ETag 防并发覆盖；每次修改记进 Admin log，可在 SharePoint 版本历史里追溯。
  Consensus 的条目只读（Consensus 不由 Hub 写）。
- **要先定的事**：
  1. **允许覆盖已有值**——已定（Liwei 10/20）：Hub 已能在 SharePoint 创建 demo，"不修改 SharePoint"
     的原则不再适用；只要确保只有有 `edit_metadata` 权限的人能改，每次改动留痕。
  2. 改动要不要审核后才写回，还是直接写？
  3. 谁有权限：目前 Administrators 和 TDD Team 都勾了 `edit_metadata`。
- **工作量**：2–3 天。
- **10/26 已定并已做，已上 staging**：能改的字段是该库上传表单的全部字段（标题除外）加 Demo Owner，另可改 PreviewVideo
  和卡片图片（上传图片或从视频选一帧）；不审核，直接写回，记进 Admin log；只有 Administrators 和 TDD Team（Edit metadata）。
  - **标题不可改**：标题就是文件夹名，Hub 的 ID 和所有分享链接由它生成；Title 列与文件夹名在 15 个 kit 上不一致（有的明显错误），
    所以也不能改用 Title 列。Liwei：暂不允许改标题。
  - **Funnel stage 不能改**：SharePoint 两个库都没有这一列（只有 Consensus 的 demo 有）。要改需先在库里建列。
- **依赖**：无。

### A2. Report asset：报告内容问题（用 Hub Tasks 接收）
- **进度（10/28 完成，已上 staging）**：demo 页 "Report an issue"、侧边栏 "Get help"（含 My reports，状态从 Hub Tasks 读回）、Admin → Report owners（CAD/PLM/ALM/SLM/General，Notify 开关、计数、无人通知标红）。写 Hub Tasks：TaskType Support request、Category、Segment、NotifyTo（"; " 分隔）。Partner 可提交，只记 "partner"。第一版没有附件。剩下：在 Report owners 填人；Power Automate 流程（你来配）。
- **来源**：Seb，10/07 会议 —— 和 "Share feedback"（对应用的反馈）、"Request New Asset"
  （申请新 demo）分开，专门处理已有内容的问题和求助。**Summit 确认**：用 "Report asset" 代替开放评论和点赞
  （见 B1）；报告存进 SharePoint 中央列表，**按产品或 segment 分派给负责团队，不发给上传者本人**；
  用邮件或任务通知；partner 能访问后也要考虑。
- **现状**：没有。Hub Tasks 列表的 TaskType 已预留 "Support request"。
- **做法**：两个入口 —— demo 页上的 "Report an issue"（自动带上 demo 链接）和侧边栏的 "Get help"。
  表单字段：类别（文件打不开/缺失、内容过时或有错、演示环境/VM、找不到内容、其他）、说明、
  可选附件。提交后写进 Hub Tasks（Open），处理人在 SharePoint 里改状态；Hub 里提交人能看到状态。
- **Admin → Report owners**（Liwei 10/23）：Admin 新增一个标签 "Report owners"，放在 "Content review" 旁边
  （同属内容治理）。
  - 每个 segment 一栏（CAD、PLM、ALM、SLM，外加 "General"，接收没有 segment 的报告和 Get help），
    可添加多位 owner：姓名、邮箱、Notify 开关（On / Off）。
  - 每个 segment 显示收到的 Report 数：未处理 / 总数 / 最近 30 天；点数字打开该 segment 的报告列表。
  - 分派：提交 Report 时，Hub 按 demo 的 segment 找出开着 Notify 的 owner，把这些邮箱写进 Hub Tasks 的
    "NotifyTo" 列；Power Automate 只按这一列发邮件，不用自己查名单。demo 有多个 segment 时通知各 segment 的
    owner（去重）；某个 segment 没有开着 Notify 的 owner 时转给 General，并在 Admin 里标红提醒。
  - 名单存在 Hub 自己的数据里，改动记进 Admin log；只有有 Manage users & groups 权限的人能改。
  - 约 1 天。
- **要先定的事**：
  1. 类别列表，以及**每个产品或 segment 发给谁**（Elio 提过：CAD → Avi 和 Elio）。分派在 Hub Tasks 上用
     Power Automate 做，需要再加 "Category" 和 "Product" 列（你来建）。
  2. Partner 能不能提交？能的话，按匿名原则不记名字，只记"partner"。
- **工作量**：2–3 天（含 Report owners 约 1 天）。
- **依赖**：在 Report owners 里填好各 segment 的 owner；Hub Tasks 加 "Segment" 和 "NotifyTo" 两列（你来建）。

### A3. 我的 Hub：收藏、最近看过、个人播放列表（PTC 员工和 partner 都有）
- **来源**：常见门户的基本功能；侧边栏原设计里就有 Favorites，目前被移除（"需要按人存储"）。
  **Summit**：每人一个固定的起点——收藏 + 最近看过；partner 能访问后也要有。
- **现状**：没有。
- **做法**：卡片和 demo 页加星标；侧边栏 "My Hub" 显示自己的收藏和最近看过的 demo（最近看过取自已有的
  使用记录）。按登录身份存在 `owned/favorites.json`，只有本人能看到。
- **个人播放列表**（Liwei 10/23）：在卡片或 demo 页点 "Add to playlist"，放进自己建的列表（可改名、排序、删除）；
  My Hub 里列出自己的全部播放列表。
  - "Copy link" 复制一个 Hub 链接分享给同事或其他 partner；打开时仍要登录，每个人只看得到自己有权限的 demo
    （没权限的隐藏，并提示"有 N 个你无法查看"）。收到的人可以 "Save a copy" 变成自己的列表。
  - 只是 Hub 内部的列表，不是对客户的分享；给客户的 Consensus DemoBoard 见 C2。
  - **partner 的匿名**：按 Entra 对象 ID 存，不进任何报表；partner 建的列表分享出去时不显示创建者姓名。
- **已定**（Liwei 10/23）：partner 也有我的 Hub：收藏、最近看过、播放列表和分享。
- **要先定的事**：Partner 也要有吗？有的话按 Entra 对象 ID 存，不在任何报表里出现。
- **已定**（Liwei 10/28）：星标放在卡片和 demo 页两处（表格视图加一列）；"最近看过" 保留 20 条。
- **工作量**：2.5–3 天（收藏和最近看过 1–1.5 天；播放列表和分享约 1.5 天）。
- **依赖**：无。

### A4. Demo 负责人 / 联系人
- **来源**："这个 demo 该问谁"；排行榜把代传的 demo 算到上传人名下（如 Lamborghini）。
- **现状**：负责人取自 SharePoint 文件的创建者。
- **做法**：你在 Demo Catalog 和 Demo Video 各加一列 "Demo Owner"。**建议用单行文本列，存邮箱**
  （和 submitted_by 一样），不要用 Person 列：Graph 写不了 Person 列（已在 Demo Requests 列表验证），而下面的
  自动填写和修改都要 Hub 来写。Hub 优先读它，没填再用文件创建者。demo 页显示 "Contact: 姓名"（可点发邮件），
  "Whose demos were used most" 也按它统计。
- **已定**（Liwei 10/23）：你在 SharePoint 加列。
  - 上传时自动填上传的人：网页上传填 SSO 登录邮箱；API 上传填 submitted_by，没填就填 token 的所有人。
  - 可以在 A1 的原地编辑里改 Owner（有 Edit metadata 权限的人，改动记进 Admin log）。
  - 批量导入的 demo 全部留空，Hub 不自动补写；显示时仍退回文件创建者。
- **工作量**：1.5 天（读取和显示、上传时写入、A1 里可改；加列由你在 SharePoint 里做）。
- **依赖**：列建好。

### A5. 搜索质量
- **优先级**（Liwei 10/23）：属于优化，不急；不放进近期的开发计划。
- **来源**：Admin → Hub usage 里的"零结果搜索"。
- **现状**：标题优先，描述命中排后；没有同义词和拼写纠错。
- **做法**：按零结果搜索的真实记录建同义词表（如 WC → Windchill、CB → Codebeamer、IPL、SLM），
  加简单的拼写容错；搜不到时提示"你是不是要找…"。
- **要先定的事**：无（同义词表可以先给你过目）。
- **工作量**：1 天。

### A6. 协助团员归档过期 demo（Liwei 10/21，含原"团队用的内容复查清单"）
- **进度（10/28 完成，已上 staging）**：侧边栏 "Content to review"（Review content 或 Archive content 可见），全部 demo 按最近使用从旧到新、显示年龄和最近使用日期，Mine / All、按类型和年龄筛选；勾选后批量 Archive（一个理由、一次确认）或 Still current，逐个执行、被拒的说明原因，可 Undo。不做清理行动（Liwei 10/28）。
- **来源**：Liwei 2026-10-21：团员需要在 Hub 里把过期的 demo 归档。归档标准来自 10/07 会议
  （Elio：约 1 年；Seb：还要看使用量）和 Serge 的年龄方案。
- **现状**：归档功能已有，只在 Hub 里隐藏、SharePoint 不动、可以 Restore。TDD Team 有 Review content，
  能在 demo 页的 Manage 标签里逐个归档。但"哪些该归档"的清单（超过 7 年、一年以上且半年没人用、
  Still current 快过期）只在 Admin → Content review 里，团员没有 View Admin，看不到；也没有批量操作。
- **做法**：
  1. Hub 里加一个 "Content to review" 视图，只对有 Review content 的人显示。默认先显示**自己创建的**
     demo（按创建者匹配，归档请求首先落在作者身上），可切换到全部、按产品 / 年龄筛选。
  2. 每行显示年龄和最近一次被使用的日期，可按这两列排序（没有自动的归档标准，由团员判断）。不带任何按人的使用数据。
  3. **批量操作**：勾选多个后 "Archive"（填一个理由）或 "Still current"；都可以撤销，都写进 Admin log。
  4. 可选：一次性"清理行动"，给每位创建者在 Hub Tasks 里写一行"你有 N 个 demo 待复查"，
     配合 workshop 上 "own your content" 的请求。
- **要先定**：归档标准（年龄和未使用时长的阈值）；团员能否归档**别人**的 demo，还是只能处理自己的
  （其余由 Serge 或管理员处理）；要不要做清理行动。
- **已定**（Liwei 10/23）：
  - 没有年龄和未使用时长的门槛：清单不按标准筛选，按年龄和最近使用排序，由团员自己判断。
  - 团员可以归档别人的 demo，不限于自己创建的。
  - 归档的实际动作就是 A8：把 demo 文件夹移进 `_Archive`，只保留团队内的人的访问权限；Hub 保留记录，可以恢复。
  - 还剩一个：要不要做清理行动。
- **注意**：创建者来自 SharePoint 文件创建者，代传的 demo 会算到代传人名下；做了 A4（Demo Owner）后会更准。
- **Summit**：复查流程（谁复查、怎么发出复查请求、怎么通知）由团队定；Hub 提供清单、批量操作和通知。
- **工作量**：清单视图 1 天；批量操作半天；清理行动半天。合计约 2 天；依赖 A8（归档的实际动作）。

### A7. 订阅新 demo 通知 —— 已并入 S1（Serge 10/23 定为个人邮件订阅）

### A8. 归档改为移入 SharePoint 的 _Archive 文件夹（Liwei 10/21 定，Summit 确认，开始做时再建文件夹）
- **进度（10/28 完成，已上 staging）**：新权限 Archive content（Administrators、TDD Team）；SharePoint demo 的文件夹移入 `_Archive`，移动前后各比对一次权限，不一致就移回并拒绝；Restore 移回库根目录、同名时拒绝；同步把 `_Archive` 里的 demo 当作原 demo 读。Admin → Content review 标出以前只在 Hub 里归档的 demo（推送后列进 Data Clean 清单，手动处理）。推送后用一个最老、从没人用过的 demo 做第一次真实归档。
- **来源**：Liwei 2026-10-21。现在的 Archive 只在 Hub 里隐藏，partner 和其他内部人员在 SharePoint 里
  仍能打开。改为把 demo 文件夹移进一个只有团队（TDD Team）能看的文件夹，partner 和团队外的内部人员
  都看不到（Liwei 10/23）。
- **为什么不用 SharePoint 自带的归档**：Microsoft 365 Archive 只能归档整个站点（付费、恢复有延迟）；
  Purview 保留标签只锁定不隐藏；没有单个文件夹的归档功能。权限受限的归档文件夹是常见做法。
- **设置（你来做）**：Demo Catalog 和 Demo Video **各在库内**建一个 `_Archive` 文件夹，只给团队
  （TDD Team 组，含 Admin）权限。放在同一个库里，是因为库内移动文件 ID 不变，Hub 一直认得出是哪个 demo；跨库是复制再删除，ID 会变。
  开始做这一项时再建。
- **新权限 Archive content**：只有有这个权限的人能归档和恢复（和 Review content 分开），给 TDD Team：
  团员可以归档别人的 demo（Liwei 10/23）；partner 永远拿不到。
  每次归档要二次确认、写理由、记进 Admin log。
- **独立权限的 demo：拒绝归档**。Graph 做不到"恢复继承"（只有 SharePoint REST 有，而 Hub 的应用用客户端
  密钥认证，调不了）；只删单条权限会留下一个断开继承的孤岛，而且需要 Full Control。所以归档前，Hub 检查
  demo 文件夹**及其中所有文件和子文件夹**的权限（移动时它们也会保留各自的权限）；发现任何独立权限就拒绝，
  列出是哪些，提示在 SharePoint 里"删除唯一权限"后再归档。如何判断"继承 / 独立"要先在测试库只读验证。
- **还要处理的**：
  1. 同步：`_Archive` 本身不是 demo，它里面的子文件夹是"已归档的 demo"，有 Archive content 权限的人在 Hub 里能看到已归档列表
     （谁、何时、理由）并 Restore（移回原位）；团员没有 View Admin，所以不只放在 Admin 里。
  2. 故事页：页面指向的文件夹已归档时，页面也一并隐藏，不让它作为"只有页面的 demo"复活。
  3. 链接：文件夹的 SharePoint 地址会变，收藏的链接和故事页里的链接失效；Hub 自己的链接不受影响。
  4. 先确认 Hub 的应用身份能访问受限的 `_Archive`（理论上应用权限是站点级的）；写入测试先在测试库做。
  5. Consensus 的 demo 不在 SharePoint，继续只在 Hub 里隐藏。
- **和 A6 的关系**：A6 的批量归档就是批量移入 `_Archive`，同样要逐个做权限检查。
- **工作量**：约 2–3 天（移动与恢复、新权限、权限检查、同步识别 `_Archive`、故事页、测试库验证）。
- **10/26 备注**：两个库都已建好 `_Archive` 文件夹，并移除了 visitor 组的权限。
- **11/03 补充：已出售产品的 demo 也能在 Admin 归档（本地完成，未上 staging）**：这些 demo 被已出售产品的规则挡在 Hub 外，以前只能在 SharePoint 里手动移。现在 Admin → Content review 多一个 "No longer sold" 列表，列出 Demo Catalog 和 Demo Video 里还没进 `_Archive` 的这类 demo kit 和视频，可以按标题或产品过滤，用同一个 Archive 归档（同样检查独立权限，同样记录谁、何时、理由，进 Admin log），在 Archived 列表里标 "no longer sold"，可以 Restore。标题链接到 SharePoint，因为 Hub 里没有它们的页面。只有能打开 Admin 的人（View Admin）能对这类 demo 归档，对其他人仍然不存在。Consensus 的不列：它们本来就只在 Hub 里隐藏。用途：OA/SCPA 的 8 个 ThingWorx 套件（11/03）。
- **12/03 修正：恢复后几分钟内显示 PTC only、Open Video 打不开（4625d64，已上 staging v2026.3.247，production 等 swap）**：
  - **现象**：Liwei 在 production 上恢复 PTC NEXT Fall 2026 - Codebeamer - AI Overview 后，页面显示 PTC only，Open Video 报错。SharePoint 里其实已经恢复好了（15:15:11 UTC 移回根目录，权限和根目录一致，Customer Facing = Yes）。
  - **原因**：移动后 Hub 只记下"已归档/未归档"，文件夹的新地址和 partner 权限要等移动触发的那轮同步；partner 权限是同步的最后一步，要几分钟后才读到。这段时间里 Hub 用的还是归档时的记录：partner 不能下载（于是显示 PTC only、Customer-facing No），Open Video 指向 `_Archive` 里的旧路径。15:19:58 还是错的，15:21 自己变回正确。
  - **做法**：归档或恢复移动成功后，Hub 当场用 Graph 读这个文件夹的地址和权限：地址先盖在缓存上，直到同步跑完；partner 权限只更新这一个文件夹的记录（`note_partner_access`）。读取失败不影响移动本身，留给同步处理。
  - **staging 验证（12/03，Liwei 操作）**：用 Creo Parametric In Action 归档再恢复。恢复后 25 秒，同步还没跑，页面已经对了（不是 PTC only，Open Video 指向根目录）；16:33 同步跑完后值不变。
  - **以后测归档用**：Creo Parametric In Action（两个 slot 上都没人用过，权限全部继承，10/30 和 12/03 两次测试都正常）；备选 Creo Flexible Modeling Extension In Action、Creo Simulation。staging 和 production 用的是同一个 SharePoint 库，归档完要尽快恢复。

### A9. View as：以某个组的身份预览 Hub（Liwei 10/21）
- **来源**：Liwei 2026-10-21：只有自己的账号，没法测试 partner 和其他权限的人在 Hub 里看到什么。
- **做法**：Admin → Users & groups 里，对某个组点 "View the Hub as this group"（Partners、PTC employees、
  TDD Team 等）。打开的 Hub 完全按那个组的权限显示：看得到哪些 demo、哪些文件被锁、哪些按钮没有、能否进 Admin。
  页面顶部一直有横幅 "Viewing as Partners — Exit"。
- **安全要求**：
  1. 只能降不能升：预览的权限 = 那个组的权限与自己权限的交集。
  2. 预览期间一律只读：上传、归档、改元数据、提申请等写操作全部拒绝。
  3. 不计入使用统计：不记成 partner，也不记成本人。
  4. 只有 Manage users & groups 的人能用；开始和结束预览都记进 Admin log。
- **测不到的**：SharePoint 本身的权限（比如 partner 直接点 SharePoint 链接会不会被挡）。
- **配合：向 IT 申请两个测试账号**：一个 PTC 测试用户，一个外部来宾测试用户（模拟 partner），用于偶尔的
  端到端验证。日常用 View as，重要改动用测试账号。
- **工作量**：约 1.5–2 天。
- **10/26 备注**：不向 IT 申请测试账号。
- **已定**（Liwei 10/28）：所有组都可以预览（Users & groups 里每个组都有这个按钮，以后新建的组也有）。
- **11/16 已做，本地完成，未提交、未上 staging**（计划见 `docs/A9-view-as-plan.md`）：
  - 预览状态放在已签名的 session cookie 里（`backend/view_as.py`）；`auth.principal_from_request` 在这一处把真实用户换成"有效用户"（没有邮箱、姓名、对象 ID；权限 = 该组与自己的交集；partner 标记按组），每个请求只算一次。
  - 只读：`view_as.ReadOnly` 中间件，预览中所有写操作 403（带 `X-Hub-View-As: read-only` 和统一的提示），统计请求（搜索、功能使用、查看、Consensus 预览、欢迎弹窗）静默返回 204；Consensus 的 OAuth 两个 GET 也拒绝。不计入使用、不写 My Hub、不写 Activity。
  - 入口：Admin → Users & groups，每个组的 "View the Hub as this group"（Manage users & groups；本地开发账号也可以）；顶部横幅 "Viewing the Hub as <组> · Exit"（`static/js/view-as.js`，Hub、Admin、Content health、Migration 四页都加载）；被拒的操作显示一条提示。
  - Admin log 记开始和结束（操作人是你本人，目标是组名）；组被删、不是原来的人时预览自动结束并记一条。共用 Admin 密码在预览中不会抬高权限；API token 不会被预览。
  - 手工建的组（Team Member 等）连同 PTC employees 一起预览，横幅写 "(with PTC employees)"。
  - 测试：`tests/test_view_as.py` 23 项，含逐个枚举所有写路由、所有 GET 路由对比"真实 partner / 真实员工"与"预览同一组"的状态码、预览期间数据目录文件不变；全部 1123 通过。
  - 本地用假管理员（`admin-test`）在浏览器里走过：开始、横幅、被拒写入的提示、Exit、Admin log 两条。
  - **还没做**：你的手工检查清单（见计划第 9 节），尤其是 PTC employees 预览下没有 GXC、Team Member 预览下点保存的提示、预览中的 Admin 页，要在 staging 上用真实账号看。

### A10. Create New Demo 模板（Summit，Liwei）
- **来源**：Summit：创建 demo 时可以选模板，文件按 Scripts、Presentation deck、Videos、Documents、
  Supporting files 等分好节，Hub 按这个结构和顺序显示，不用再直接维护 SharePoint。
- **现状**：Create New Demo 已有元数据和文件上传；demo 页已能按作者的分节显示（10/21 的故事页，
  e945cae），但分节只来自 SharePoint 页面。
- **做法**：上传时先选模板（如 "Video Demo Kit"、"Live Demo Kit"、"IPL story"），每个模板定义几节；
  每个文件放进一节（按扩展名预填，可改）；文件按节传进对应子文件夹；分节信息写成 demo 的 overview，
  demo 页直接按节显示。模板由管理员在 Admin 里维护。
- **和 B6 的关系**：B6（在 Hub 里写介绍）是同一件事的另一半：模板定结构，B6 补每节的文字。建议一起设计。
- **要定**：有哪些模板、每个模板有哪些节（团队定）；子文件夹命名是否统一。
- **工作量**：2–3 天（不含 B6 的编辑器）。
- **10/26 备注**：待定，是未来的功能，现阶段不着急做。

### A11. 元数据必填项补齐（Summit，Liwei）
- **来源**：Summit：发布前必须填完元数据——标题、描述、产品、segment、customer facing、narrated audio、
  语言、product version。
- **现状**：除 **product version** 外都已强制（另外还强制 Original publish date 和 Owned by）；
  product version 目前选填。
- **要定**：product version 是否必填，对哪些类型（视频？LDK、VDK？）；不适用时允许填 "N/A" 吗。
- **工作量**：2 小时。
- **10/26 备注（已定）**：product version 对所有类型必填；不适用时允许填 N/A；主界面上 N/A 不显示。

### A12. Request New Asset 改进（Summit）
- **来源**：Summit：叫 "request" 容易让人以为一定会做。
- **做法**：
  1. 改名（如 "New asset inquiry"），表单顶部说明"提交后进入队列，不保证制作"。
  2. **提交前查重**：根据填的标题、描述、产品，先用 Hub 的搜索列出相似的已有 demo，"这些是否已经满足需要？"；
     以后可以用 AMP 做语义匹配。
  3. 提交权限已经由 Create demos 权限控制（不必新做）。
- **团队定**：措辞和免责说明；排优先级的后台流程；定期汇总申请，看出反复出现的需求。
- **已定**（Liwei 10/28）：改名为 "New asset inquiry"；表单顶部写 "Your inquiry goes into the team's queue. We review
  inquiries regularly, but can't promise every asset will be made."；查重只提示：列出最多 5 个相似的 demo
  （"这些是否已经满足需要？"），下面是 "No, submit anyway"，不强制确认。
- **工作量**：改名和说明 1 小时；查重 1 天。
- **11/08 已做（为周三 Serge 向 CK 汇报，Elio、Liwei 11/06 会议定）**：表单重新开放，所有 PTC 员工都能提交，partner 不能（不再看 Create demos 权限）；改名 "New Asset Inquiry"，顶部加队列说明；类型按 Elio 的 concept 写作 Technical Demo Video、VDK、LDK；产品始终列出 Creo、Codebeamer、Windchill、PTC Jetstream、PTC Ignition、ServiceMax、PTC Orbit（Ignition 还没有内容也列出）；Distribution plan 换成 Elio 的 7 个选项（Social、PTC.com、Product Launch Kit、Marketing Campaign、Sales Play、Technical Sales Asset、Event/Trade Show）；去掉 "Video types needed"（太复杂，CK review 之后再做）；姓名和邮箱用登录账号预填。修了一个旧错误：申请 VDK 时 SharePoint 的 AssetType 写成了 "LDK"。本地没有提交测试（会写进真实的 Demo Requests 列表）。
  - **Liwei 要在 SharePoint 的 Demo Requests 列表里改**：AssetType 列加 "VDK" 选项（11/08 只读查过，现在只有 Video、LDK，不允许填写其他值，不加的话 VDK 申请只存在 Hub 本地）；DistributionChannels 列允许填写其他值，Elio 的新选项能写进去，但最好也加进选项里，方便筛选。
  - 还没做：查重提示（1 天，11/08 定 CK review 之后再做）；提交后通知（以后用 Power Automate 或 Seb 的邮箱）。

### A13. 相关推荐（Summit）
- **来源**：Summit：demo 页显示"你可能也需要"。
- **做法**：demo 页底部 "Related demos"：同产品、同 segment、同类型的 demo，按相似度和使用量排；
  有了 Value Roadmap 数据后加上"同一能力"。
- **工作量**：1 天。可直接做。
- **已定**（Liwei 10/28）：显示 6 个。
- **进度（10/28 完成，已上 staging）**：demo 页底部 "Related demos"，`/api/assets/{id}/related`。打分：共有产品族 4 分（每多共有一个族再加 1）、
  同 segment 2 分、同类型 1 分；既不同族也不同 segment 的不算相关。同分时同语言优先（否则同一视频的日语、意大利语版会占位置），
  再按浏览量、发布日期。归档、隐藏、旧版 VM 不会出现。
- **手动推荐（Liwei 10/28 加，已上 staging）**：有 Edit metadata 权限的人在 Related demos 右上角点 "Add"，按名字搜索后添加；
  手动挑的排在最前面、不加标签，剩下的位置由自动推荐补满 6 个。双向：A 推荐了 B，B 的页面也显示 A。每页最多手动挑 6 个。
  手动挑的卡片底部有 "Remove"（两边同时去掉）；自动推荐的有 "Not related"（只对这一页，下方列出可 Undo）。
  存在 Hub 自己的数据（owned/related_picks.json），每次改动记进 Admin log（Metadata）。

### A14. 显示数据更新时间（Summit，Liwei）
- **来源**：Summit：Hub 每天从 SharePoint 同步两次，SharePoint 的改动最多约 12 小时后才出现；要说明清楚，
  保留手动刷新。
- **做法**：Hub 页脚或搜索结果旁显示 "Catalogue updated 3 h ago · refreshes twice a day"；
  上传完成页说明"新 demo 立即可见，SharePoint 里的改动会在下次同步后出现"；写进用户文档。
- **工作量**：2 小时。

### A15. Create New Demo：视频的子类型随类型变化（Liwei 10/27 转来，A1 之后做）
- **需求**：Video type 选定后，Video subtype 只列出该类型的子类型：
  - Technical Overview → Customer、Feature、Solution、Product
  - Technical Teaser → Product、Social
  - Technical Walkthrough → Customer、Solution
  - Experience Asset → Attract Loop、Presenter Support、XDP Clip
  - Other → 隐藏 Subtype
  只有子类型是 Customer（Technical Overview / Walkthrough）时才显示 Named customer，并且必填。
- **现状（10/27 只读核对 Demo Video 库）**：VideoType 选项是 Technical Overview、Technical Walkthrough、Technical Teaser、
  Presenter Support、Other（还没有 Experience Asset；Presenter Support 作为类型目前没有视频在用）。VideoSubtype 选项是
  Feature、Solution、Customer、Release、N/A（还没有 Product、Social、Attract Loop、Presenter Support、XDP Clip；
  Release 有 3 个视频在用）。6 个视频的子类型是 Customer 但没填 Named customer。
- **做法**：类型与子类型的对应关系放在一处（upload_targets），服务器也按它校验，网页表单和 A1 的编辑对话框共用；
  API 先只给提醒（同 A11）。Hub 的 Video Type 筛选要加上 Experience Asset。
- **要先定 / 你来做**：
  1. 在 VideoType 加 "Experience Asset"；"Presenter Support" 这个类型要删掉吗（0 个视频）？
  2. 在 VideoSubtype 加 Product、Social、Attract Loop、Presenter Support、XDP Clip（原文 "Sovial" 应为 Social？）。
  3. Release（3 个视频）不在新规则里：保留给已有视频、不再提供，还是改成别的子类型？
  4. 已有的 6 个 "Customer 但没有客户名" 的视频：保持原样，等下次编辑时再补（编辑时会要求填）？
- **工作量**：约 1 天。
- **10/27 已定并已做，已上 staging**：你在 SharePoint 加 Experience Asset 类型，删掉 Presenter Support 类型（改作
  Experience Asset 的子类型）；子类型加 Product、Social、Attract Loop、Presenter Support、XDP Clip。Release 保留给那 3 个视频，
  新建时不再提供。缺客户名的 6 个视频保持原样，下次编辑时要求补填。SharePoint 还没有的子类型，表单会注明缺哪些。

### A16. 功能使用统计：多少人用了哪些功能（Liwei 11/16）
- **来源**：Liwei 想知道 My Hub（11/13 上线）有多少人真的在用；以后别的功能也要能这样看。
- **现状（11/16 核对代码）**：
  - 使用记录只有 4 种事件：view、preview、download、search（`json_repo.USAGE_EVENTS`，存在 `owned/usage_events.jsonl`），
    都是关于 demo 的。Hub 是单页应用，打开 My Hub、User guide、Get help 等只改地址栏的 `#`，服务器不知道，也就没有记录。
  - 能间接看到一部分：每人的收藏存在 `owned/me/<摘要>.json`（带收藏时间），播放列表存在 `owned/playlists/`，所以能数出
    "多少人收藏过 / 建过播放列表"，11/13 以来的都在。但只打开 My Hub 看、不点收藏的人没有记录；recently viewed
    对每个看过 demo 的人都会写，不能算用过 My Hub。
  - 所以，11/13 到这一项做好之前"打开过 My Hub 的人数"补不回来，收藏和播放列表的人数能补。
- **建议做法**：
  1. 新事件 "feature"，只接受一份固定的功能名单（名单写在代码里，网页发来名单外的名字就丢掉）。网页在打开某个功能时发一次；
     同一人、同一功能、同一天只记一次。
  2. 记人的规则和现在一样：PTC 员工记邮箱，partner 只记 "external"。
  3. Admin → Hub usage 加一张"功能使用"表：所选时间段内每个功能的使用人数（PTC 和 partner 分开）和天数，可以按周看趋势。
     My Hub 那一行另外显示"收藏过 / 建过播放列表的人数"（从现有文件数，包括 11/13 以来的）。
  4. A9 预览中不记（加进 A9 计划里"静默丢弃"的统计请求名单）。
- **已定（Liwei 11/16）**：
  1. 功能名单就是这 11 个：My Hub、收藏、播放列表、高级搜索、表格视图、User guide、Get help、New Asset Inquiry、
     Share Internally、Create DemoBoard、Report asset。以后加功能 = 名单里加一个名字。
  2. 同一人、同一功能、同一天只记一次。
  3. **只在 Admin → Hub usage 显示**；Hub activity 页（`#/activity`）不显示。
  4. **先做 A16，再做 A9**（My Hub 的数据早几天开始积累）。A9 做的时候把 A16 的接口加进"静默丢弃"名单。
- **工作量**：约 1 天。和 A9 互不依赖。
- **11/16 已做，本地完成，未提交、未上 staging**：
  - 后端：`backend/services/feature_usage.py`（名单、每人每天一次、汇总）；`POST /api/assets/feature-event`（名单外的名字静默丢弃；未登录不记；partner 只记 external）；`json_repo.USAGE_EVENTS` 加 "feature"；`/api/admin/usage` 多返回 `features`。
  - 前端：`static/js/hub/features.js`（每个浏览器每天每功能只发一次）。打开 #/me、#/guide、#/help、#/request、#/search、#/playlist 时发；点 Share Internally、Create DemoBoard、表格视图时发；加星标成功、新建或改播放列表、打开 Share feedback 时发。Admin → Hub usage 底部新增 "Feature use" 表：PTC 人数、partner 访问次数（partner 匿名，不是人数）、使用天数、按周的人数趋势，另有"持有星标的人数 / 建过播放列表的人数"（从文件数，包括上线前）。
  - 顺手修了 `usage.js` 里 `renderSearches` 末尾引用未定义的 `zero`：它会在画完搜索表后抛错，所以放在它后面的绘制不会执行。
  - 测试：`tests/test_feature_usage.py` 8 项；全部 1100 通过。本地用假管理员（`admin-test`）看过 Admin 表，6 个功能的事件能写入并显示。
  - **A9 要做**：把 `POST /api/assets/feature-event` 加进预览期间"静默丢弃"的名单。
  - 注意：Favorites 只算"加星标"，不算取消；Table view 算打开过表格（包括浏览器记住了表格的人）；"Report asset" 是打开 Share feedback，不是提交。

---

## B. 要先定方向

### B1. 点赞、评论与作者通知（Liwei 10/20 的设想）—— 建议暂缓
- **Summit 的意见**：倾向用 Report asset（A2）代替开放评论和社交式点赞。建议暂缓 B1；其中"作者 / 负责团队
  收到通知"和"通知设置页"的设计并入 A2 和 S1。以下保留原设想备查。
- **来源**：9/8、9/9 与 Elio 的会议（评论）；Liwei 2026-10-20 扩展为点赞、评论、评论点赞、
  作者邮件通知和退订。
- **要解决的**：作者看不到对自己 demo 的反馈；使用者没有地方问问题、补充用法。补上 Hub activity
  之外的"质量"信号。
- **建议的存储**：
  1. **评论**存 SharePoint 列表 "Hub Comments"：DemoId（索引）、作者邮箱、正文、回复哪条（只允许
     一层回复）、状态。团队能在 SharePoint 里管理和导出，Power Automate 能直接接。作者写成邮箱文本
     （Person 列 Hub 写不了）。
  2. **点赞**（demo 和评论的）存 Hub 自己的数据：只是"谁赞了什么"，条数多、要即时切换和计数，
     放列表里会慢，也没人需要在 SharePoint 里看。
  3. **退订设置**存 SharePoint 列表 "Hub Notification Settings"：发信的 Power Automate 流程要能读到。
- **通知的建议**：
  1. 新评论：即时发邮件给作者（和被回复的人），用 Power Automate 监听 Hub Comments，Hub 不自建发信。
  2. 点赞：不要每次都发，容易变成垃圾邮件；每周一封汇总："你的 demo 本周收到 N 个赞、M 条评论"。
  3. 退订：邮件底部一个链接，打开 Hub 的"通知设置"，可分别关闭评论通知和每周汇总；
     以后的订阅功能（S1）也用这个页面。
- **前提：知道"作者"的邮箱**。Hub 现在只存了文件创建者的显示名（如 "Hughes, Paul"），没有邮箱。
  要么同步时一并读取创建者邮箱（待核实 Graph 是否返回），要么先做 A4 的 Demo Owner 列。
  代传的 demo（如 Lamborghini）会发给代传人，也需要 A4 来纠正。
- **顺带的好处**：点赞数可以做成排序 "Most liked"、在 Hub activity 里展示。
- **要和 Elio 定**：
  1. partner 能否点赞、评论、看到评论。建议：评论只对 PTC 员工开放（内部讨论，且 partner 必须匿名）；
     partner 可以点赞，只计入总数。
  2. 点赞是否公开"谁赞了"，还是只显示数字。
  3. 评论的管理：本人可编辑和删除；管理员可删除任何评论；是否需要审核。
  4. 评论挂在 demo 上即可，还是要细到单个文件。
- **工作量**（粗估）：demo 点赞 1 天；评论区（列表、界面、一层回复、编辑删除）2–3 天；评论点赞半天；
  通知设置和退订 1 天；Power Automate 流程由你配置约半天。合计约 5–6 天，可分两期：
  先点赞 + 评论，再通知和退订。
- **依赖**：A4（Demo Owner），以及你建两个 SharePoint 列表。

### B2. 删除重复视频
- **来源**：管理层 10/02 第 4 项。
- **要先定的事**：
  1. 指的是哪种重复：同一视频同时在 Consensus 和 Demo Video（迁移后会变多）、同一视频既是
     单独视频又在某个 VDK 里、还是不同 demo 用了同一个标题（本地数据 14 个标题共 30 个 demo）？
     需要一个具体例子。
  2. "删除" = Hub 里合并成一张卡片（来源都保留，建议这样），还是删源文件（Hub 不会做）？
  3. 合并时保留哪个：建议 SharePoint 版本优先（能预览和下载），其次发布日期新的。
- **工作量**：定下来后 2–3 天。

### B3. 整个 kit 打包成一个 zip 下载（"Download all"）
- **来源**：9/8 笔记；`docs/download-kit-zip-notes.md`。
- **现状**：可行性已验证：服务器按 Graph 列出文件，边读边打包。
- **要先定的事**：要不要做；大小上限（如超过 2 GB 改为跳转 SharePoint，现有 6 个 kit 超过 2 GB）；
  要不要包含 CAD 文件。风险：所有字节都经过 App Service，下载不能断点续传。
- **工作量**：2 天。

### B4. 主页 dashboard 的范围 —— 已定，见 S2（对 PTC 员工公开的 Dashboard）

### B5. 缩略图：网页上传可选帧或传图，API 默认用 SharePoint 自动画面（待与 Elio 讨论）
- **来源**：Liwei，2026-10-20 / 21。许多 demo 只有生成的封面：没有故事页的 kit、通过 Hub 上传的视频
  （没有 Brightcove 海报）。本地粗算约 400 个 kit 有视频、没有图片。
- **实测（2026-10-21）**：随机抽 24 个真实视频，取 SharePoint 自动生成的缩略图：没有一张黑屏或偏暗，
  都是视频中间的实际画面；个别不理想（一张登录页、一张带字幕）。所以自动画面是可靠的默认值，
  不再需要服务器截第 3 秒。（scratchpad/video_frames.py）
- **分工（Liwei 10/21 定）**：
  1. **API 上传**：默认用 SharePoint 自动画面，调用方什么都不用做。保留一个**可选**字段 `thumbnail`，
     把文件列表里的某张图标为缩略图（Seb 的 AMP 本来就截第 3 秒，愿意就顺手传上来）；不填不影响现有脚本。
  2. **网页上传**（Create New Demo 的 Files 一步，"Thumbnail" 三选一）：Automatic（默认，SharePoint 自动
     截取，注明"上传后自动生成"）；Pick a frame（在浏览器里播放刚选的视频，拖到想要的画面点
     "Use this frame"；播不了的格式提示改用上传图片）；Upload an image（选 JPG/PNG，当场预览 16:9 卡片）。
  3. **已有 demo**：同样用主视频的自动画面，几百个只有生成封面的 demo 立刻有图。
- **存储**：选了帧或传了图时，图片作为普通文件存进 demo 文件夹，用文件级是/否列 `HubThumbnail` 标记
  （和 PreviewVideo 同一种做法，需要你在两个库各加一列）。自动画面什么都不用存。
- **封面优先顺序**：自选图片或帧 → 故事页图片 → Brightcove 海报 → 主视频自动画面 → 生成的封面。
- **工作量**（合计约 3 天）：自动画面约半天；网页上传图片约 1 天；网页选帧约 1–1.5 天；API 可选字段约 2 小时。
  自动画面不依赖任何人，可以先做。
- **要和 Elio 定**：这个分工是否可行。（已有 demo 怎么换图已定：在 A1 的 Details 原地编辑里一起改，
  权限用 Edit metadata。）

### B6. 在 Hub 里编写 demo 介绍，SharePoint 只当数据存储（Seb 的设想，待讨论）
- **来源**：Seb，2026-10-21 会议；由 Jorge 的 IPL 故事页引出。
- **现状**（e945cae，staging v2026.3.140）：Hub 已能读取作者在 SharePoint 页面里写的简介、分节和文件顺序，
  合并进 demo 页面。实测 278 个页面：4 个故事页（Hill、Bobcat、E&HT、SDV）分节显示，56 个文字页显示全文，
  218 个普通页不变。页面仍然只能在 SharePoint 里编辑。
- **设想**：作者直接在 Hub 的 demo 页面里写简介、加小标题、把文件拖进各节；内容由 Hub 写回 SharePoint
  （demo 文件夹里一个 `hub-overview.json`），不再需要单独做 SharePoint 页面。
- **好处**：PM 不用学 SharePoint 页面编辑；所有 demo 格式统一；只在一个地方维护；用 Hub 新建 demo 时
  可以一步写好介绍；权限沿用 A1 的 Edit metadata。
- **要讨论的**：
  1. 已有的 SharePoint 页面：继续读取，两者并存（Hub 写的优先）；还是一次性导入 Hub 后不再维护页面？
  2. SharePoint 页面是否还被别处引用（Seismic、邮件、Teams 链接），能否停止更新？
  3. 编辑器范围：建议只做文字、小标题、列表和文件分节；是否还要图片、嵌入视频、按钮？
  4. 谁能编辑：demo 作者本人 + Edit metadata 持有者？改动是否需要审核？
  5. 存储：文件夹里的 JSON 文件（随文件夹移动和归档，建议这样），还是 SharePoint 列表（便于汇总查询）？
- **工作量**（粗估）：编辑器（文字、小标题、列表、拖放分节）2–3 天；写回与同步 1 天；导入已有页面半天。
  合计约 4 天。
- **依赖**：A1（同一个编辑入口和权限）；和 A10（模板）一起设计。

### B7. 搜索文档内容和视频字幕（Summit，团队评估）
- **来源**：Summit：现在能搜到包里的文件名，但搜不到文档里的文字和视频里说的话。
- **可能的做法**：
  1. 文档：同步时提取 PPTX、DOCX、PDF 的文字，存成搜索索引（只对常用文件做，控制同步时间）。
  2. 视频：用 AMP 的字幕（S5 的索引文件里已有）；或 SharePoint / Stream 自动生成的字幕（要先确认能否读取）。
- **要定**：值不值得做、先覆盖哪些内容；和 S5 的索引文件一起设计最省事。
- **工作量**：调研半天；文档文字 2 天；字幕看来源。

### B8. Internal only、Customer facing 和 Unindexed 的关系（Liwei 10/27 转来，待讨论）
- **来源**：创建视频表单的讨论中提出（截图里的 "Internal only — files open only for people with access to internal content"）。
- **现状**：两个独立的设置。Customer facing（是/否，SharePoint 列）表示能否直接给客户看；Internal only（Hub 的 Open/Internal）
  表示文件只有能看内部内容的人能打开，partner 永远不能。还没有 "Unindexed"。
- **要讨论的**：
  1. "Unindexed" 指什么：不出现在 Hub 的列表和搜索里、只能通过链接打开？还是不进 Consensus / 搜索引擎？
  2. 三者是否合成一个 "可见性" 选项（如 Customer facing / Internal only / Unindexed 三选一），还是保持独立的勾选？
     注意 Customer facing 和 Internal only 可以同时成立（能给客户看，但 partner 不能下载），合并时要说清楚。
  3. 对已有内容的影响：现在 Admin 的 "Hidden" 已能把 demo 从 Hub 移除；Unindexed 是否就是它的一个对外版本。
- **工作量**：定下来后 1–2 天。
- **10/27 备注**：先记录，等 Liwei 和 Seb 开会，由 Seb 说明具体要什么。
- **Seb 的定义（来自 "TMH To Do: Permissions / APIs / More" 会议的 AI 总结，Liwei 10/30 转来）**：Not Indexed 是发布前的审阅状态，放在发布后的 Low。
  不出现在搜索和首页（包括 Recent 等发现区域）；详情页照常，有链接的人能打开，页面设计不变，只加一个 "Not Indexed" 标签；管理员仍能找到和管理。
  用途（Elio）：页面已经可以发给别人审阅，但还不想让所有人在 Hub 里看到。和 Archive 不同：Not Indexed 是不被发现但可访问，Archived 是移出 Hub。
  细节待 Liwei 确认后再开发。
- **建议的做法（10/30，未开发，新功能延后到发布之后）**：约 1 天。和归档一样在列表层过滤，按链接仍能取到，但不限制谁能打开。不出现在搜索、筛选、首页、Recent、Featured、Related demos；详情页加 "Not Indexed" 标签；Content to review 加一个视图用来查找和管理；在 Manage 标签和 Content to review 批量设置，记进 Admin log。
  - **它不是权限控制**：登录的人有链接就能打开，ID 由标题生成，可以猜到；要限制访问仍用 PTC Only 或 GXC。
  - **Hub activity**：通过链接打开后不应出现在 "Most used content" 里，和 GXC 一样只对有 Maintain content 的人显示。
  - **要定**：① 谁能找到（建议 Maintain content，Seb 说的是管理员）；② Create New Demo 和 API 是否加这个选项（建议加，默认公开）；③ 状态存哪里（建议 Hub 自己的数据，不改 SharePoint 的列）；④ Partner 能否按链接打开（建议能，文件权限规则不变）。
  - **顺带**：隐藏的 Value Roadmap 标签里有 "Not indexed yet"，意思是还没有 AI 索引；S5 重新打开标签时改掉，以免混淆。

### B9. 已出售产品的内容：展示、隐藏，还是加一层权限（团队讨论，Liwei 10/30 转来，等 Jamie 和团队决定）
- **来源**：团队 10/30 的聊天，由 Serge 找不到 Coast Guard 和 Servigistics 视频引出。一方认为团队做的内容都应该能搜到，IoT 的旧内容在 Schneider 收购的背景下仍有价值；另一方说 Velotic 拥有这些 IP，曾被要求从 Consensus 删除。也有人提议作为 "historical" 内容保留，设成 Internal。
- **现状**：产品属于已出售产品（ThingWorx、Kepware、Vuforia、Integrity 等，`taxonomy.DIVESTED_PRODUCTS`）的 demo，在 `json_repo` 的统一读取入口被去掉，对所有人都不存在，管理员也一样。10/30 直接读 SharePoint 估算：Demo Catalog 的 763 个里约 86 个被隐藏（ThingWorx 64，Integrity 9，Kepware 4，其余是 DPM 等），未和 Hub 的同步结果对过。IoT Gallery 从未迁移，所以 DPM Cellfab（6316485538112）这类视频不在 Hub 里，也不在 GXC_Migration_V1 里。
- **要先定的事**（前一项不解决，后面的不用谈）：
  1. **Jamie**：这些内容 PTC 还能不能保留？如果 IP 属于 Velotic，只给少数人看也不行，权限层解决不了。
  2. **谁可以看**：只有 TDD、所有 XC，还是全部 PTC？聊天里 "Truth 是给谁的" 没有结论。
  3. **Navigate 算不算**：聊天里说要谨慎展示，它现在按 ThingWorx 一起被隐藏。
  4. **IoT Gallery 要不要迁移**：只加权限看不到它，要另做一次迁移，放进受限的库。
- **建议的做法（10/30，未开发，新功能延后到发布之后）**：Jamie 答复前不做。默认只给管理员，对其他人和现在一样，所以晚做不影响任何决定。
  - **可以保留**：加一个权限，如 "Access retired products"，默认只给管理员和指定的组，partner 永远不能有；和 GXC 一样在统一读取入口判断，列表、搜索、相关推荐、缩略图都经过这里。还要定产品筛选和导航是否显示这些产品。
  - **不能保留**：不做权限层，隐藏规则不变；另外处理 SharePoint 里的这些 demo，以及 GXC 表里的 42 行（下面）。
- **发布前的临时做法**：GXC Video 已经是受限的库，不用写代码。GXC_Migration_V1 有 42 行的 Tag 带已出售产品：GXC tab 37 行只有 GXC 组能看到；Usual tab 5 行（V1 第 147、148、165、172、173 行）进 Demo Video 并设为 PTC Only（Seb 10/30），要在每个 slot 上标记；partner 看得到标题，但打不开文件。这些行没有 Product，所以不会被隐藏规则去掉；之后把 Product 设成这些产品，视频就会从 Hub 上消失。
- **可能被误伤，要确认（未在 Hub 上逐个核对）**：5 个名字是 Codebeamer 的 VDK，Product 标成 Integrity Lifecycle Manager；4 个同时带 Creo 或 Windchill 的 demo（如 "Digital Engineering Overview VDK v.1"），只要有一个产品是已出售的，整个 demo 就被隐藏。前者可能只需改 SharePoint 的 Product；后者要定规则。
- **工作量**：Jamie 和受众定下来后，权限层约 1–2 天；IoT Gallery 迁移另算，要先看表。
- **依赖**：Jamie；团队的决定；发布之后。
- **11/02 会议的结论**：IoT 和 AR 的视频由 Christine 给表，和 GXC 一样迁进 GXC Video，按 B10 的规则展示。Demo Catalog 里已出售产品的套件（ThingWorx 64 个等）暂时保持对所有人隐藏，以后再考虑移进 GXC 或更新（Liwei 11/02）。上面的权限层和 Admin 隐藏页先不做。法务认为这些内容可以内部使用（Liwei 11/02）。

### B10. GXC 内容不公开列出，PTC 凭链接可看（11/02 会议定，Liwei 转来；已完成，11/16 Liwei 确认；用非 GXC 账号的实测和 production 上标记 3 个 Lamborghini 仍待确认，见文末 11/04 状态）
- **来源**：11/02 会议对 B9 的结论。新迁入的 IoT、AR 视频和原有的 113 个 GXC 视频都按这个规则。
- **规则**：
  - **GXC 组**：只能用关键字搜索，或按年份浏览（Published 的年份）找到。不在左边导航、下拉筛选和首页，不计入任何计数；用了年份以外的筛选（Segment、Video Type 等）就不出现；没有 IoT、AR 筛选。
  - **其他 PTC 账号**：搜不到，列表里也没有；拿到链接能打开和预览。下载和 GXC 组一样，由 Admin 的 "Allow GXC downloads" 决定。SharePoint 里打不开（GXC Video 只给 GXC 的 SharePoint 组），所以不显示 Open in SharePoint。Hub activity 不显示他们看过的 GXC 内容，和现在一样。
  - **Partner**：永远不能。
- **现状**：没有 "Access GXC videos" 的人打开链接是 404，GXC 组的人在列表、导航和筛选里都能看到。现在的规则比新规则严，所以先 swap 再改不会泄露任何内容。权限的说明文字（"Without it they do not exist on the Hub"）也要改。
- **随机 id（单独一项，可以分开做）**：现在的 id 是 `gxc-` 加标题，比如 `gxc-lamborghini-tech-overview`，知道标题就能拼出链接。改成由 SharePoint 文件夹 id 生成、猜不出来的 id，不用另存对照表；Hub activity 里的 GXC 事件也就不再带标题。要在链接对 PTC 开放之前或同时上线。GXC 现在只在 staging，现在改不影响任何人的链接；swap 之后再改，就要处理旧链接。
- **Lamborghini 特例（Liwei 11/02）**：只给 GXC 组，凭链接也不能打开，也就是保持现在的 404。做法待定：单独标记为"仅限 GXC 组"、归档，或单独建索引。先列出哪些算 Lamborghini 并确认：GXC Video 里的 Lamborghini 视频；Demo Video 里待归档的 `video-lamborghini-tech-overview`；Demo Catalog 的 Lamborghini IPL（现在对 partner 关闭，不在 GXC 里）。
- **每人一个链接（Liwei 11/02 定，只用于 GXC）**：每个人打开 GXC 详情页时，拿到自己的标识，比如 `.../demo/gxc-7f3k9q?s=Xb82Lm4QzT`。标识是随机的，不含名字或邮箱，对应关系存在服务器上（每个 slot 一份，Staging 和 Production 的链接互不通用）；同一人、同一 demo 的标识不变，伪造或改动后失效。
  - 打开页面后，地址栏换成看的人自己的标识；Share Internally 和 GXC 组搜索结果里的卡片链接也带上这个标识。
  - B 用 A 的链接打开时，记下"B 何时通过 A 的链接打开了哪个 demo"，B 的地址栏随后换成 B 自己的标识。B 可以再转发，C 打开时记成"通过 B 的链接"，整条链都能查到。
  - 非 GXC 组的人必须带有效标识才能打开，没有标识或标识无效都打不开。GXC 组的人不受限制。
  - 不做过期。管理员可以作废某个人发出的所有链接。
  - Admin 里按 demo 或按人查看谁的链接被谁打开过，可以导出 CSV，只有管理员能看。
  - 限制：只能追查，不能阻止截图、录屏、共享屏幕，也阻止不了下载后转发（如果下载开关打开）。真正不能外传的内容按 Lamborghini 的方式处理。
  - **文件也要管住（11/02 复查补上）**：预览、下载、缩略图和 Download Kit 都按 id 直接请求，只在详情页检查标识的话，可以绕过页面直接拿文件。做法是：B 第一次用有效链接打开时，记一条授权（B 可以看这个 demo，经由 A）。这条授权放进 `get_repo(user)` 的统一读取入口，和现在的 GXC 判断在同一处；查不到授权，这个 demo 对 B 就不存在。
  - **作废要连带**：作废 A 的链接时，经由 A 拿到授权的人（B），以及 B 再转出去的人（C），授权一并作废。
  - **告诉用户链接是个人的**：GXC 详情页和 Share Internally 旁边写明 "This link is personal to you. The Hub records who opens it." 按人记录分享关系，Seb 和 Elio 已同意（Liwei 11/02）。
  - **共用的 Admin 密码登录**（`ADMIN_USERNAME` / `ADMIN_PASSWORD`，"admin-session"）：已于 10/30 从两个 slot 去掉，现实中没人能这样登录；代码还在（D2）。为保险起见，GXC 的判断里让 "admin-session" 看不到 GXC，D2 清理时一起删。本地开发账号也有 GXC 权限，只在本地，不影响 slot。
  - **分享记录保留多久**：和现在的使用记录一样。
- **Lamborghini：加"仅限 GXC 组"标记（Liwei 11/02 同意）**：有这个标记的内容，非 GXC 的人带着有效链接也是 404，Share Internally 不显示。不用归档：归档内容对 Maintain content 的人可见，而这些人不一定在 GXC 组，GXC 组的人反而看不到。约几小时。Demo Catalog 的 Lamborghini IPL 算不算在内，还要定。
- **不公开列出要覆盖的地方**：首页各栏（Recently published、Editor's picks、首页推荐）、左边导航和所有下拉筛选的计数、相关推荐（GXC 页面上的和普通页面上的）、S2 的公开 Dashboard 和内容统计、Hub activity 的 "most used"、以后的 S1 邮件订阅。年份这一项的计数例外，对 GXC 组的人包括 GXC，否则数字和结果对不上。DemoBoard 不涉及（只用于有 Consensus id 的 demo）。
- **GXC 组的卡片上也显示 "GXC only"**：现在只有详情页显示，卡片上也显示，让他们分享前就知道是受限内容。
- **随机 id 不用赶在 swap 之前**：保留旧 id 到新 id 的对照，GXC 组的人用旧链接会跳到新链接，其他人仍然 404；Hub 自己按 id 存的数据（元数据修改、使用记录等）一次性改过去。生成 id 的密钥是新的设置，两个 slot 各设一个，写进 SWAP-CHECKLIST。文件夹重建后 id 会变。
- **分两步上线**：第一步，随机 id 加不公开列出，不扩大任何人的访问范围；第二步，个人链接、授权、Lamborghini 标记和 Admin 查看页，这一步才把链接开放给 PTC。
- **swap 之后到 B10 上线之间**：GXC 组的 30 人按现在的规则，在导航和筛选里能看到 GXC 内容，包括这段时间迁进来的 IoT/AR 视频。只有 GXC 组看得到，可以接受。
- **测试**：要一个真实的非 GXC PTC 账号（比如 Team Member 里不在 GXC 名单上的同事），和第二个 GXC 账号来测 A → B → C。
- **IoT/AR 表**：Christine 给表后先只读检查再传。表里有 Operator Advisor 或 SCPA 的视频也照传，传完由 Liwei 归档（11/02）；GXC 里已有的 Beneteau（OA）和 Vestas（SCPA）两个视频保持不动。受众：GXC 组的 30 人能搜索和分享，其他 PTC 员工只能通过分享的链接看。tab 名带 "(GXC Gallery)" 才会进 GXC Video。`hub_products` 留空（Liwei 11/02），这样不受已出售产品的规则影响，不用改代码。但关键字搜索不读 HubProducts 和 Segment。原想填 `products`（托管元数据的 Product，只用来搜索），11/02 查过行不通：Hub 的应用读不到这个术语集（termStore 请求返回空），填了会被当成未知产品，验证不通过。所以 `products` 也留空，把 "ThingWorx"、"IoT"、"Vuforia"、"AR" 这类词写进 Gallery Section（自由文本，会被搜索）或长描述。GXC Video 的 Gallery 选项只有 PTC Gallery 和 GXC Gallery，用 GXC Gallery；Segment 有 IoT、AR 可选，可以填，但它不会被搜索，也不是筛选项。先查和 Demo Video、GXC Video 有没有重复，有就归档 Demo Video 那份。
- **工作量**：不公开列出约 1–2 天；随机 id 约半天；每人一个链接和授权约 1.5–2 天；Lamborghini 标记几小时。合计约 3.5–4.5 天，分两步上线，排在发布之后。
- **依赖**：Christine 的表；发布之后，或 swap 之后。
- **11/03 Liwei 改了规则（对 GXC 组）**：Home 上也显示 GXC（Serge 在 Home 按 Type 找不到会以为没有数据），搜索、Advanced Search、Published（年份和年龄档）、Recently published 都能看到；维护页面（Content to review、Admin 列表）显示 GXC，只给能看 GXC 的人；GXC 组的卡片标 "GXC only"；所有 Lamborghini 都算 "GXC group only"，这个标记放到最后做。11/03 再定：**对 GXC 组，GXC 在所有地方都当普通内容显示**（导航、筛选和计数、相关推荐、Dashboard、"most used" 都不藏），只多一个 "GXC only" 标识。所以上面"不公开列出"那几条对 GXC 组作废；没有 Access GXC videos 的人照旧完全看不到，到第二步才凭个人链接打开。
- **11/03 "GXC only" 标识已做，本地完成，未上 staging**：搜索结果的卡片、表格视图、Content to review 的行都显示（和详情页同一个提示）。Admin 页面的列表还没加。
- **11/03 第二步（个人链接）已做，本地完成，未上 staging**（Lamborghini 标记除外）。Liwei 11/03 定：A 离开 GXC 组后链接照旧有效，只有作废才失效；作废可以按人，也可以按人加视频，都连带下游；Admin 记录页要 View Admin 加 Access GXC videos，作废要 Manage users & groups；B 有授权后不带标识也能打开；非 GXC 的人没有"分享给我的"列表；GXC 组的人通过别人的链接打开也记录。
  - 标识是 `?s=` 加 22 位（每人 6 位随机代码 + 16 位 HMAC，密钥由 `GXC_ID_KEY` 派生，不另设），对同一人同一视频不变，不存表；代码存在 `owned/gxc_share_people.json`。授权在 `owned/gxc_grants.json`，打开记录在 `owned/gxc_opens.jsonl`，作废记录在 `owned/gxc_share_state.json`（`backend/gxc_shares.py`）。
  - 授权在 `deps.get_repo` 里生效：页面、文件、缩略图、下载能打开，列表、搜索、计数、相关推荐、首页推荐都没有。非 GXC 的人看不到 Open in SharePoint；admin-session 不再有 Access GXC videos。
  - 页面：地址栏、Share Internally、卡片和表格链接带看的人自己的标识；GXC 详情页按钮下面写 "This link is personal to you. The Hub records who opens it."；Admin → Content access 加了 "GXC personal links"（按人或视频查、CSV、作废）。
  - 本地只能用开发账号（有 GXC 权限）在浏览器里看；非 GXC 账号打开、链式 A → B → C、作废连带只在自动测试里验证过。上 staging 后要一个非 GXC 的 PTC 账号实测。
  - 11/03 补上：非 GXC 的人通过链接看 GXC 视频，不进 Hub activity 和 Admin 的 Hub usage（使用记录照常写入，`gxc_shares.without_link_views`）；Admin 各列表在 GXC 视频标题后显示 "GXC only"（`admin/util.js` 的 `gxcMark`）。
- **11/04 "GXC group only" 已做，本地完成，未上 staging**。范围（Liwei 11/03 邮件，Elio 11/04 回复 "That looks good to me"）：只有 GXC Video 里的 3 个 Lamborghini 视频（Lamborghini Technical Overview、Lamborghini Engineering - Presenter Support、Lamborghini Manufacturing & Service Presenter Support）；GXC 以外的 7 个 Lamborghini 内容可见范围不变，Consensus 的两个营销视频继续对所有人开放、customer facing。
  - 做法：Admin → Content access → GXC personal links → "GXC group only" 里逐个标记（要 Manage users & groups 和 Access GXC videos），记进 Admin log，存在 `owned/gxc_group_only.json`。标记后：不生成个人链接，没有 Share Internally 和文件的 Share，以前发出的链接打不开，已有的授权立刻作废（记为一次作废）；取消标记也不会恢复这些授权。卡片和详情页显示 "GXC group only"。
  - **上 staging 后由 Liwei 在 staging 上标这 3 个**；swap 之后 production 也要各标一次（标记按 slot 分开）。
- **11/04 状态**：第二步和 "GXC group only" 已上 staging，3 个 Lamborghini 视频已在 staging 标记。IoT/AR 135 个视频已迁进 GXC Video 并同步（GXC 共 248 个，核对记录在 `docs/iot-ar-migration-2026-11-04/staging-check.md`，不提交）。
  - **待测（以后再做）**：Liwei 和我都没有非 GXC 的 PTC 账号。有了以后在 staging 测：非 GXC 的人不带链接打不开；带个人链接能打开并拿到自己的链接；A → B → C 链式；作废连带下游；"GXC group only" 的视频带链接也是 404。还需要第二个 GXC 账号。
- **11/03 随机 id 已做，本地完成，未上 staging**：`gxc-` 加 16 位 base32，HMAC-SHA256（`GXC_ID_KEY`）算 SharePoint 文件夹 id（`video_sync.gxc_id`）。Azure 上没设密钥，GXC 同步就失败，不生成 id；本地用固定的开发密钥。第一次同步时，`json_repo.adopt_new_ids` 把 owned 里旧 id 的数据（归档、stats、编辑、相关推荐、使用记录等）改成新 id，Admin log 和登录、权限记录不改；旧 id 在 identity 里记 `renamed_to`，GXC 组的人打开旧链接会看到新 id，其他人 404。**上 staging 之前要先在 staging 设 `GXC_ID_KEY`（slot setting）**，否则 staging 的 GXC 同步会失败。SWAP-CHECKLIST 已写。

---

## C. 等别人

| 项目 | 等谁 / 什么 | 到了以后做什么 |
|---|---|---|
| C1. Consensus 内容迁移到 Demo Video | Elio 向 Myles（Consensus CSM）要的库导出 | 对照清单已做好；按导出跑迁移，视频带 Consensus ID |
| C2. Playlists 与 DemoBoard | C1 完成；Consensus 是否允许程序创建 DemoBoard | 按 10/07 定的模型：playlist 是单独条目，组成视频记 playlist ID。Summit 新设想：在 Hub 里把多个 demo 放进"剪贴板"，一键生成 Consensus DemoBoard（只链接不重传，可给某个客户专属链接、带个人介绍、以后可补内容，保留历史可复用） |
| C3. 对外分享 / 接 Consensus AI Assistant | Christine 和 Serge 的政策决定；D11 安全审查 | 分享按钮目前隐藏。Summit 讨论的方案：公开链接（可加留资）给没有 Consensus 许可证的人用，有许可证的人用 Consensus 给某个客户生成专属链接，两者并存；只有 customer-facing 的内容显示对外分享；需要对外分享时才把视频传到 Consensus，不再多处维护 |
| C4. Value Roadmap（AMP） | —— | 已并入 S5、S6（Serge 10/23） |
| C5. 其余 flagship story | Cody | Bobcat、Lamborghini 已是正式文件夹；Hill Helicopter、SDV Automotive、E&HT、Medtech Quidel Ortho 待确认 |
| C6. Partner 数据可否做区域级汇总 | Elio 问 legal（Chris McCrell） | 目前 partner 完全匿名 |
| C7. 命名、版本和分类规范 | 团队（Summit 后续任务） | 如 Jetstream 有些视频标题和时长几乎一样，分不清。规范定了以后：Hub 按规范显示版本、上传时校验命名 |
| C8. Release Notes 怎么关联 | 团队 | 继续作为 SharePoint 文档链接，还是在 Hub 里自动关联到对应产品版本的 demo |
| C9. LDK 用视频还是脚本 | 团队向一线调查 | 结果影响 A10 的模板（脚本节、视频节）；AI 从视频生成脚本是远期方向 |
| C10. 导航栏加更多产品 logo（Serge 11/05，如 Servigistics；已转给 Elio、Seb） | Marketing 提供 logo 文件（SVG 或透明 PNG），以及哪些产品要上导航栏 | 加进导航栏；每个产品点进去是它的列表，和现在的 Windchill、Creo 一样。发布后做 |

---

## D. 运维与技术债

| 项目 | 为什么 | 怎么做 | 工作量 |
|---|---|---|---|
| D1. **备份 owned 数据** | 权限组、Admin log、审核记录、归档、使用历史只在 Azure Files 上，丢了找不回。**10/30 Liwei 已备份完毕** | Portal 里给两个 share 开快照或 Azure Backup | 完成 |
| D2. **关掉共享密码登录** | **10/30 两个 slot 都已关闭**（Liwei 删了 production 的账号和密码，已确认 SSO 仍能进 Admin）。还剩代码清理 | 删相关代码 **11/29 未删，先停下（WS-N）**：本地开发进 Admin 只能靠共享密码。两个 checkout 的 `.env` 都设了 `ADMIN_USERNAME`/`ADMIN_PASSWORD`，没设 `AUTH_MODE`（即 disabled）；disabled 下的本地开发账号没有 View Admin 和 Manage users（`access._ADMIN_ONLY`），`/api/admin/session` 也只认已登录的人或共享密码。直接删掉，本地就打不开 Admin。另外 11 个测试文件用共享密码登录来测 Admin 接口。要删得先定本地怎么进 Admin：比如 disabled 模式下让本地开发账号也有 Admin 权限（App Service 上不允许 disabled），或者本地也用 OIDC | 代码清理半天，等 Liwei 定本地进 Admin 的方式 |
| D3. 安全响应头 | **10/30 已做**（5187024）：nosniff、只允许 Hub 自己嵌入、Referrer-Policy，HTTPS 的 slot 加 HSTS | —— | 完成 |
| D4. 同步失败提醒 | 失败只记在 Admin 里，没人知道 | 失败时往 Hub Tasks 写一行（可设提醒），或接 Application Insights 告警 **11/29 改为顶部提示（Liwei 选的），已做（42900a0）**：某个来源（SharePoint、Consensus）最近一次同步失败时，Hub 和 Admin 页面顶部出现一条细的提示，写明哪个来源、什么时候、简短的错误；SharePoint 同步成功但其中某个库（Demo Video、GXC Video 等）单独失败，也会点名。只给有 View Admin 或 Maintain content 的人，partner、普通员工和 API token 都看不到。该来源下一次同步成功后自动消失；点 × 只在这个浏览器里隐藏，直到出现更新的失败。自动同步和手动同步一样计。数据取自 `sync_state`（Admin 的 Last attempt 读的也是它），Hub 通过本来就要请求的 `/api/auth/me` 拿到，Admin 通过 overview 拿到；Admin 上的链接打开该来源的 Sync history。测试 `tests/test_sync_notice.py`，截图 `tmh-dev/docs/ui-preview-2026-11-29-ops/` | 完成，待上 staging |
| D5. Admin 显示当前配置 | **10/30 已做**（5187024）：Overview 的 Configuration 卡片，显示登录方式、Hub Tasks、上传测试库、共享密码、curator 设置、常驻管理员；只显示数量 | —— | 完成 |
| D6. 清理 `AUTH_CURATOR_*` | **10/30 定：保留**（Liwei）。两个 slot 上只有 Liwei、Elio、Seb 三人，留作备用入口；合并权限后它们给的是 Maintain content。防止所有人被锁在外面靠的是 `HUB_ADMIN_EMAILS` | 以后想清理时：改由组管理，再删环境变量 | 暂不做 |
| D7. 删除不用的代码 | `/api/debug/backend`、SQL 存储层 | 删除并更新测试 **11/29 已做**：SQL 存储层 11/28 已删（b4bd1ee）；`/api/debug/backend` 11/29 删除（8e9f560）。没有页面、脚本或 smoke test 读它；它报的数据目录、存储是否持久、Graph/Consensus 是否配置、安全警告，Admin overview 都有。文档和 docstring 改为指向 Admin overview | 完成，待上 staging |
| D8. 更新 HANDOVER 文档 | **10/30 已做**：HANDOVER-DEPLOYMENT 按现在的 slot、设置、swap 流程重写；HANDOVER-DEVELOPMENT 开头加了 10/15 之后的改动；GUIDE 和 deploying.md 加了提示 | —— | 完成 |
| D9. 删测试库和测试数据 | Gallery_Brightcove、Gallery_Brightcove_Test，Hub Tasks 第 1 行 | 每项删除前由你确认 | 你来删，10 分钟 |
| D10. 手机和无障碍检查 | **10/30 第一轮已做**：Hub 页面本来没有手机布局，已加（768px 以下侧边栏滑入、搜索和按钮换行，桌面不变）；首页、Content to review、Hub activity、Dashboard、demo 页没有横向溢出；侧边栏可用键盘操作，页面标明语言。还没做：真机检查、Admin 和 Create New Demo 的手机布局、对比度测量 | 真机和对比度 | 半天 |
| D11. 对外开放前的安全审查 | Summit：做公开链接、对外下载之前要先验证。不是一个功能，是 C3 上线前的一次把关；这次发布只对内，不阻塞 | 先定 C3 的范围 → 威胁清单 → 公开链接的设计（随机令牌、可过期、可撤销、只限 customer-facing、限速、留日志）→ 确认 SharePoint 的恶意文件检测 → 请安全团队审查或渗透测试 | 1–2 天 + 安全团队 |
| D15. 重名 Consensus demo 的 ID 不稳定 | ID 里的 `-2`、`-3` 取决于 Consensus 返回的顺序，顺序一变，已分享的链接可能指向另一个 demo（9/3 测：36 个 demo）。对内影响不大 | C3 对外分享之前修：用 Consensus UUID 区分，或按 identity.json 固定 | 半天 |
| D12. 上传被网络拦截时说清原因 | **已做**：`static/js/hub/upload.js` 在浏览器报网络错误时提示可能是 Zscaler | —— | 完成 |
| D13. 完整的内容安全策略（CSP） | 现在只有 `frame-ancestors`。页面要嵌入 SharePoint 和 Consensus，还用了内联样式，配错一项预览就全坏 | 先用 Report-Only 模式收集一段时间，确认来源后再强制 | 1 天，发布后 |
| D14. 第三方依赖的漏洞扫描 | 10/30 手动扫过一次：按 `requirements.txt` 新装的 38 个包没有已知漏洞。但 `requirements.txt` 没有固定版本，每次部署取最新版，部署之间也没人检查 | GitHub Actions 每周跑一次 `pip-audit`（或开 Dependabot，要 Seb 开仓库设置）；发布后考虑固定版本 **11/05 已固定版本**：`requirements.txt`、`requirements-dev.txt` 全部固定为 v2026.3.177 那次 CI 装的版本（GitHub Actions run 41963929965），含间接依赖。每周 `pip-audit` 仍未做 **11/29 已做（2f218d6）**：`.github/workflows/dependency-audit.yml`，每周一 06:00 UTC 和手动触发，只读权限、不用 secret；`pip-audit` 2.10.1 检查两个 requirements 文件，发现漏洞或查不到某个包就失败。定时运行只在默认分支上触发，所以合进 main 后才开始。11/29 本地跑了一次：44 个固定版本的包，没有已知漏洞 | 完成，待上 main |
| D16. 刚归档的 demo 显示 "Folder not moved" | **11/03 已修，已上 staging（`ca14146`）**。11/02（两个 Snowmobile 套件，相隔 24 秒）和 11/03（SCPa Medical Device，15:52:21）是同一个原因：归档后 Hub 先记一条临时标记（`sharepoint_archived`），等同步读到文件夹进了 `_Archive` 再丢掉。旧代码拿标记的时间和同步**完成**时间比；一次在归档前就开始读 SharePoint、归档后才完成的同步（几个 gunicorn worker 可能同时在同步），会让标记被当成"已同步"丢掉，而它的 mirror 里文件夹还在原处，于是显示 hub_only，直到下一次定时同步 | 同步在开始读 SharePoint 时记下时间（`sync_state` 的 `last_read_at`，Demo Catalog、Demo Video、GXC Video），临时标记改为和这个时间比。Details 卡片的其他编辑也一样受益。旧数据没有 `last_read_at` 时照旧用完成时间 | 完成 |
| D17. 手动 Sync 报 HTTP 499 | 11/03 在 staging 连续两次：点 Sync 后浏览器要等同步跑完才有回复，现在要读三个库和 Brightcove 海报，超过 Azure 前端的等待时间就断开（499）。服务器上的同步照常跑完并记为成功（17:33 UTC 查过），只是页面显示失败，容易让人重复点 | Sync 按钮立刻返回，同步交给现有的后台队列（`graph.sync_soon`，归档已在用），页面轮询 Last attempt 直到完成 **11/05 已做**：按钮立即返回（202），同步交给 `graph.sync_soon` 后台队列，Admin 页每 5 秒查 `/api/graph/sync/state`，有新的 attempt 且不在跑时刷新；失败弹出错误。同步加了跨 worker 锁（`owned/sharepoint_sync.lock`，O_EXCL，3 小时算失效），按钮、定时同步、新 demo 的同步在不同 worker 里也只会一个一个跑，后到的等前一个跑完 | 完成，待上 staging |
| D18. 周五压力测试前的速度和并发写（11/06，Serge 安排 10–20 人同时用） | **11/04 已做，11/05 已上 staging（`4ad184f`、`22c02ec`）**。11/04 在 staging 量：一个人打开 Home 要 8.4 秒才全部载完；目录 9 页一页接一页地拉（约 2.9 MB，2.3 秒），拉完才开始载缩略图；Hub 缩略图平均 91 KB，Brightcove 封面 1280×720 约 93 KB；每个列表请求都从 Azure Files 重新读一遍整个目录（本地 55 ms，单个资源 70 ms）。多个 gunicorn worker 同时写一个文件时，都用同一个 `<file>.tmp`，锁只在自己的进程内有效，可能丢更新，或者把文件读成空的再写回，丢掉所有记录：登录名单、活跃记录，以及 GXC 个人链接的代码（丢了，那个人发出去的链接全部失效） | ① 目录每个 worker 建一次，所有请求共用，按文件的修改时间和大小判断要不要重建（`json_repo._load_mirror`，本地列表 55→4 ms，单个资源 70→3 ms）；GXC 仍按人过滤。② 写文件都用各自的临时文件名，替换时遇到另一个进程正在读就重试；登录名单、活跃记录、GXC 链接文件改为跨进程加锁（O_EXCL 锁文件，和自动同步的锁同一做法，`backend/file_safety.py`）；GXC 链接文件读不出来时报错，不再当成空的。③ 首次加载：目录各页同时拉；列表和筛选计数同时请求。④ 列表一次 48 张卡片（原来 200），下面有 Load more；卡片的封面滚到附近才载。⑤ Hub 缩略图转成最长 640 px 的 JPEG（有透明的保持 PNG），平均 91→19 KB（Pillow，新依赖），已缓存的在第一次被读到时转换；超过一周的图先给旧的，后台再取新的；Brightcove 封面用 640×360（93→36 KB）。⑥ GXC 卡片的个人链接一个请求只读一次文件 完成，已上 staging；压力测试实测见 `docs/stress-test-2026-11-06.md` |
| D19. 11/05 用户视角走查发现的问题 | 见 `docs/hub-user-walkthrough-2026-11-05.md`：侧栏换列表后按后退，地址变了页面不变；从 demo 返回列表回到顶部；表格 Views 列和 Most viewed 排序读的是只有 Consensus 分享才写的计数，全是 0；"tips and techniques" 3 条、"tips & techniques" 62 条；普通搜索不查产品名（"ProENGINEER Wildfire" 0 条，实际 240）；Tiles/Table 切换回到前 48 条；卡片和详情页显示 Consensus 自带的 views；New 标记给一年内的所有内容（249 个） | ① 侧栏、标签、VM 入口换列表时新加一步历史，筛选和输入仍替换；后退/前进按地址重画列表，监听 popstate（之前的 hashchange 在只有查询串变化时不触发）。② 打开 demo 前记下列表的滚动位置，后退或点 Back 时恢复，已加载的卡片不重载。③ 表格去掉 Views，换成 Length（视频时长，kit 文件数），排序去掉 Most viewed。④ 搜索把 "and" 当作 "&"（查询和标题都去掉）；产品名算进普通搜索，排在标题命中之后。⑤ 切换 Tiles/Table 用已加载的结果重画。⑥ 不再显示 Consensus 的 views。⑦ New 只给 120 天内的内容（Published 筛选的 Under 1 year 不变）。IoT/AR 仍不进 Segment 筛选（Liwei 定） 完成，11/05 已上 staging（v2026.3.177，staging 上验证过） |
| D20. 64 张卡片图片拿不到 | 11/05 在 staging 跑 `scripts/warm_thumbnails.js`（只读）：509 张 Hub 图片中 445 张正常，64 张 404，卡片显示生成的封面。本地同样 64 张，日志：其中 48 张在 `SiteAssets/CAD Model`，Graph 走 /shares 读时返回 403（原因未查明：同一站点的其它图片能读），其余约 16 张是 `getpreview.ashx` 预览链接，Graph 解析不了 | CAD Model：先查 403 的原因（SiteAssets 的权限，或换成按 drive item 读），不行就把图片放进 demo 文件夹；getpreview 链接：Data Clean 时在 SharePoint 换成真实图片 | **12/07 复查（C4，production v244 只读）**：530 张 Hub 图片中 50 张 404。403 不是权限问题：Graph 的 /shares 对不存在的文件也返回 403，`SiteAssets/CAD Model` 文件夹本身能读。① 36 张 CAD Model：`Image` 列写的文件名在文件夹（256 个文件）里不存在，7 张有很接近的文件（如 `(STEP)` 对 `[STEP]`）→ SharePoint 数据。② 9 个 kit 的页面图片是按文件编号的 getpreview 链接（`guidFile=`）、2 个路径编码了两次 → Hub 已修（按 Site Assets 条目编号读；多解码一次），本地实测 11 张都能读到。③ Mathcad Prime 12.0 LDK/VDK 的图片在另一个站点（Hub 只有 EXT-TDD 的权限）、Creo View MCAD 4.2 的图片路径找不到 → SharePoint 数据。逐条清单：`docs/thumbnail-failures-2026-12-07.csv`。剩下 39 张待数据负责人在 SharePoint 改 |
| D21. 11/05 Seb、Serge 的两个需求（swap 前做） | Seb：搜 "CAM" 出来一堆 Camera 的 demo。Serge：Create New Demo 强制选 Product 和 Segment，GXC Promo 视频只好填了 Creo 和 CAD | ① 普通搜索按整词匹配，复数算命中（demo/demos、process/processes、assembly/assemblies）；一两个字母的词照旧整词；中日韩文字照旧任意位置匹配（没有空格分词）。Advanced Search 加 "Match part of words"，放在搜索框旁边，绿色，默认勾上（Liwei 11/05，和普通搜索区别开），取消勾选就只按整词匹配。② Product、Segment 改为选填（三个库的 SharePoint 列都不是必填，11/05 只读查过）；Edit 可以清空 Segment 和视频的 Hub Products；demo kit 的 Product 是 managed metadata，清空没验证过，Edit 里不让清空，要去 SharePoint 改 | 完成，11/05 已上 staging（v2026.3.179）；Liwei 在 staging 上把 "GXC Promo Video Spark 2026" 的 Creo 和 CAD 清掉了，写入 SharePoint 成功 |
| D22. swap 后检查发现的小问题（11/05 production，只读） | ① Admin 顶部的环境标签在 production 上显示 "LOCAL"：`WEBSITE_SLOT_NAME` 在 production slot 上没有值，代码就退回 "local"，红色的 production 提示条也就不出现（swap 前的旧版本也是这样）。② production 的 Consensus V2 用的是手动 token，会在没有提示的情况下过期，过期后 Consensus 同步会拒绝执行，但已有的 Consensus 数据不变 | ① 加一个 slot setting（比如 `HUB_SLOT=production`），或者按域名判断。② 换成 OAuth 授权（Admin 页面有入口）。都是发布后做 | 发布后 |
| D23. 没填发布日期的 kit，选预览视频或传图会改它的日期（Elio 11/05 问"真实日期还是迁移日期"时查出） | 11/05 production 只读：383 个 Demo Catalog kit 都没填 Original publish date，日期取 kit 里主视频文件的修改时间，没有主视频就取最新文件的修改时间。改 metadata 写的是文件夹的字段，不影响日期（staging：Lamborghini 11/05 编辑后仍是 2026-10-06）。但在 Hub 里选预览视频，会在视频文件上改 PreviewVideo 列，文件的修改时间随之更新，而这个视频就是用来算日期的主视频；上传卡片图片会往文件夹里加一个今天日期的 "Hub thumbnail" 文件。两者都会把 kit 的日期改成编辑那天，并把它当成新内容。截至 11/05 两个 slot 都还没有人在 kit 上做过这两个操作。视频（484）和 Consensus（446）的日期都是明确填写的，不受影响 | ① 在没填发布日期的 kit 上选预览视频或传图时，先把 Hub 当前显示的日期写进 OriginalPublishDate，把日期固定下来；② 算 kit 日期时不算 Hub thumbnail 文件。长期：Data Clean 时给 kit 补上 Original publish date | 11/06 压测后做（Liwei） |
| D24. Customer Data Disclaimer 弹窗（Elio 11/05） | Elio：把 PTC 的客户数据免责声明做成弹窗，只有一个 "Accept" 按钮，接受后不再出现，每 12 个月再弹一次；Liwei 问要不要在 Hub 里留一份接受名单，Elio："I love that idea" | 每个人第一次打开 Hub 时弹出，任何页面都会弹；没有关闭按钮，按 Esc 关不掉，点外面也关不掉。接受记录存在服务器上（`owned/disclaimer_acceptances.json`），按 SSO 账号记，每人一行，记下接受时间、第一次接受的时间、接受了几次。不用 cookie，所以换浏览器、换设备都不会再弹。最后一次接受满 365 天，或者声明的文字有改动（`disclaimer.VERSION`），会再弹一次。用 API token 的程序不弹。名单在 Admin → Users & groups → Customer Data Disclaimer，可以搜索、导出 CSV，View Admin 能看到。条款文字和 Elio 的截图逐字一致（`backend/disclaimer.py`） | 完成，待上 staging，Liwei 今晚再 swap 一次 |

---

## 团队负责（SharePoint 数据，不改代码）
完整清单和 2026-10-28 的实测数量见 Data Clean 清单：https://claude.ai/artifact/8NJPgQ1hrbtEicmrkgYUcb
- Kit 日期显示为批量上传日（2018–19）：在 SharePoint 补 **Original publish date**。
- 没有 Demo Type 的文件夹不会出现在 Hub：补 Demo Type。
- LDK / VDK 标错的文件夹：在 SharePoint 改正 Demo Type（以后由 PM 在上传时标好）。
- 旧版 Windchill VM、Codebeamer PV：在 SharePoint 删除（Hub 本来只显示最新版本）。

### Data Clean 待办（11/05 用户视角走查新发现，staging v2026.3.176，数字来自 `/api/assets`）
详见 `docs/hub-user-walkthrough-2026-11-05.md`。
- [ ] **没有产品：417 个**。SharePoint 视频 330 个（GXC 248，其中 11/04 迁移的 IoT/AR 135；非 GXC 74），Consensus 视频 72，VDK 11，VM 3，LDK 1。没有产品的 demo 从 Browse by product 进不去；Dashboard 的产品 "Not set" 共 678。
- [ ] **没有 Segment：449 个**。
- [ ] **没有缩略图：183 个**。LDK 102、VDK 74、VM 7，卡片显示占位封面。
- [ ] **没有时长：247 个视频**（其中 Consensus 242）。
- [ ] "Windchill AI - Parts Rationalization VDK" 的 Demo Type 是 LDK，描述也是从 LDK 复制来的；"Windchill AI Assistant LDK" 的描述和 Parts Rationalization 一样。
- [ ] **14 个重复标题**，例如 Creo AI Automate、Codebeamer Test Coverage、Windchill Next Gen UI - Home Screen（SharePoint 和 Consensus 各一个），Benefits of Mathcad Prime（Consensus 里有 3 个）。和 B2 一起处理。
- [ ] **5 个 Consensus 内部培训 / 会议录像被标成 customer-facing**，例如 "Consensus Enablement-20250623_100351-Meeting Recording"、"Introduction to Consensus - Demo Video Platform-…-Meeting Recording"。
- [ ] **同一产品有两种名字**：Jetstream / PTC Jetstream、Orbit / PTC Orbit、Modeler / PTC Modeler。**拼写错误**：产品 "Creo Piping and Cableing"，标签 "Artificial Inteliigence AI"。
- [ ] Funnel stage 只有 325 / 1,621 个填了，Post-Sale 一个都没有。
- [ ] 标题像文件名：Honda3Wheeler_EDU、Honda3Wheeler_COMM、CFD and AMX_Heat Exchanger Dataset、Technical Illustrations_Dataset。
- [ ] Lamborghini - Intelligent Product Lifecycle（VDK）：Demo owner 要改成真正的负责人（Liwei 只是代为上传）。
- [ ] **Hub Tasks #28：Jetstream 素材不在 PTC Jetstream 页面**（11/13 查）。原因是产品没填 Jetstream。Demo Video 的 "PTC Jetstream Product Overview" 已改（HubProducts = PTC Jetstream，11/13 写入并读回确认）。还剩 4 个 Demo Catalog 素材要 **Liwei 在 SharePoint 手动改 Product**：Windchill Jetstream Change（保留 Windchill PDMLink，加 Jetstream）、PTC Jetstream VDK、PTC Jetstream LDK、PTC Jetstream Overview（都加 Jetstream）。Hub 的应用读不到术语库，站点上也没有素材用过 Jetstream 术语，所以拿不到术语 ID，程序写不了。如果 Product 里选不到 Jetstream：请术语集管理员加，或在 Hub 加规则（标题含 "Jetstream" 的 Demo Catalog 素材归到 Jetstream）。改完等下次同步，再把 #28 标成 Done。

---

## 去掉审核（Liwei 10/28，已上 staging）

- **决定**：有修改权限的人直接完成修改、更新、上传，不再审核；没有权限的人用 Report an issue 提要求（改 Internal / Open 选 Other，自己写明）。
- **Create New Demo**：有 Create new demo 权限的人（API token 也一样）完成即发布；去掉 "Create without review" 权限、token 的 "skip review" 选项、Send back，
  也不再为新 demo 写 Hub Tasks 行。
- **Internal / Open**：去掉 "Request content access change" 权限和申请、撤回流程；Manage content access 一次性加给 Team Member 组（production 上的名字；以后去掉不会再加回）。
- **遗留**：推送前还在等审核或被退回的上传、还没决定的访问申请，都不自动处理：Admin → Content review 列出 "Uploads left from before review was removed"
  （只有 Publish），被退回的由上传人在 My demos 里 "Fix and publish"；Admin → Content access 的 Requests 照旧可批准或拒绝。推送后把清单列给 Liwei。
- **不变**：Edit metadata、Archive 本来就不审核；Request New Asset（申请新 demo）和 Still current 不是审核，保留。

## 已完成（核对过代码，2026-10-19）
9/2–10/07 笔记里的其余要求均已实现，包括：可搜索的筛选下拉、API 与上传、视频命名和类型、
Demo Video 库、sales 预览链接、Share Internally、SharePoint 文件内嵌播放、隐藏 Servigistics、
PTC Ignition、语言标签和筛选、LDK 关联 VM、VM 页面、只显示最新版本 VM、Release Notes 不算 demo、
CAD model 浏览、隐藏旧 CAD 产品、去掉来源标签、Bobcat、Featured、Brightcove 迁移工具、
用户管理和权限、PTC 员工按人统计（partner 匿名）、Hub activity、SSO、Consensus V2（OAuth）、
描述移出卡片（旧设计）、LDK/VDK 名称（源于旧的错误 VDK 列，已修正）。

2026-10-21 新增：SharePoint 故事页的简介、分节和文件顺序合并进 demo 页面（Jorge 的 IPL 页面；
读取 CanvasContent1，含 flexible 区域）。Creo Illustrate - Capabilities 页面内嵌的视频不读取，保持现状（Liwei 10/21）。

Summit 列为后续任务、但其实已经有的：上传时选择预览视频（两个以上视频时必须选 PreviewVideo，网页和 API 都是）；
对内分享直接定位到包里的某个视频（每个文件都有 Share 链接）；手动刷新；年龄标签；文件级搜索；API token 管理。
