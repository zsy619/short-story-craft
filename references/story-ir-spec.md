# Story IR（故事中间表示）规范 v1.0

写作前先把故事架构「编译」成一份 IR，再按节拍契约写正文。IR 只描述结构约束，不代替正文。
校验：`python3 scripts/validate_story_ir.py story_ir.json`（只用 Python 标准库）。模板：`assets/story-ir-template.json`。Schema：`scripts/story_ir_schema.json`。

## 字段

| 块 | 字段 | 说明 |
|---|---|---|
| meta | title, genre, pov, target_platforms, word_budget, ending_emotion_contract | 结局情绪契约取值：`irreversible_regret`（无可挽回）/ `cold_justice`（冷静清算）/ `reconciliation`（和解）/ `bittersweet_aftertaste`（苦甜余味）/ `departure`（抽身不回头）/ `open`（开放） |
| title_prop_contract | core_prop, aliases, title_anchors, min_total_mentions, required_acts | 标题指向的核心道具必须是正文真正完成反转的道具（B3「房本 vs 遗嘱」教训） |
| characters | id, name, role, core_motive, hidden_secret, knowledge_boundaries | 人物动机与知情边界账本 |
| foreshadowing_ledger | id, prop_or_clue, setup_act, payoff_act, keywords | 伏笔账本；keywords 用于正文机检 |
| beat_sheet | beat_id, act, target_share, conflict, turn, emotion_delta, is_paywall_anchor | 节拍表；target_share 为该节拍占全文比例 |
| platform_targets | fanqie / yanyan / literary | 各平台字数、卡点、分节、标题红线 |

## 校验规则

1. 必填块与字段齐全，类型与枚举合法。
2. 每个 `title_anchors` 必须能映射到 `core_prop` / `aliases`，或某个关键角色名。
3. 每条伏笔 `setup_act < payoff_act`，且 `payoff_act` 不超过最大幕号。
4. `beat_sheet` 的 `target_share` 之和约等于 1.0（容差 ±0.05），`beat_id` 不重复。
5. `is_paywall_anchor=true` 的节拍，其结束位置（累计占比）必须落在目标平台卡点区间：番茄 25%–45%，盐言 35%–42%。

## 与门禁的衔接

成稿后运行：
`python3 scripts/unified_story_linter.py 稿件.txt --platform fanqie|yanyan|literary --ir story_ir.json --mode shadow`

- 标题—道具：按 `core_prop` + `aliases` 统计正文出现次数，低于 `min_total_mentions` 报 `TITLE_PROP_MISMATCH`。
- 结局情绪：按 `ending_emotion_contract` 检查末尾 15%，漂移报 `ENDING_DRIFT`（B2「无可挽回」写成和解教训）。
- 伏笔：按幕区间检查关键词埋设与回收，未回收报 `UNPAID_FORESHADOWING`。

## 幕与百分比

伏笔账本按「幕」登记。检查时用 `beat_sheet` 中同一幕各节拍的 `target_share` 累计出该幕的百分比区间。
