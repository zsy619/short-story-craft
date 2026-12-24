# 单源多平台编译（One IR → 番茄 / 盐言 / 文学短篇）

目标：同一个故事只设计一次架构（Story IR），再按平台编译成差异化任务单，避免「先写完番茄，再从头重写盐言」。

## 流程

1. 写 Story IR（见 `references/story-ir-spec.md`），`meta.target_platforms` 列出目标平台。
2. `python3 scripts/validate_story_ir.py story_ir.json`，ERROR 清零。
3. `python3 scripts/compile_platform_brief.py story_ir.json --out <任务单目录>`，得到 `brief_fanqie.md`、`brief_yanyan.md`、`brief_literary.md`。
4. 按各平台任务单写正文。各平台版本共享：结局情绪契约、标题核心道具、伏笔账本、人物动机；各自不同：字数、视角偏好、导语、分节命名、卡点位置。
5. 成稿后 `python3 scripts/unified_story_linter.py <稿件> --platform <平台> --ir story_ir.json`。有 blocking 时按 location 只重写对应小节。

## 平台差异要点

| 项 | 番茄 | 盐言 | 文学短篇 |
|---|---|---|---|
| 字数 | 非空白 13,800–14,800 | 约 12,000–20,000 | 按体裁 |
| 卡点 | 试读约 30%，兼顾 40% | 第 3 小节末 35%–42%，目标 38%–42% | 无 |
| 分节 | 避免「一、X」式序号小标题 | 小节标题不得含序号 | 按场次 |
| 开篇 | 前 300 字进入事件 | 标题 + 导语 | 核心情境 |

## 边界

- 任务单不是成稿，也不授权发布。发布、投稿、申签仍须用户明确授权。
- 平台版本之间仍须各自原创表达，不能互相洗稿；本流程只复用结构约束。
