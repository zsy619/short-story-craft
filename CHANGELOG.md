# CHANGELOG

## 1.15.0 · 2027-01-01
- 萃取 oh-story（https://github.com/zenstory-ai/oh-story，commit `8db1929088b7aa46714470a4cf460ae01bd433c4`，MIT 许可证），新增 `references/oh-story-craft-supplement.md`：同一件事说了三遍、一场之内的因果断口、重场戏的展开、删过程留结果、修订时补问两句、作者只说感受时的定位。只收能服务文学短篇单一效果的检查，改写成文学短篇口径；导语、付费卡点、打脸爽点、平台字数等平台短平快规则不收。
- `SKILL.md` 第 6 节参考加载顺序加入口，版本升至 1.15.0。`README.md` 参考文件表加一行。
- `references/stage-context-map.json` / `.md`：新文件只在 lint_repair 阶段加载。
- 未改脚本；五道门、修订清单与文学短篇边界不变。

## 1.14.2 · 2026-12-30
- 据番茄作家课堂（https://fanqienovel.com/writer/zone/tutorial）五个栏目 314 篇公开文章及课堂内链的平台公告，新增 `references/fanqie-writer-academy.md`：短故事篇幅三层口径（官方定义 200 字–3 万字、大于 6000 字可申签；课堂建议 3000 字及以上；账号实证目标另标）、选题、书名五类、导语四类与前三行、正文格式/节奏/逻辑三类低质问题、人设主线爽点、分类写法提示、平台低质内容与 AI 粗制滥造口径、投稿前加查。
- `SKILL.md` 第 6 节加入口：只在转投番茄短故事时读，写文学短篇时不读。版本升至 1.14.2。
- `references/stage-context-map.json` / `.md`：新文件只在 lint_repair 与 platform_compile 阶段加载。
- 未改脚本；未改既有番茄实证规则；课堂没有给出短故事审核不通过的原因，本版不推断。

## 1.14.1 · 2026-12-26
- 据 2026-12 月小说复盘，新增 `references/december-2026-review-lessons.md`：证据分级（截图 / 本地记录 / 会话记录 / 未取得）、审核结果台账、读者数据与关注口径、结论写法（区分证据、相关、假设；内部质检不等于过审）、写作卫生项（与过审关系未证实）。
- `references/stage-context-map.json` / `.md`：新文件挂到 lint_repair 与 platform_compile。`SKILL.md` 第 6 节、第 9 节加入口，版本升至 1.14.1。
- 复盘笔记全文存入 `notes/december_2026_novel_retrospective.md`。
- 未改脚本；Layer C 质量诊断保持 warn-only。

## 1.14.0 · 2026-12-25
- 新增 `references/fanqie-quality-gate-checklist.md`：番茄短故事质量门禁与反秒拒清单（写前/写中/审稿），附 2026-12-25 同批对照实测数据与「不能下的结论」。
- `scripts/unified_story_linter.py` 新增 Layer C 质量诊断：`QUALITY_CV_COLLAPSE`、`QUALITY_LONG_SENTENCE`、`QUALITY_TEMPLATE_LEXICON`、`QUALITY_SHORT_BATCH_FORM`、`QUALITY_CORNER_QUOTES`、`QUALITY_ENDING_SLOGAN`、`QUALITY_MIDPOINT_SPOILER`。全部 warn，shadow 与 enforce 都不 blocking；不计入 score，既有分数口径不变。JSON 新增 `details.quality` 与 `quality_warn_count`。
- `references/stage-context-map.json` / `.md`：新清单只在 lint_repair 与 platform_compile 阶段加载。
- `SKILL.md` 第 9 节新增第 6 条，指向质量诊断与清单。既有脚本接口与 blocking 规则不变。

## 1.13.0 · 2026-12-24
- 新增 Story IR：`scripts/story_ir_schema.json`、`scripts/validate_story_ir.py`、`references/story-ir-spec.md`、`assets/story-ir-template.json`。写前登记结局情绪契约、标题核心道具、人物动机与知情边界、伏笔账本、节拍与卡点锚、平台目标；校验器检查锚点映射、伏笔先后、节拍占比之和与卡点落位。
- 新增 `scripts/unified_story_linter.py`（零 Token，只读）：番茄/盐言/文学短篇表面门禁，加标题—核心道具一致性、结局情绪契约、伏笔回收、卡点张力四类叙事门禁，以及定点返工定位（severity / code / location / evidence / fix_hint）。盐言付费点改用非空白字符口径仿真后台显示。默认 shadow 模式。
- 新增 `scripts/compile_context.py` 与 `references/stage-context-map.json` / `.md`：按 ideation、outline_ir、draft_beat、lint_repair、platform_compile、export 六阶段列出最小上下文。
- 新增 `scripts/compile_platform_brief.py` 与 `references/single-source-multi-platform.md`：同一份 IR 生成番茄、盐言、文学短篇三份任务单。
- `SKILL.md` 升至 1.13.0，新增第 9 节接入上述工具，第 6 节补入口。既有流程、脚本与 `STORY-WORD-20261201` 不变。

## 1.12.0 · 2026-12-24
- 据 2026-12-24 头条短故事 Top 10（第三方番茄短故事榜代理口径）A/B 组 10 个赛道及重构稿的复盘，新增 `references/toutiao-motif-functions-20261224.md`：十个母题的叙事功能与「文学短篇可迁移／仅限平台」标注、标题—核心道具一致性自检、结局情绪契约校验、番茄↔盐言同源母题差异化对照、番茄侧分类映射与「使用AI」草稿不保留的对照。只沉淀抽象结构与自检规则，不收录正文。
- `SKILL.md` 第 6 节参考加载顺序补该文件入口；`references/revision-checklist.md` 物件一节补标题—道具与结局情绪两项勾选。`metadata.version` 改为 `1.12.0`，`metadata.updated` 改为 `2026-12-24`，其余 frontmatter 键保留。文学短篇主流程与跨包边界不变。

## 1.11.0 · 2026-12-23
- 据 2026-12-23 番茄短故事拒稿复盘（对照 14 篇过审/已签约 vs 9 篇被拒，含 5 个全新草稿 ID 在数分钟内被拒），在 `references/fanqie-short-review-rules.md` 新增「反机械指纹与内容/节奏实证红线」：严禁批量均切段落（目标段长 CV `0.68–0.80`）、非空白字数目标 `13,800–14,800`、网文套话词 `< 25 / 万字`、~30% 与 ~40% 双卡点钩子、零格式残缺、去报告化与去模板结尾、发布节奏防风控。明确 `lieflat-less-ai-tone` 不能单独作为番茄放行依据。
- 同步修订前文中「拆散长段 / 平均段长 30–55 字 / 长段清零」等与自然段长变异直接冲突的写法，改为保留 CV `0.68–0.80`；既有签约四维、拒签死因表、开篇与 40% 卡点清单、文学短篇/盐言边界均保留。
- `SKILL.md` 升级至 v1.11.0（`metadata.version` 改为 `1.11.0`，`metadata.updated` 仍为 `2026-12-23`），并在投稿纪律与参考加载顺序注明反机械指纹与双卡点规则。`README.md` 同步版本摘要与文件索引。`references/revision-checklist.md` 与 `references/platform-hit-patterns.md` 的番茄附加门禁同步指向段长 CV 与 30%/40% 双卡点。`STORY-WORD-20261201`（`references/word-export-format.md`）及历史 changelog 条目未改动。

## 1.10.0 · 2026-12-23
- 据 2026-12-22 番茄短故事账号「迪克猪」同批 4 拒 vs 1 过及历史 14 篇已签约样本的实证对照，结合番茄官方《短故事发文签约保姆级教程》与 2026 年 9–10 月新版《作品签约标准说明》，新增 `references/fanqie-short-review-rules.md`：涵盖签约编辑四维审核标准、六类高发拒签死因与红线对照表（暴力恐怖/校园欺凌擦边、开篇早泄底、40% 卡点泄气、题材硬拐/公文法务化、女主工具人化、批产八段式小标题指纹与首行重复书名/直角引号格式硬伤）、14 过 vs 4 拒实证反差规律、黄金开篇前 300/1000 字与 40% 试读卡点强钩子清单、情绪密度与反杀闭环自检表，以及与文学短篇/盐言短篇的边界区分。绝不编造平台未公开百分比数字。
- `SKILL.md` 升级至 v1.10.0（仅改 `metadata.version` / `metadata.updated`，其余 frontmatter 键保留），在投稿纪律与参考加载顺序补充 `references/fanqie-short-review-rules.md` 入口。
- `references/revision-checklist.md` 补充转投番茄短故事的附加门禁指向（明确不套用纯文学短篇）；`references/platform-hit-patterns.md` 交付检查表补充正文首行无重复书名、统一中文弯引号、40% 卡点高压悬念与去同质化八段小标题三项硬核对；`README.md` 同步更新版本摘要与文件索引。`STORY-WORD-20261201`（`references/word-export-format.md`）及历史 changelog 条目未改动。

## 1.9.0 · 2026-12-21
- 据 2026-12-21 北京时间公开榜单调研（知乎盐选官方热度/热搜/口碑榜、网文大数据知乎短篇榜、豆瓣阅读中篇榜、起点短篇畅销榜），新增 `references/cross-platform-hot-motifs.md`：跨平台短篇生态差异、Top 10 高热母题库（情绪机制、失手点、番茄世情版与盐言高情绪版切入）、双平台同母题独立重构铁律，以及榜单数据口径纪律。只收方法论与母题规律，不收录原榜作品正文，不把未公开阅读量的指标写成阅读量。
- `SKILL.md` 在参考文档索引、选题步骤与加载顺序中补充该文档入口；文学短篇主流程、反转非义务、与 `story-short-write` / `yanyan-story-craft` 的跨包边界不变。
- 同步更新 `README.md` 文件索引、`references/sources-and-further-reading.md` 出处与口径说明，以及 `references/platform-hit-patterns.md` 的交叉入口。
- 更新 `SKILL.md` 至 v1.9.0（仅改 `metadata.version` / `metadata.updated`，其余 frontmatter 键保留）。`STORY-WORD-20261201`（`references/word-export-format.md`）未改动。既有历史 changelog 条目未改。

## 1.8.0 · 2026-12-21
- 据 2026-12-21 番茄短故事已签约账号「迪克猪」13 篇实战数据的六维复盘，沉淀 5 条已验证的短篇写作与番茄发布改进；文学短篇主流程、反转非义务、与 `story-short-write` / `yanyan-story-craft` 的跨包边界不变。
- **番茄封面书名+笔名硬规范**：`SKILL.md`、`references/platform-hit-patterns.md` 及番茄交付检查表写明，封面必须清晰包含与后台一致的书名与作者笔名，严禁向番茄交付无字纯图；生成后须缩至列表缩略图尺寸抽检书名可读性；已签约作品可按需补换带字封面。纠正 1.7.0「画面无文字」口径。
- **数据诊断前置窗口核查**：`references/platform-hit-patterns.md` 新增「冷启动与数据诊断前置核查」。分析数据前须核对统计截止时间、作品发布时间、每日 12:00（T+1）更新滞后，以及「作品未完成初期推荐，数据暂不置信」状态；仅有数十展现、个位数阅读时，不解读点击率或零互动，也不在放量前盲目大改正文。
- **开篇前 300 字反慢热与反长倒叙**：`references/hook-twist-and-deai.md` 禁止用寿宴/封爵/纯氛围描写拖到 500–600 字后才亮标题承诺的核心冲突；禁止在约 200 字剧透导语后接「事情要从三个月前说起」式长倒叙。
- **结尾去鸡汤总结**：同页补充禁止同批短篇反复以「永远只属于我自己」「只为自己活」一类抽象总结句收尾，优先落在具体动作、有态度的短台词或可站队的处境。
- **发稿节奏与发布复盘台账**：单号每日 1–2 篇、同赛道连发对照测试，避免短时间内高频跨多赛道混发；台账字段为发布时间、封面是否带书名笔名、分类、试读卡点实拖占比、AI 标记。正式发布前须核验试读卡点已实际拖至约 40%（防止停留在默认 30%），以及封面在提交确认弹窗已绑定。
- `scripts/short_story_qa.py` 对开篇「事情要从……说起」长倒叙信号、结尾高频总结套话只给非阻塞建议；既有 CLI 与退出码保持兼容。`scripts/test_short_story_qa.py` 同步补测。
- 更新 `SKILL.md` 至 v1.8.0（仅改 `metadata.version` / `metadata.updated`，其余 frontmatter 键保留）。`STORY-WORD-20261201`（`references/word-export-format.md`）未改动。既有历史 changelog 条目未改。

## 1.7.0 · 2026-12-21
- 据 2026-12-20/21 三篇番茄职场短故事创作与发布实战复盘，修订可迁移手法与平台避坑；文学短篇主流程、反转非义务、与 `story-short-write` / `yanyan-story-craft` 的跨包边界不变。
- `references/platform-hit-patterns.md` 新增「番茄短故事职场专题与平台发布实战复盘（2026-12-21）」：三类职场世情冲突模型（末位淘汰/扣奖金离职反杀、薪资倒挂跳槽拒高薪返聘、合规留痕整顿奇葩罚款与无偿加班）只迁「行业账目 / 交付节点 / 留痕凭证替代空喊口号」；并记录标题 25 字硬上限、非空白字符与纯汉字双口径、试读卡点 40%–42% 及卡点末句核验、「使用AI」与发布协议不持久化、封面 600×800 RGB JPEG、单日发布上限 5 篇。
- `references/hook-twist-and-deai.md` 补充同批/跨稿姓氏与近音名防撞、前 300 字「具体冲突/数字 + 动作或对话」、移动端短段节奏只提示不作 blocking。
- `scripts/short_story_qa.py` 输出同时展示非空白字符数（平台编辑器口径）与纯汉字数；新增可选 `--title`、`--max-title-len`（默认 25）；既有 CLI 参数保持兼容。新增 `scripts/test_short_story_qa.py` 自测。
- 更新 `SKILL.md` 至 v1.7.0（仅改 `metadata.version` / `metadata.updated`，其余 frontmatter 键保留），并在第 8 节补标题预检命令；`STORY-WORD-20261201`（`references/word-export-format.md`）未改动。

## 1.6.0 · 2026-12-20
- 升级 `scripts/short_story_qa.py`：新增 50 分去 AI 味评分卡（词汇洁净度、句式节奏自然度、细节具象度、情绪克制、声线保真度，各 10 分；总分 <40 或任一维 <7 触发定向重写，最多 2 轮）、声线锚点、中文 AI 套话/翻译腔与公文、互联网黑话机检（只扫叙述）；新增 `--voice-ref`、`--deai50-only`；`--json` 输出新增 `deai50` 字段，既有参数与输出保持兼容。
- `references/hook-twist-and-deai.md` 新增第五节：先体检后改写、声线锚点锁定、50 分评分卡与定向重写闭环。
- 更新 `SKILL.md` 至 v1.6.0，补充体检与复测命令；`STORY-WORD-20261201`（`references/word-export-format.md`）未改动。

## 1.5.0 · 2026-12-20
- 新增确定性纯 Python 3 质检脚本 `scripts/short_story_qa.py`：覆盖开篇前 300 字张力/信息墙检测、中文去 AI 味与破折号/裁决词/重复退化/句长节奏量化、分节结构与中段转折区校验、跨稿人名/地名/职业避重检索（0 命中核验）、以及平台干净粘贴版导出与 0 Markdown 残留校验。
- 新增 `references/hook-twist-and-deai.md`：沉淀开篇前 300 字张力校验、双层反转与伏笔闭环、去 AI 味减法+加法（动作+物件落地），以及与 `story-short-write` / `yanyan-story-craft` / `lieflat-less-ai-tone` 的清晰分工矩阵。
- 更新 `SKILL.md`（v1.5.0），保持既有路由边界与 `STORY-WORD-20261201`（`references/word-export-format.md`）全局硬规则不变。

## 1.4.3
- 结构选项（单一效果下可留一处旁支）；红线补内容边界（18-S1）。拍板+B。未改安装前仅 diff。

## 1.4.0 · 2026-12-05

据 2026-12-05 优化清单第一节写入。增量来自六个外部技能的方法结构，只学方法，用自己的话改写；不搬语料、提示词、模板或原文，不复制 AGPL／GPL 代码。只收文学短篇用得上的条目，不收网文爽点密度、分卷、长线落账。去 AI 腔是为了好读，不是为了躲检测。12-04 B 组与本轮拍板项未动。未改任何脚本。

- YS8：题目避开空壳结构与标题党口吻（如「××的觉醒」「××之道」及「震惊」式）；题目和发表说明不套网文简介分型。落在 `references/self-check-short.md`「题目」。已有的名实、不剧透、不靠夸张承诺保留。
- S9：对话动笔前先定要办成哪一件（改关系、暴露压力、推进不可逆变化，或让人物声口立住），再删到必要几句；不要求网文式施压爽点，也不为密钩子灌对白。补在已有「对话经济」上（`references/glossary/short-craft.md`、`references/compression-and-omission.md`、`references/character-and-point-of-view.md`、SKILL.md 第 3.4 步、修订清单 D），不另起一条重复的删句规则。
- S10：场景怎么接——同一物件、残留情绪上的动作、跟随人物一两步；少用说明性时间状语硬切；不把网文催更、双线平行剪辑当义务。落在 `references/pack-supplements-short.md` 第 6 节，并与修订清单 D 的切换检查对齐。
- S11：篇末三避——不总结讲理、冲突高点之后不拖无关日常把力散掉、不写假悬念。与已有「结尾不讲道／不再点题」对齐，写在 `references/structure-and-endings.md`、`references/writing-compass.md`、SKILL.md 第 3.5 步、修订清单 A。
- T10：篇内连贯五查（设定一致、公平铺垫、在场说得通、知情不越权、时间跟得上）。一次读完的短篇不做长篇「章后落账 / 隔离 / 多表闭环」。落在 `references/revision-checklist.md`。
- 审校与去腔（YE4，以及 YE1、E3 里适用于短篇的部分；扫描命中不是劣稿证据；客观矛盾与口味分开）：先诊断，再决定最小改或重写；三层写作「架构 → 推进 → 字句」，只为好读，按功能和效果判断，不按禁词计数。落在修订清单开篇，SKILL.md 第 4 步会执行到。

未写入：14 第 9 条（文学短篇结构选项：因果可断一环／可留旁支，相对现行「单一效果、无废笔」）；本轮其余拍板项（T1 章后隔离升硬闸、T4 账本脚本适配、T7 作者偏好卡）；12-04 资料包 B 组。

## 1.3.0 · 2026-12-04

据 2026-12-04 资料包第二轮挖掘后各专家的技能改动提案（11–18 号），落地不需老朱拍板的条目。只抽可复用的写法、清单和流程，用自己的话改写；不收录资料包原文；社区口径写「社区说法」，数字条目标「社区说法」或「未核实」；收益、全勤、签约数字一律不采用。去 AI 腔是为了好读，不是为了躲检测。需老朱定的提案、脚本改动本版均未写入。

- SKILL.md：五项第 3 项补「哪一处是亲历或熟悉的」；修订前先放一放再读；投稿纪律加材料集中一个文件、期刊 AI 声明只看当期页（去 AI 腔为好读）。
- revision-checklist.md：A 加常见桥段、写后对照；B 加历史古风核对；C 加同一事件反应、身份年龄；D 加对白开头段、时间跳转、切换处；E 加成页符号、引用核对。
- character-and-point-of-view.md：借旁人评价立人、第一人称的代价、「我」不在场的四种补法、小测验加压力第一反应。structure-and-endings.md：结尾类型加四行（社区说法）、反转一次性对调、闭锁式与开放式。pack-supplements-short.md：开头抛问题、材料式、新增第 5 节最紧处的缓冲。self-check-short.md 加「题目」组；platform-hit-patterns.md 加「只学手法，不学伦理设定」。

## 1.2.1 · 2026-12-04

据 🔍 审校去腔对审校与去 AI 腔改动的逐条核对（0 条 P0/P1，4 条 P2，8 条 P3）修订。去 AI 腔是为了好读，不是为了躲检测。

- pack-supplements-short.md 注水征象补判据（「碎行」只判没有节奏用意、信息也没增加的拆行；适度松弛不算病）；revision-checklist.md 同步。

## 1.2.0 · 2026-12-04

据老朱提供的知乎小说素材包（2026-12-04 筛选）作短篇向增补。只迁对一次读完的文学短篇有用的写法，用自己的话改写；不迁注水教程、签约数字、拆文原文。

- 新增 references/pack-supplements-short.md：开篇进入方式、悬念/伏笔/铺垫、推理公平竞赛工作版、反注水征象。
- 更新 SKILL.md（1.2.0，第 3.1 步、第 4 步第 10 条、加载顺序）、references/revision-checklist.md（常见病表增补）、README.md 文件索引。
- 未改动：与 story-short-write 的分界、五道门名称、描述触发词、公开 README 保留。
- 平台策划核对 S1–S40：T0153/T0154/T0186/T0187 补核验行或改释义，五条均未能整条核实。


## 1.1.0 · 2025-12-02

- 新增 references/glossary-index.md 与 references/glossary/（short-forms、short-craft、narratology、rhetoric、publishing 五张词表共 196 条，加 ol-sources.md、sources-wr.md 来源表）：词库中与文学短篇相关的行按需加载，与大纲节奏、正文主笔分册重叠的词条按定义合并，来源编号各自保留；词库 S##/KB 来源编号无法核实，平台数字标「未核实」，社区口径写「社区说法」。
- 新增 references/self-check-short.md：老朱提供的《小说自检清单》五道门（第一眼 / 同路人 / 下一章 / 一口气 / 长记忆）短篇适配版，二值判定，写不出具体句子即不过，【找人测】交真人读者。
- 更新 SKILL.md（加载顺序、第 4 步修订加第 9 条、metadata.version）、README.md（文件索引）、references/revision-checklist.md、references/writing-compass.md（链接到自检清单）。
- 基线版本：升级前没有版本号，按 1.0.0 计，本次记为 1.1.0（假设，请确认）。
- 未改动：描述触发词、story-short-write 分界、公开 README 保留。