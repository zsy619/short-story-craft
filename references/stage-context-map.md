# 按写作阶段的最小上下文路由表（short-story-craft）

机器可读版本：`references/stage-context-map.json`。用 `python3 scripts/compile_context.py --all` 查看每阶段加载字符数与相对全量的压缩比。

| 阶段 | 做什么 | 加载 |
|---|---|---|
| ideation | 判断体裁与边界、开工五问、母题 | SKILL.md 角色/边界/开工小节、definition-and-length、母题库相关小节 |
| outline_ir | 定核心情境、结构与结尾、写 Story IR | SKILL.md 第 2 步、structure-and-endings、writing-compass、character-and-point-of-view、story-ir-spec、标题道具与结局契约小节 |
| draft_beat | 按节拍写正文 | SKILL.md 第 3 步、compression-and-omission、开篇张力、pack-supplements-short |
| lint_repair | 跑门禁并定点返工 | SKILL.md 第 4、8 步、revision-checklist、一页纸速检、50 分评分卡 |
| platform_compile | 单源生成各平台任务单 | single-source-multi-platform、番茄反机械指纹、双平台对照 |
| export | 导出 Word | SKILL.md 第 7 步、word-export-format |

原则：每个阶段只读该阶段需要的文件或小节；不删任何既有文件，功能不变。路由表只决定「先读什么」，用户明确要求时仍可加载其他参考。

## 质量清单的加载阶段（1.14.0）

- `references/fanqie-quality-gate-checklist.md` 只在 lint_repair（跑门禁、定点返工）和 platform_compile（平台适配）两个阶段加载；其他阶段不加载，避免膨胀上下文。
- Layer C 质量诊断全部是 warn，只提示风险，不是拒稿判定。

## 12 月复盘教训的加载阶段（1.14.1）

- `references/december-2026-review-lessons.md` 与质量清单一样，只在 lint_repair 和 platform_compile 两个阶段加载。

## 番茄作家课堂方法的加载阶段（1.14.2）

- `references/fanqie-writer-academy.md` 只在目标平台是番茄短故事时，于 lint_repair 和 platform_compile 两个阶段加载；写文学短篇时不加载。

## oh-story 文学短篇可迁移方法的加载阶段（1.15.0）

- `references/oh-story-craft-supplement.md` 只在 lint_repair（修订）阶段加载。
