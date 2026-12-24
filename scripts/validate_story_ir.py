#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Story IR 校验器（只用 Python 标准库，只读）。

用法:
  python3 validate_story_ir.py story_ir.json [--json]

检查（对应 scripts/story_ir_schema.json）:
  1. 必填块与字段、类型、枚举（ending_emotion_contract 等）
  2. 标题锚点 title_anchors 必须能映射到 core_prop / aliases 或关键角色名
  3. 每条伏笔 setup_act < payoff_act，且幕号不超过 beat_sheet 的最大幕号
  4. beat_sheet 的 target_share 之和 ≈ 1.0（容差 ±0.05），beat_id 不重复
  5. 标记 is_paywall_anchor 的节拍，其结束位置（累计 target_share）必须落在
     目标平台卡点区间内（fanqie 25%–45%；yanyan 35%–42%）
退出码: 0 通过；1 有 ERROR；2 文件/JSON 无法读取。
"""
import json
import sys
from pathlib import Path

CONTRACTS = {"irreversible_regret", "cold_justice", "reconciliation", "bittersweet_aftertaste", "departure", "open"}
PLATFORMS = {"fanqie", "yanyan", "literary"}
POVS = {"first_person", "third_person", "second_person", "第一人称", "第三人称", "第二人称"}
PAYWALL_WINDOWS = {"fanqie": (25.0, 45.0), "yanyan": (35.0, 42.0)}
REQUIRED_TOP = ["meta", "title_prop_contract", "characters", "foreshadowing_ledger", "beat_sheet", "platform_targets"]


def validate(ir):
    errors, warns = [], []
    E = lambda code, msg: errors.append({"code": code, "message": msg})
    W = lambda code, msg: warns.append({"code": code, "message": msg})
    if not isinstance(ir, dict):
        E("IR_NOT_OBJECT", "IR 顶层必须是对象")
        return errors, warns
    for k in REQUIRED_TOP:
        if k not in ir:
            E("MISSING_BLOCK", f"缺少必填块 {k}")
    if errors:
        return errors, warns

    meta = ir["meta"]
    if not isinstance(meta, dict):
        E("META_TYPE", "meta 必须是对象")
        meta = {}
    for k in ["title", "pov", "target_platforms", "ending_emotion_contract"]:
        if not meta.get(k):
            E("META_MISSING", f"meta.{k} 缺失或为空")
    title = str(meta.get("title", ""))
    if title and len(title) < 2:
        E("TITLE_SHORT", "meta.title 过短")
    if meta.get("pov") and meta["pov"] not in POVS:
        W("POV_UNKNOWN", f"meta.pov={meta['pov']} 不在建议枚举内")
    targets = meta.get("target_platforms") or []
    if not isinstance(targets, list) or not targets:
        E("TARGETS_TYPE", "meta.target_platforms 必须是非空数组")
        targets = []
    for p in targets:
        if p not in PLATFORMS:
            E("TARGET_UNKNOWN", f"未知平台 {p}")
    contract = meta.get("ending_emotion_contract")
    if contract and contract not in CONTRACTS:
        E("CONTRACT_UNKNOWN", f"ending_emotion_contract={contract} 不在 {sorted(CONTRACTS)}")

    tpc = ir["title_prop_contract"] if isinstance(ir["title_prop_contract"], dict) else {}
    core = str(tpc.get("core_prop", "")).strip()
    aliases = [str(a) for a in (tpc.get("aliases") or [])]
    anchors = [str(a) for a in (tpc.get("title_anchors") or [])]
    if not core:
        E("CORE_PROP_MISSING", "title_prop_contract.core_prop 缺失")
    if not anchors:
        E("ANCHORS_MISSING", "title_prop_contract.title_anchors 缺失")
    chars = ir["characters"] if isinstance(ir["characters"], list) else []
    if not chars:
        E("CHARACTERS_EMPTY", "characters 至少 1 人")
    names = []
    ids = set()
    for i, c in enumerate(chars):
        if not isinstance(c, dict):
            E("CHARACTER_TYPE", f"characters[{i}] 必须是对象")
            continue
        for k in ["id", "name", "role", "core_motive"]:
            if not c.get(k):
                E("CHARACTER_FIELD", f"characters[{i}].{k} 缺失")
        if c.get("id") in ids:
            E("CHARACTER_DUP_ID", f"角色 id 重复 {c.get('id')}")
        ids.add(c.get("id"))
        if c.get("name"):
            names.append(str(c["name"]))
    prop_terms = [t for t in [core] + aliases if t]
    for a in anchors:
        if a not in title:
            W("ANCHOR_NOT_IN_TITLE", f"标题锚点「{a}」未出现在标题「{title}」中")
        mapped = any(a in t or t in a for t in prop_terms) or any(a in n or n in a for n in names)
        if not mapped:
            E("ANCHOR_UNMAPPED", f"标题锚点「{a}」既不能映射到 core_prop/aliases {prop_terms}，也不能映射到角色 {names}")
    if core and core not in title and not any(a in title for a in aliases):
        W("CORE_PROP_NOT_IN_TITLE", f"core_prop「{core}」及其别名都未出现在标题中（若标题用角色名作锚点可接受）")
    mm = tpc.get("min_total_mentions", 1)
    if not isinstance(mm, int) or mm < 1:
        E("MIN_MENTIONS", "min_total_mentions 必须是 ≥1 的整数")

    beats = ir["beat_sheet"] if isinstance(ir["beat_sheet"], list) else []
    if len(beats) < 2:
        E("BEATS_FEW", "beat_sheet 至少 2 个节拍")
    bids, total, max_act = set(), 0.0, 0
    cum = 0.0
    paywall_positions = []
    for i, b in enumerate(beats):
        if not isinstance(b, dict):
            E("BEAT_TYPE", f"beat_sheet[{i}] 必须是对象")
            continue
        for k in ["beat_id", "act", "target_share"]:
            if k not in b:
                E("BEAT_FIELD", f"beat_sheet[{i}].{k} 缺失")
        if b.get("beat_id") in bids:
            E("BEAT_DUP", f"beat_id 重复 {b.get('beat_id')}")
        bids.add(b.get("beat_id"))
        share = b.get("target_share")
        if not isinstance(share, (int, float)) or isinstance(share, bool) or not (0 < share <= 1):
            E("BEAT_SHARE", f"beat_sheet[{i}].target_share 必须在 (0,1]")
            share = 0
        cum += share
        total += share
        act = b.get("act")
        if not isinstance(act, int) or act < 1:
            E("BEAT_ACT", f"beat_sheet[{i}].act 必须是 ≥1 的整数")
        else:
            max_act = max(max_act, act)
        if b.get("is_paywall_anchor"):
            paywall_positions.append((b.get("beat_id"), round(cum * 100, 2)))
    if beats and abs(total - 1.0) > 0.05:
        E("SHARE_SUM", f"beat target_share 之和为 {total:.3f}，应约等于 1.0（±0.05）")

    led = ir["foreshadowing_ledger"] if isinstance(ir["foreshadowing_ledger"], list) else []
    if not isinstance(ir["foreshadowing_ledger"], list):
        E("LEDGER_TYPE", "foreshadowing_ledger 必须是数组")
    fids = set()
    for i, f in enumerate(led):
        if not isinstance(f, dict):
            E("LEDGER_ITEM_TYPE", f"foreshadowing_ledger[{i}] 必须是对象")
            continue
        for k in ["id", "prop_or_clue", "setup_act", "payoff_act", "keywords"]:
            if k not in f or f.get(k) in ("", None, []):
                E("LEDGER_FIELD", f"foreshadowing_ledger[{i}].{k} 缺失")
        if f.get("id") in fids:
            E("LEDGER_DUP", f"伏笔 id 重复 {f.get('id')}")
        fids.add(f.get("id"))
        s, p = f.get("setup_act"), f.get("payoff_act")
        if isinstance(s, int) and isinstance(p, int):
            if not s < p:
                E("LEDGER_ORDER", f"伏笔 {f.get('id')} 要求 setup_act < payoff_act，实际 {s} ≥ {p}")
            if max_act and p > max_act:
                E("LEDGER_ACT_RANGE", f"伏笔 {f.get('id')} payoff_act={p} 超过最大幕号 {max_act}")
        if "keywords" in f and not isinstance(f["keywords"], list):
            E("LEDGER_KEYWORDS", f"伏笔 {f.get('id')} keywords 必须是数组")

    pt = ir["platform_targets"] if isinstance(ir["platform_targets"], dict) else {}
    for p in targets:
        if p not in pt:
            W("PLATFORM_TARGET_MISSING", f"platform_targets 缺少 {p} 配置")
    for plat in targets:
        if plat not in PAYWALL_WINDOWS or not paywall_positions:
            continue
        lo, hi = PAYWALL_WINDOWS[plat]
        cfg = pt.get(plat) or {}
        if isinstance(cfg.get("paywall_pct"), list) and len(cfg["paywall_pct"]) == 2:
            lo, hi = cfg["paywall_pct"]
        if not any(lo <= pos <= hi for _, pos in paywall_positions):
            E("PAYWALL_OUT_OF_RANGE", f"{plat} 卡点锚点结束位置 {paywall_positions} 无一落在 [{lo}, {hi}]")
    if targets and any(p in PAYWALL_WINDOWS for p in targets) and not paywall_positions:
        W("NO_PAYWALL_ANCHOR", "目标平台有卡点要求，但 beat_sheet 没有 is_paywall_anchor=true 的节拍")
    return errors, warns


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    as_json = "--json" in argv
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        ir = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(f"无法读取 IR：{e}")
        return 2
    errors, warns = validate(ir)
    ok = not errors
    if as_json:
        print(json.dumps({"path": args[0], "passed": ok, "errors": errors, "warnings": warns}, ensure_ascii=False, indent=2))
    else:
        print(f"Story IR 校验：{'通过' if ok else '不通过'}（ERROR {len(errors)} / WARN {len(warns)}）")
        for e in errors:
            print(f"  [ERROR] {e['code']}: {e['message']}")
        for w in warns:
            print(f"  [WARN]  {w['code']}: {w['message']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
