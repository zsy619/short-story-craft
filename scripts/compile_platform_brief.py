#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单源多平台编译器 —— 同一份 Story IR 生成 fanqie / yanyan / literary 三份差异化写作任务单。

用法:
  python3 compile_platform_brief.py story_ir.json [--platforms fanqie,yanyan,literary] [--out 目录] [--json]

只读 IR，不改正文；输出为任务单（Markdown），不是成稿。会先调用同目录 validate_story_ir.py 校验 IR。
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    from validate_story_ir import validate as validate_ir
except Exception:  # noqa: BLE001
    validate_ir = None

DEFAULTS = {
    "fanqie": {
        "name": "番茄短故事",
        "word_range": [13800, 14800],
        "pov": "按 IR；平台读者偏好第一人称强代入",
        "paywall": "试读约 30%，并兼顾 40% 处的第二次钩子；卡点窗口要有冲突升级/反转/悬念",
        "sections": "可不分节；若分节，不用「一、X」式序号小标题（批量模板指纹）",
        "opening": "前 300 字进入事件与人物关系，不写说明书式背景或规则墙；首行不要重复书名",
        "format": "弯引号“”；不用「」、◇、Markdown 记号；标题 ≤ 25 字",
        "gates": ["FANQIE_WORDCOUNT", "FANQIE_PARA_CV 0.68–0.80", "FANQIE_AI_DENSITY <25/万字", "TITLE_PROP_MISMATCH", "ENDING_DRIFT", "UNPAID_FORESHADOWING", "FLAT_PAYWALL"],
        "publish_note": "发布时「使用AI」按现行规则选择；投稿/发布须用户授权",
    },
    "yanyan": {
        "name": "知乎盐言",
        "word_range": [12000, 20000],
        "pov": "第一人称",
        "paywall": "第 3 小节末（标题+导语计第 1 节）落在 35%–42%，目标 38%–42%；以校准后的后台仿真为准（非空白字符口径，显示值≈向下取整）",
        "sections": "小节标题不得含序号（如「一、」「第一章」「1.」）",
        "opening": "标题后接「导语」，导语抛出核心冲突与悬念；第一人称开篇钩子",
        "format": "粘贴版首行保留一次标题；题材标签 ≤ 2 个",
        "gates": ["YANYAN_NUMBERED_SECTION_TITLE", "YANYAN_PAYWALL_OUT_OF_RANGE", "TITLE_PROP_MISMATCH", "ENDING_DRIFT", "UNPAID_FORESHADOWING", "FLAT_PAYWALL"],
        "publish_note": "只存草稿；投稿与申签须用户亲口授权；先查月度额度",
    },
    "literary": {
        "name": "文学短篇",
        "word_range": [3000, 20000],
        "pov": "按 IR，全文稳定",
        "paywall": "无付费卡点；关注单一效果与结尾余味",
        "sections": "按场次自然分隔，不强制",
        "opening": "以核心情境开篇，允许留白",
        "format": "导出 Word 按本包 references/word-export-format.md（如有）",
        "gates": ["TITLE_PROP_MISMATCH", "ENDING_DRIFT", "UNPAID_FORESHADOWING"],
        "publish_note": "不投稿",
    },
}


def act_plan(ir, word_range):
    beats = ir.get("beat_sheet") or []
    total = sum(float(b.get("target_share") or 0) for b in beats) or 1.0
    mid = sum(word_range) / 2
    rows, cum = [], 0.0
    for b in beats:
        share = float(b.get("target_share") or 0) / total
        cum += share
        rows.append({
            "beat_id": b.get("beat_id"), "act": b.get("act"), "share_pct": round(share * 100, 1),
            "cum_pct": round(cum * 100, 1), "target_chars": int(round(share * mid)),
            "conflict": b.get("conflict", ""), "turn": b.get("turn", ""),
            "paywall_anchor": bool(b.get("is_paywall_anchor")),
        })
    return rows


def brief(ir, platform):
    d = dict(DEFAULTS[platform])
    cfg = (ir.get("platform_targets") or {}).get(platform) or {}
    if isinstance(cfg.get("word_range"), list) and len(cfg["word_range"]) == 2:
        d["word_range"] = cfg["word_range"]
    meta = ir.get("meta") or {}
    tpc = ir.get("title_prop_contract") or {}
    L = [f"# {d['name']}写作任务单：{meta.get('title', '')}", ""]
    L += ["## 单源约束（来自同一份 Story IR，不得在平台改写时改动）",
          f"- 结局情绪契约：{meta.get('ending_emotion_contract')}",
          f"- 标题核心道具：{tpc.get('core_prop')}（别名：{'、'.join(tpc.get('aliases') or []) or '无'}；正文至少出现 {tpc.get('min_total_mentions', 1)} 次）",
          "- 伏笔账本：" + "；".join(f"{f.get('id')} {f.get('prop_or_clue')}（第{f.get('setup_act')}幕埋 → 第{f.get('payoff_act')}幕收）" for f in ir.get("foreshadowing_ledger") or []),
          "- 人物动机：" + "；".join(f"{c.get('name')}（{c.get('role')}）：{c.get('core_motive')}" for c in ir.get("characters") or []),
          ""]
    L += ["## 平台差异",
          f"- 字数：{d['word_range'][0]}–{d['word_range'][1]}（非空白字符）",
          f"- 视角：{d['pov']}",
          f"- 卡点：{d['paywall']}",
          f"- 分节：{d['sections']}",
          f"- 开篇：{d['opening']}",
          f"- 格式：{d['format']}",
          f"- 发布纪律：{d['publish_note']}",
          ""]
    L += ["## 节拍与字数分配", "| 节拍 | 幕 | 占比 | 累计 | 目标字数 | 冲突 | 转折 | 卡点锚 |", "|---|---|---|---|---|---|---|---|"]
    for r in act_plan(ir, d["word_range"]):
        L.append(f"| {r['beat_id']} | {r['act']} | {r['share_pct']}% | {r['cum_pct']}% | {r['target_chars']} | {r['conflict']} | {r['turn']} | {'★' if r['paywall_anchor'] else ''} |")
    L += ["", "## 交付前必跑门禁",
          f"- python3 scripts/unified_story_linter.py <稿件> --platform {platform} --ir story_ir.json --mode shadow",
          "- 关注：" + "、".join(d["gates"]),
          "- 有 blocking 时按告警 location 只定点重写对应小节，再复测。", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ir")
    ap.add_argument("--platforms", default="fanqie,yanyan,literary")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    ir = json.loads(Path(a.ir).read_text(encoding="utf-8"))
    if validate_ir:
        errs, warns = validate_ir(ir)
        if errs:
            print("IR 校验不通过，先修正：")
            for e in errs:
                print(f"  [ERROR] {e['code']}: {e['message']}")
            return 1
    plats = [p.strip() for p in a.platforms.split(",") if p.strip()]
    result = {}
    for p in plats:
        if p not in DEFAULTS:
            print(f"未知平台 {p}")
            return 2
        result[p] = brief(ir, p)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for p, text in result.items():
            (out / f"brief_{p}.md").write_text(text, encoding="utf-8")
        print("已写出：" + "，".join(str(out / f"brief_{p}.md") for p in result))
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif not a.out:
        print("\n\n".join(result.values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
