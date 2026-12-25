#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unified Story Linter —— 零 Token 统一叙事与平台门禁（只读，不改稿，只用 Python 标准库）。

用法:
  python3 unified_story_linter.py <story.txt|story.md> --platform fanqie|yanyan|literary
         [--ir story_ir.json] [--mode shadow|enforce] [--title "书名"] [--paywall-section 小节标题] [--json]

两层门禁:
  Layer A 表面与平台门禁
    fanqie : 与 /workspace/fanqie_v2_diag/check_rewrite.py 同口径的统计（字数、段长 CV、短/长段占比、
             AI50/AI60 密度、直角引号/◇/Markdown 线、破折号）。默认 severity=warn（历史签约稿 13/13 不满足
             该窗口，直接 blocking 会误杀）；--mode enforce 时升为 blocking。
    yanyan : 小节标题不得含序号（blocking）；AI50 密度（warn）；校准后的后台付费点仿真
             （非空白字符口径，A 组 5 篇 |仿真−后台| 中位数 ≤ 1.0 个百分点）。
  Layer B 叙事结构门禁（全部零 Token 确定性规则）
    1. TITLE_PROP_MISMATCH  标题—核心道具一致性（--title 或 IR.title_prop_contract）
    2. ENDING_DRIFT         结局情绪契约（IR.meta.ending_emotion_contract，末尾 15%）
    3. UNPAID_FORESHADOWING 伏笔回收账本（IR.foreshadowing_ledger，按幕）
    4. FLAT_PAYWALL         卡点张力（番茄 30%/40% 窗口；盐言付费小节）。默认 warn：词面张力分是线索，
                            13 篇签约稿中有 3 篇低于阈值，直接 blocking 会超过 10% 误杀线。
  另: PLATFORM_FINGERPRINT 批量模板指纹（番茄「一、X」式序号小标题，warn）
  Layer C 质量诊断（short v1.14.0 / yanyan v2.9.0，2026-12-25 秒拒对照实测；全部 warn，任何模式都不 blocking，不计入 score）
    QUALITY_CV_COLLAPSE        段长 CV < 0.60（机械均切「豆腐块」；旧拒稿 v2 4/4 命中，签约 0/13）
    QUALITY_LONG_SENTENCE      句长中位数 ≥ 32 且 ≥40 字长句占比 ≥ 35%（拒稿组中位 33 / 38.5%，签约组 26 / 22.6%）
    QUALITY_TEMPLATE_LEXICON   成语表密度 ≥ 9.5/万字 且 AI50 ≥ 33/万字（拒稿组中位 10.27 / 44.3，签约组 7.99 / 31.09）
    QUALITY_SHORT_BATCH_FORM   非空白 < 13275 且带文字的「一、X」序号小标题 ≥ 3（今日同批 5/5 命中，签约 0/13、批内过审 0/1）
    QUALITY_CORNER_QUOTES      直角引号（签约 1/13 仅 4 个）
    QUALITY_ENDING_SLOGAN      末段为旁白且含议论口号词（今日秒拒 #2 与过审 #3 都命中，只作提示）
    QUALITY_MIDPOINT_SPOILER   30% 附近段落出现提前揭底词（今日秒拒 #4 命中）
    注意：今日同批过审的 #3 与秒拒 #1/#2/#4 在上述文体指标上几乎相同，Layer C 是风险提示，不是拒稿判定。

每条告警输出 severity / code / location(section, para_start..para_end, char_pct) / evidence / fix_hint，
供定点返工：只重写问题小节。
退出码: shadow 模式恒为 0（只报告）；enforce 模式有 blocking 时为 1；用法错误 2。
"""
import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

# ---------- 与 check_rewrite.py 完全相同的词表（复制而非导入，保证技能包独立可用） ----------
AI50 = ['嘴角','抹','瞳孔','眼底','稳稳','利落','反手','一字一顿','不容','缓缓','淡淡','轻轻','微微','冷笑','死死','猛地','瞬间','彻底','精准','铁证','底牌','全场','倒吸','倒抽','鸦雀无声','死寂','攥','平静','当场','顿时','赫然','一字一句','不由得','下意识','心头','骤然','陡然','弧度','压迫感','不怒自威','手工西装','居高临下','虚伪','得意洋洋','幸灾乐祸','冷冷','冷意','寒意','慌乱','凝固']
AI60 = ['嘴角','瞳孔','空气','凝固','稳稳','利落','反手','不仅','然而','这一刻','一字一顿','不容','恰到好处','微微','缓缓','淡淡','轻轻','冷笑','冷冷','死死','猛地','骤然','瞬间','彻底','精准','铁证','底牌','全场','倒吸','鸦雀无声','死寂','指节','攥','眼底','眸','平静','一字一句','缓缓地','当场','毫不','没有半分','一丝','抹','滴水不漏','步步','尘埃落定','全然','不由得','下意识','心头','心底','喉结','脊背','寒意','森然','骤','陡然','顿时','霎时','赫然']

FANQIE_GATE = dict(ns=(13800, 14800), cv=(0.68, 0.80), short=(20.0, 35.0), long=(3.0, 8.0), ai=25.0, dash_min=3)

PROP_SUFFIXES = ["遗嘱", "房本", "房产证", "户口本", "户口簿", "离婚证", "结婚证", "出生证明", "病历", "诊断书", "住院腕带", "腕带",
                 "医保卡", "银行卡", "工资卡", "存折", "账本", "账册", "账单", "借条", "借据", "欠条", "欠款单", "收据", "汇款单",
                 "录取通知书", "推荐表", "通知书", "合同", "协议书", "协议", "遗书", "信件", "日记", "笔记本", "录音笔", "录音",
                 "照片", "婚戒", "戒指", "项链", "手镯", "玉佩", "长命锁", "船票", "车票", "机票", "钥匙", "当票", "地契", "房契",
                 "船契", "聘书", "婚书", "休书", "嫁妆", "族谱", "家谱", "胎记", "手表", "手机", "档案", "报告", "鉴定书", "保单",
                 "伞", "围巾", "毛衣"]
PROP_TAIL = re.compile(r"[\u4e00-\u9fff]{0,2}(?:证|契|卡|单|本|票|据|书|信|戒|坠|佩|锁|账|档|照|钥)$")

STOP_TITLE = set("我你他她它们的了是在把被让给和与就都也又还要会能不没很太这那有人说去来到上下里中后前后为对从向往着过得地吗呢吧啊呀嘛".split() )
GENERIC = {"东西", "时候", "事情", "自己", "什么", "怎么", "为什么", "一个", "没有", "知道", "不是", "就是", "可以", "因为", "所以", "我们", "他们", "你们"}

RECON_WORDS = ["原谅", "和解", "和好", "团聚", "团圆", "一家团聚", "重归于好", "冰释前嫌", "一家人", "一起去", "一起回",
               "带着我哥", "带着我妈", "带着他", "带着她", "我们一起", "咱们一起", "言归于好", "握手言和", "复合",
               "回到我身边", "抱在一起", "抱住了", "相视一笑", "笑着说好", "明年", "下个月", "生日快乐", "回家吃饭", "和好如初"]
IRREV_WORDS = ["再也没有", "再也没", "不再", "没有回头", "不回头", "永不", "再也不", "永远离开", "断绝", "老死不相往来",
               "回不去", "不可挽回", "无可挽回", "永别", "再没见", "再也没见", "失去了", "空荡荡", "一个人", "独自"]
JUSTICE_WORDS = ["判", "拘留", "逮捕", "报警", "法院", "赔偿", "道歉", "搬走", "离开了这个家", "净身出户", "代价", "报应",
                 "坐牢", "刑", "罚款", "处分", "开除", "身败名裂", "过户", "归还", "还回来", "清算", "真相"]

CONFLICT_WORDS = ["不", "凭什么", "滚", "吵", "骂", "摔", "砸", "撕", "抢", "逼", "威胁", "骗", "偷", "打", "哭", "怒",
                  "质问", "冷笑", "报警", "离婚", "分手", "退", "断", "死", "血", "跪", "赶", "锁", "欠", "还钱", "背叛",
                  "出轨", "小三", "秘密", "真相", "发现", "原来", "竟然", "居然", "突然", "忽然", "猛地", "愣", "僵", "脸色",
                  "变了", "白了", "抖", "颤", "慌", "怕", "恨", "仇"]
REVERSAL_WORDS = ["原来", "竟然", "居然", "没想到", "才知道", "真相", "其实", "却", "可是", "但是", "突然", "忽然", "愣住", "僵住", "脸色"]

NUM_HEAD = re.compile(r"^(?:第[一二三四五六七八九十百零〇两0-9]+[章节回幕]|[一二三四五六七八九十]+[、.．]|[0-9]{1,2}[、.．](?![0-9])|[（(][一二三四五六七八九十0-9]+[)）])")


def non_ws(s):
    return len(re.sub(r"\s+", "", s))


def han(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))


class Doc:
    """把稿件拆成段落，并记录每段的非空白累计位置与所属小节。"""

    def __init__(self, raw, title=None):
        self.raw = raw
        lines = raw.splitlines()
        self.is_md = any(l.startswith("#") for l in lines[:3]) or any(l.startswith("## ") for l in lines)
        self.title = title
        paras = []  # (text, is_heading, heading_level)
        self.md_title = None
        for l in lines:
            s = l.strip()
            if not s:
                continue
            if s.startswith("#"):
                lvl = len(s) - len(s.lstrip("#"))
                txt = s.lstrip("#").strip()
                if lvl == 1 and self.md_title is None:
                    self.md_title = txt
                    if not self.title:
                        self.title = txt
                    continue
                paras.append((txt, True, lvl))
            else:
                paras.append((s, False, 0))
        # 纯文本：识别独占一行的小节标题（序号式，或短且无句末标点的行）
        self.paras = []
        for i, (txt, is_h, lvl) in enumerate(paras):
            if not is_h and not self.is_md:
                if NUM_HEAD.match(txt) and non_ws(txt) <= 30:
                    is_h = True
                elif non_ws(txt) <= 16 and not re.search(r"[。！？!?…”」\"，,：:；;]$", txt) and "“" not in txt and i > 0:
                    is_h = True
            self.paras.append({"text": txt, "heading": is_h, "len": non_ws(txt)})
        self.total = sum(p["len"] for p in self.paras if not p["heading"]) or 1
        cum = 0
        sec = 0
        self.sections = []  # list of dict(title, start_para, end_para)
        for i, p in enumerate(self.paras):
            if p["heading"]:
                sec += 1
                self.sections.append({"index": sec, "title": p["text"], "start_para": i + 1})
                p["section"] = sec
                p["pct"] = cum / self.total * 100
                continue
            p["section"] = sec
            p["start_cum"] = cum
            cum += p["len"]
            p["pct"] = cum / self.total * 100
        for k, s in enumerate(self.sections):
            s["end_para"] = (self.sections[k + 1]["start_para"] - 1) if k + 1 < len(self.sections) else len(self.paras)
        self.body = "\n".join(p["text"] for p in self.paras if not p["heading"])
        self.n = len(self.paras)

    def para_at_pct(self, pct):
        for i, p in enumerate(self.paras):
            if not p["heading"] and p["pct"] >= pct:
                return i + 1
        return self.n

    def text_between_pct(self, lo, hi):
        out = []
        for p in self.paras:
            if p["heading"]:
                continue
            mid = (p["start_cum"] + p["len"] / 2) / self.total * 100
            if lo <= mid <= hi:
                out.append(p["text"])
        return "\n".join(out)

    def tail_pct(self, pct):
        return self.text_between_pct(100 - pct, 100.0)

    def locate(self, para_idx):
        p = self.paras[para_idx - 1]
        return {"section": p.get("section", 0), "para": para_idx, "char_pct": round(p["pct"], 2)}

    def first_para_with(self, term):
        for i, p in enumerate(self.paras):
            if term in p["text"]:
                return i + 1
        return None


def finding(sev, code, layer, loc, evidence, hint, para_start=None, para_end=None):
    location = dict(loc or {})
    if para_start is not None:
        location["para_start"] = para_start
    if para_end is not None:
        location["para_end"] = para_end
    return {"severity": sev, "code": code, "layer": layer, "location": location, "evidence": evidence, "fix_hint": hint}


# ---------------- Layer A ----------------
def surface_stats(doc):
    lines = [p["text"] for p in doc.paras if not p["heading"]]
    pl = [non_ws(l) for l in lines] or [0]
    raw = doc.raw
    ns = non_ws(raw)
    mean_p = st.mean(pl) or 1
    cv = st.pstdev(pl) / mean_p
    c50 = sum(raw.count(w) for w in AI50)
    c60 = sum(raw.count(w) for w in AI60)
    return {
        "non_ws_chars": ns,
        "para_count": len(lines),
        "para_cv": round(cv, 3),
        "short_para_pct_le20": round(sum(1 for x in pl if x <= 20) / len(pl) * 100, 1),
        "long_para_pct_ge120": round(sum(1 for x in pl if x >= 120) / len(pl) * 100, 1),
        "ai50_per_10k": round(c50 / max(ns, 1) * 10000, 1),
        "ai60_per_10k": round(c60 / max(ns, 1) * 10000, 1),
        "corner_quote_count": raw.count("「") + raw.count("」"),
        "diamond_count": raw.count("◇"),
        "md_line_count": sum(1 for l in raw.splitlines() if l.strip().startswith("#") or l.strip().startswith("**") or l.strip().startswith("---")) if not doc.is_md else sum(1 for l in raw.splitlines() if l.strip().startswith("**") or l.strip().startswith("---")),
        "dash_count": raw.count("——"),
        "dialogue_char_pct": round(sum(non_ws(m) for m in re.findall(r"“[^”]*”|\"[^\"]*\"|「[^」]*」", raw)) / max(ns, 1) * 100, 1),
    }


def layer_a_fanqie(doc, mode):
    s = surface_stats(doc)
    sev = "blocking" if mode == "enforce" else "warn"
    out = []
    g = FANQIE_GATE
    checks = [
        ("FANQIE_WORDCOUNT", g["ns"][0] <= s["non_ws_chars"] <= g["ns"][1], f"非空白字数 {s['non_ws_chars']}，目标 {g['ns']}", "增删内容使非空白字数落入 13800–14800"),
        ("FANQIE_PARA_CV", g["cv"][0] <= s["para_cv"] <= g["cv"][1], f"段长 CV {s['para_cv']}，目标 {g['cv']}", "避免均切段落，保留长短段自然变化"),
        ("FANQIE_SHORT_PARA", g["short"][0] <= s["short_para_pct_le20"] <= g["short"][1], f"短段(≤20字)占比 {s['short_para_pct_le20']}%，目标 {g['short']}", "调整短段比例"),
        ("FANQIE_LONG_PARA", g["long"][0] <= s["long_para_pct_ge120"] <= g["long"][1], f"长段(≥120字)占比 {s['long_para_pct_ge120']}%，目标 {g['long']}", "拆分或合并长段"),
        ("FANQIE_AI_DENSITY", s["ai50_per_10k"] < g["ai"] and s["ai60_per_10k"] < g["ai"], f"AI50 {s['ai50_per_10k']} / AI60 {s['ai60_per_10k']} 每万字，上限 25", "替换网文套话"),
        ("FANQIE_FORBIDDEN_MARKS", s["corner_quote_count"] == 0 and s["diamond_count"] == 0 and s["md_line_count"] == 0, f"直角引号 {s['corner_quote_count']}，◇ {s['diamond_count']}，Markdown 线 {s['md_line_count']}", "改为弯引号，删除装饰符号与 Markdown"),
        ("FANQIE_DASH", s["dash_count"] >= g["dash_min"], f"破折号 {s['dash_count']}，要求 ≥3", "按语境自然使用破折号（不为凑数硬加）"),
    ]
    for code, ok, ev, hint in checks:
        if not ok:
            out.append(finding(sev, code, "A", {"char_pct": None}, ev, hint))
    ok_all = all(c[1] for c in checks)
    return out, s, ok_all


def yanyan_backend_paywall(doc, paywall_section=None):
    """校准后的盐言后台付费点仿真。

    实测（A 组 5 篇盐言稿，2026-12-24）：本地 yanyan_lint 用「汉字」口径，后台显示 40/40/38/39/37；
    改用「非空白字符」口径（含标点）后，仿真值 40.7/40.4/38.6/39.5/37.7，向下取整与后台 5/5 一致。
    后台字数 = 粘贴版非空白字符数 − 首行标题非空白字符数（5/5 吻合）。
    返回 dict: sim_pct（连续值）, sim_display（向下取整，模拟后台显示）, ...
    """
    heads = doc.sections
    if len(heads) < 2:
        return None
    # 付费点默认在第 3 小节末（含「标题+导语」为第 1 节）
    target_idx = 3
    if paywall_section:
        for s in heads:
            if s["title"] == paywall_section:
                target_idx = s["index"] + 1  # sections 从第一个 ## 开始编号；+1 计入标题导语节
    # 计算：第 3 小节 = 第 2 个 ## 标题；其末尾 = 第 3 个 ## 标题之前
    k = target_idx - 1  # 结束于第 k 个正文小节之后 → 下一个标题是 heads[k]
    if k >= len(heads):
        return None
    end_para = heads[k]["start_para"] - 1 if k < len(heads) else doc.n
    cum = sum(p["len"] for p in doc.paras[:end_para] if not p["heading"])
    total_body = doc.total
    title_len = non_ws(doc.title or "")
    sim = cum / total_body * 100
    import math
    return {
        "paywall_after_section": target_idx,
        "cum_non_ws": cum,
        "total_non_ws_body": total_body,
        "sim_pct": round(sim, 2),
        "sim_display": math.floor(sim),
        "backend_wordcount_estimate": non_ws(doc.raw) - (0 if doc.is_md else title_len),
        "in_35_42": 35.0 <= sim <= 42.0,
        "in_target_38_42": 38.0 <= sim <= 42.0,
        "formula": "sim = 非空白字符(开头→付费小节末) / 非空白字符(正文, 不含小节标题行)；后台显示 ≈ floor(sim)",
    }


def layer_a_yanyan(doc, mode, paywall_section=None):
    out = []
    s = surface_stats(doc)
    for sec in doc.sections:
        if NUM_HEAD.match(sec["title"]):
            out.append(finding("blocking", "YANYAN_NUMBERED_SECTION_TITLE", "A",
                               {"section": sec["index"] + 1, "para": sec["start_para"]},
                               f"小节标题「{sec['title']}」含序号", "删除序号，只保留标题文字", sec["start_para"], sec["start_para"]))
    if s["ai50_per_10k"] >= 25.0:
        out.append(finding("warn", "YANYAN_AI_DENSITY", "A", {}, f"AI50 {s['ai50_per_10k']}/万字 ≥ 25", "替换网文套话"))
    pw = yanyan_backend_paywall(doc, paywall_section)
    if pw is None:
        out.append(finding("warn", "YANYAN_NO_SECTIONS", "A", {}, "未识别到小节标题，无法仿真付费点", "用 ## 小节标题或独占一行的小节标题分节"))
    elif not pw["in_35_42"]:
        out.append(finding("blocking" if mode == "enforce" else "warn", "YANYAN_PAYWALL_OUT_OF_RANGE", "A",
                           {"char_pct": pw["sim_pct"]}, f"仿真后台付费点 {pw['sim_pct']}%（显示约 {pw['sim_display']}%），不在 35%–42%", "调整前三节长度，使第 3 小节末落在 38%–42%"))
    elif not pw["in_target_38_42"]:
        out.append(finding("warn", "YANYAN_PAYWALL_OFF_TARGET", "A", {"char_pct": pw["sim_pct"]}, f"仿真后台付费点 {pw['sim_pct']}% 在 35–42 内但偏离目标 38–42", "微调第 3 小节末位置"))
    return out, s, pw


def platform_fingerprint(doc, platform):
    if platform != "fanqie":
        return []
    numbered = [sec for sec in doc.sections if NUM_HEAD.match(sec["title"])]
    if len(numbered) >= 3:
        return [finding("warn", "PLATFORM_FINGERPRINT", "A", {"section": numbered[0]["index"], "para": numbered[0]["start_para"]},
                        f"检出 {len(numbered)} 个序号式小节标题（如「{numbered[0]['title']}」），拒稿复盘记为批量模板指纹", "去掉序号小标题或改为无序号分隔")]
    return []


# ---------------- Layer B ----------------
def title_terms(title):
    segs = [x for x in re.split(r"[，。！？、；：,.!?;:\s“”\"《》]+", title) if x]
    terms = []
    for suf in PROP_SUFFIXES:
        if suf in title and suf not in terms:
            terms.append(suf)
    return terms, segs


def body_prop_candidates(doc, topn=8):
    text = doc.body
    counts = {}
    for suf in PROP_SUFFIXES:
        c = text.count(suf)
        if c:
            counts[suf] = c
    # 去掉被更长词包含的短词重复计数（如 腕带 ⊂ 住院腕带）
    items = sorted(counts.items(), key=lambda x: -x[1])
    out = []
    for w, c in items:
        if any(w != w2 and w in w2 and c2 >= c * 0.8 for w2, c2 in items):
            continue
        out.append({"term": w, "count": c})
    return out[:topn]


def title_prop_gate(doc, title, ir):
    out = []
    if not title:
        return out, {"skipped": "未提供标题"}
    contract = (ir or {}).get("title_prop_contract") or {}
    info = {"title": title}
    if contract.get("core_prop"):
        core = contract["core_prop"]
        aliases = list(contract.get("aliases") or [])
        terms = [core] + aliases
        min_m = int(contract.get("min_total_mentions") or 1)
        anchors = contract.get("title_anchors") or []
        cnt = sum(doc.body.count(t) for t in terms)
        info.update({"source": "ir", "core_prop": core, "aliases": aliases, "mentions": cnt, "min_total_mentions": min_m})
        absent_anchor = [a for a in anchors if a not in title]
        if cnt < min_m:
            cands = body_prop_candidates(doc)
            p = doc.first_para_with(core)
            out.append(finding("blocking", "TITLE_PROP_MISMATCH", "B", {"char_pct": None},
                               f"IR 核心道具「{core}」(含别名) 正文出现 {cnt} 次 < 要求 {min_m}；正文高频道具候选 {cands[:5]}",
                               f"让「{core}」成为正文推动反转的道具，或把标题改为正文真正使用的道具", p, p))
        if absent_anchor:
            info["anchors_absent_from_title"] = absent_anchor
        # 标题里出现了别的道具词而核心道具不在标题
        tterms, _ = title_terms(title)
        other = [t for t in tterms if not any(t in x or x in t for x in terms)]
        if other and not any(x in title for x in terms):
            cands = body_prop_candidates(doc)
            out.append(finding("blocking", "TITLE_PROP_MISMATCH", "B", {},
                               f"标题含道具词 {other}，但 IR 核心道具是「{core}」（正文 {cnt} 次）；正文高频道具 {cands[:5]}",
                               "统一标题道具与正文完成反转的道具"))
        return out, info
    # 无 IR：从标题自动抽取道具词
    tterms, _ = title_terms(title)
    info.update({"source": "auto", "title_prop_terms": tterms})
    if not tterms:
        info["note"] = "标题未检出道具词，跳过（可用 IR.title_prop_contract 指定）"
        return out, info
    cands = body_prop_candidates(doc)
    info["body_top_props"] = cands
    # 长词包含短词时（如「住院腕带」⊃「腕带」），若长词正文 0 次而短词有出现，以短词为准
    tterms = [t for t in tterms if not (doc.body.count(t) == 0 and any(o != t and o in t and doc.body.count(o) > 0 for o in tterms))]
    info["title_prop_terms_checked"] = tterms
    for t in tterms:
        c = doc.body.count(t)
        info.setdefault("counts", {})[t] = c
        stronger = [x for x in cands if x["term"] != t and t not in x["term"] and x["term"] not in t and x["count"] >= 5 and x["count"] >= 3 * max(c, 1)]
        if c == 0 or (c <= 2 and stronger):
            if stronger or c == 0:
                out.append(finding("blocking", "TITLE_PROP_MISMATCH", "B", {},
                                   f"标题道具「{t}」正文出现 {c} 次；正文高频道具候选 {stronger[:3] or cands[:3]}",
                                   f"标题改为正文真正完成反转的道具（如 {stronger[0]['term'] if stronger else '正文核心道具'}），或在正文补足「{t}」的关键作用"))
    return out, info


def ending_gate(doc, ir):
    contract = ((ir or {}).get("meta") or {}).get("ending_emotion_contract")
    if not contract:
        return [], {"skipped": "未提供 IR.meta.ending_emotion_contract"}
    tail = doc.tail_pct(15.0)
    n = max(non_ws(tail), 1)
    cnt = lambda ws: sum(tail.count(w) for w in ws)
    rec, irr, jus = cnt(RECON_WORDS), cnt(IRREV_WORDS), cnt(JUSTICE_WORDS)
    dens = lambda c: round(c / n * 1000, 2)
    info = {"contract": contract, "tail_chars": n, "reconciliation_hits": rec, "irreversible_hits": irr, "justice_hits": jus,
            "reconciliation_per_1k": dens(rec), "irreversible_per_1k": dens(irr)}
    out = []
    start_para = doc.para_at_pct(85.0)
    loc = {"char_pct": 85.0}
    if contract in ("irreversible_regret", "departure"):
        if rec >= 3 and rec >= irr:
            hits = sorted({w for w in RECON_WORDS if w in tail})
            out.append(finding("blocking", "ENDING_DRIFT", "B", loc,
                               f"契约 {contract}，但末尾 15% 和解/团聚类词 {rec} 次 {hits[:8]}，不可逆类词 {irr} 次",
                               "按契约改写结局：关系不修复、失去不可逆；删除团聚/共同赴约/原谅回归等收束", start_para, doc.n))
    elif contract == "reconciliation":
        if irr >= 3 and irr > rec * 2:
            hits = sorted({w for w in IRREV_WORDS if w in tail})
            out.append(finding("blocking", "ENDING_DRIFT", "B", loc,
                               f"契约 reconciliation，但末尾 15% 不可逆/决裂类词 {irr} 次 {hits[:8]}，和解类 {rec} 次",
                               "按契约让关系修复落到具体行动", start_para, doc.n))
    elif contract == "cold_justice":
        if jus == 0 and rec >= 3:
            out.append(finding("warn", "ENDING_DRIFT_SUSPECT", "B", loc,
                               f"契约 cold_justice，末尾 15% 未见清算类词，和解类 {rec} 次", "确认反派/亏欠方是否付出代价", start_para, doc.n))
    return out, info


def act_ranges_pct(ir):
    beats = (ir or {}).get("beat_sheet") or []
    acts = {}
    cum = 0.0
    total = sum(float(b.get("target_share") or 0) for b in beats) or 1.0
    for b in beats:
        a = b.get("act")
        share = float(b.get("target_share") or 0) / total * 100
        lo, hi = cum, cum + share
        cum = hi
        if a in acts:
            acts[a][1] = hi
        else:
            acts[a] = [lo, hi]
    return acts


def foreshadow_gate(doc, ir):
    led = (ir or {}).get("foreshadowing_ledger")
    if not led:
        return [], {"skipped": "未提供 IR.foreshadowing_ledger"}
    acts = act_ranges_pct(ir)
    max_act = max(acts) if acts else None
    out, rows = [], []
    for f in led:
        kws = [k for k in (f.get("keywords") or []) if k]
        s_act, p_act = f.get("setup_act"), f.get("payoff_act")
        if acts and s_act in acts:
            s_lo, s_hi = acts[s_act]
        else:
            s_lo, s_hi = 0.0, 50.0
        if acts and p_act in acts:
            p_lo, p_hi = acts[p_act]
        else:
            p_lo, p_hi = 50.0, 100.0
        # setup 允许出现在 payoff 之前任意位置（提前埋设不算错），payoff 区间必须出现
        setup_text = doc.text_between_pct(0.0, max(s_hi, p_lo) - 0.0001)
        payoff_text = doc.text_between_pct(p_lo, 100.0)
        in_setup = {k: setup_text.count(k) for k in kws}
        in_pay = {k: payoff_text.count(k) for k in kws}
        ok_setup = any(v > 0 for v in in_setup.values())
        ok_pay = any(v > 0 for v in in_pay.values())
        rows.append({"id": f.get("id"), "keywords": kws, "setup_window": [round(s_lo, 1), round(s_hi, 1)],
                     "payoff_window": [round(p_lo, 1), round(p_hi, 1)], "setup_hits": in_setup, "payoff_hits": in_pay,
                     "paid": ok_setup and ok_pay})
        if not ok_setup:
            out.append(finding("blocking", "FORESHADOWING_NOT_PLANTED", "B", {"char_pct": round(s_lo, 1)},
                               f"伏笔 {f.get('id')}「{f.get('prop_or_clue')}」关键词 {kws} 在埋设区间（0–{max(s_hi, p_lo):.0f}%）未出现",
                               "在前半程补上伏笔的埋设", doc.para_at_pct(s_lo), doc.para_at_pct(max(s_hi, p_lo))))
        if not ok_pay:
            out.append(finding("blocking", "UNPAID_FORESHADOWING", "B", {"char_pct": round(p_lo, 1)},
                               f"伏笔 {f.get('id')}「{f.get('prop_or_clue')}」关键词 {kws} 在回收区间（{p_lo:.0f}%–100%）未出现",
                               "在回收幕让伏笔兑现，或从 IR 账本中删除该伏笔", doc.para_at_pct(p_lo), doc.n))
    return out, {"acts": {str(k): [round(v[0], 1), round(v[1], 1)] for k, v in acts.items()}, "max_act": max_act, "items": rows}


def window_metrics(text):
    n = max(non_ws(text), 1)
    dlg = sum(non_ws(m) for m in re.findall(r"“[^”]*”|「[^」]*」|\"[^\"]*\"", text))
    conf = sum(text.count(w) for w in CONFLICT_WORDS)
    rev = sum(text.count(w) for w in REVERSAL_WORDS)
    qs = text.count("？") + text.count("?")
    return {"chars": n, "dialogue_pct": round(dlg / n * 100, 1), "conflict_per_1k": round(conf / n * 1000, 1),
            "reversal_per_1k": round(rev / n * 1000, 1), "questions": qs,
            "hook_score": round(dlg / n * 100 + conf / n * 1000 + rev / n * 1000 * 0.5 + qs * 2, 1)}


FLAT_HOOK_SCORE = 25.0


def paywall_gate(doc, platform, pw_sim=None):
    out, info = [], {}
    if platform == "fanqie":
        for pct in (30.0, 40.0):
            txt = doc.text_between_pct(pct - 3.0, pct + 1.0)
            m = window_metrics(txt)
            info[f"cut{int(pct)}"] = m
            if m["chars"] > 200 and m["hook_score"] < FLAT_HOOK_SCORE:
                out.append(finding("warn", "FLAT_PAYWALL", "B", {"char_pct": pct},
                                   f"{int(pct)}% 卡点窗口张力分 {m['hook_score']} < {FLAT_HOOK_SCORE}（对话 {m['dialogue_pct']}%、冲突 {m['conflict_per_1k']}/千字、反转 {m['reversal_per_1k']}/千字、问句 {m['questions']}）",
                                   f"在 {int(pct)}% 附近安排冲突升级、反转或悬念，不要平铺直叙切卡点",
                                   doc.para_at_pct(pct - 3.0), doc.para_at_pct(pct + 1.0)))
    elif platform == "yanyan":
        heads = doc.sections
        if len(heads) >= 3:
            end_para = heads[2]["start_para"] - 1
            start_para = heads[1]["start_para"]
            seg = [p["text"] for p in doc.paras[start_para - 1:end_para] if not p["heading"]]
            txt = "\n".join(seg)
            # 付费卡点前 400 字窗口
            acc, tail = 0, []
            for t in reversed(seg):
                tail.append(t)
                acc += non_ws(t)
                if acc >= 400:
                    break
            m = window_metrics("\n".join(reversed(tail)))
            info["paywall_section_tail400"] = m
            if m["chars"] > 200 and m["hook_score"] < FLAT_HOOK_SCORE:
                out.append(finding("warn", "FLAT_PAYWALL", "B", {"section": 3, "char_pct": pw_sim["sim_pct"] if pw_sim else None},
                                   f"盐言付费卡点前 400 字张力分 {m['hook_score']} < {FLAT_HOOK_SCORE}",
                                   "在第 3 小节末安排强钩子（冲突升级/反转/悬念）", max(start_para, end_para - len(tail) + 1), end_para))
    return out, info



# ---------------- Layer C 质量诊断（只 warn） ----------------
CHENGYU_Q = ["理直气壮", "理所当然", "不动声色", "若无其事", "面不改色", "目瞪口呆", "不可思议", "难以置信", "显而易见", "毫无疑问",
             "心安理得", "心照不宣", "心平气和", "哑口无言", "无言以对", "无可奈何", "无动于衷", "冷嘲热讽", "咄咄逼人", "盛气凌人",
             "趾高气扬", "居高临下", "自以为是", "自作聪明", "天经地义", "名正言顺", "堂而皇之", "肆无忌惮", "有恃无恐", "得寸进尺",
             "变本加厉", "恩将仇报", "落井下石", "一清二楚", "清清楚楚", "一五一十", "小心翼翼", "步步紧逼", "胸有成竹", "斩钉截铁",
             "振振有词", "口口声声", "煞有介事", "装模作样", "面面相觑", "议论纷纷", "七嘴八舌", "鸦雀无声", "灯火通明", "焕然一新",
             "鸡飞狗跳", "天翻地覆", "撕心裂肺", "精疲力竭", "疲惫不堪", "焦头烂额", "狼狈不堪", "身败名裂", "一无所有", "众叛亲离",
             "白手起家", "扬眉吐气", "顺藤摸瓜", "真相大白", "水落石出", "原形毕露", "一目了然", "滔滔不绝", "历历在目", "恍如隔世",
             "相依为命", "喜新厌旧", "罪有应得", "自食恶果", "自作自受", "狗急跳墙", "垂死挣扎", "追悔莫及", "后悔莫及", "尘埃落定",
             "不怒自威", "得意洋洋", "幸灾乐祸", "滴水不漏", "越俎代庖", "不知所措", "手足无措", "惊慌失措", "措手不及"]
SLOGAN_Q = ["从来不是", "从不该", "才真正", "才都能", "真正值得", "余生的每一", "这就是人生", "人生从来"]
SPOILER_Q = ["这哪是", "纸包不住火", "弥天大案", "真相就是", "原来这一切都是"]
DESC_HEAD_Q = re.compile(r"^[一二三四五六七八九十]+、\S+")


def _quality_paras(doc):
    return [p for p in doc.paras if not p["heading"]]


def quality_metrics(doc):
    raw = doc.raw
    body_paras = _quality_paras(doc)
    body = "\n".join(p["text"] for p in body_paras)
    ns = non_ws(raw)
    pl = [p["len"] for p in body_paras] or [0]
    mean = st.mean(pl) or 1
    sents = [x.strip() for x in re.split(r"(?<=[。！？!?])", body) if re.search(r"[\u4e00-\u9fff]", x)]
    sl = [non_ws(x) for x in sents] or [0]
    desc_heads = [p for p in doc.paras if p["heading"] and DESC_HEAD_Q.match(p["text"]) and not re.fullmatch(r"[一二三四五六七八九十]+、", p["text"])]
    total = sum(p["len"] for p in body_paras) or 1
    cum = 0
    mid = ""
    mid_para = None
    for i, p in enumerate(doc.paras):
        if p["heading"]:
            continue
        cum += p["len"]
        if mid_para is None and cum / total * 100 >= 29.5:
            mid = p["text"]
            mid_para = i + 1
    last = body_paras[-1]["text"] if body_paras else ""
    return {
        "non_ws_chars": ns,
        "para_cv": round(st.pstdev(pl) / mean, 3),
        "sent_median": st.median(sl),
        "sent_long_pct_ge40": round(sum(1 for x in sl if x >= 40) / len(sl) * 100, 1),
        "chengyu_per_10k": round(sum(body.count(w) for w in CHENGYU_Q) / max(ns, 1) * 10000, 2),
        "ai50_per_10k": round(sum(raw.count(w) for w in AI50) / max(ns, 1) * 10000, 2),
        "descriptive_numbered_heads": len(desc_heads),
        "corner_quote_count": raw.count("「") + raw.count("」") + raw.count("『") + raw.count("』"),
        "midpoint_para": mid_para,
        "midpoint_spoiler_hits": [w for w in SPOILER_Q if w in mid],
        "last_para_slogan_hits": [w for w in SLOGAN_Q if w in last] if not last.startswith(("“", "\"", "「")) else [],
    }


def layer_c_quality(doc, platform):
    q = quality_metrics(doc)
    out = []
    if q["para_cv"] < 0.60:
        out.append(finding("warn", "QUALITY_CV_COLLAPSE", "C", {},
                           f"段长 CV {q['para_cv']} < 0.60，段落长短过于均匀（旧拒稿 v2 机械切段后为 0.45–0.53）",
                           "不要用脚本统一切段；把冲突对白拆成短段，把关键场景写成较长段，恢复长短交错"))
    if q["sent_median"] >= 32 and q["sent_long_pct_ge40"] >= 35:
        out.append(finding("warn", "QUALITY_LONG_SENTENCE", "C", {},
                           f"句长中位数 {q['sent_median']} 字、≥40 字长句占 {q['sent_long_pct_ge40']}%（签约组中位 26 字 / 22.6%）",
                           "把多重定语和连串分句拆开，动作与对白用短句落地；不要为凑字数拉长句子"))
    if q["chengyu_per_10k"] >= 9.5 and q["ai50_per_10k"] >= 33:
        out.append(finding("warn", "QUALITY_TEMPLATE_LEXICON", "C", {},
                           f"成语表 {q['chengyu_per_10k']}/万字、AI50 {q['ai50_per_10k']}/万字（签约组中位 7.99 / 31.09）",
                           "把成语和神态套话换成这个人物才会做的具体动作、物件或原话"))
    if platform == "fanqie" and q["non_ws_chars"] < 13275 and q["descriptive_numbered_heads"] >= 3:
        out.append(finding("warn", "QUALITY_SHORT_BATCH_FORM", "C", {},
                           f"非空白 {q['non_ws_chars']} 字 < 13275，且有 {q['descriptive_numbered_heads']} 个带文字的「一、X」序号小标题",
                           "补足有效情节到签约稿常见长度（约 1.38–1.5 万字），序号小标题改为无序号分隔或删去；此项是同批风险提示，今日同批过审稿也同样命中"))
    if q["corner_quote_count"] and platform != "fanqie":  # 番茄已由 FANQIE_FORBIDDEN_MARKS 报告直角引号
        out.append(finding("warn", "QUALITY_CORNER_QUOTES", "C", {},
                           f"直角引号/双直角引号 {q['corner_quote_count']} 个", "统一改为弯引号“”"))
    if q["last_para_slogan_hits"]:
        out.append(finding("warn", "QUALITY_ENDING_SLOGAN", "C", {"para": doc.n},
                           f"末段旁白含议论口号词：{'、'.join(q['last_para_slogan_hits'])}",
                           "删掉替读者总结道理的末段，停在人物的动作、物件或一句原话上"))
    if q["midpoint_spoiler_hits"]:
        out.append(finding("warn", "QUALITY_MIDPOINT_SPOILER", "C", {"para": q["midpoint_para"], "char_pct": 30.0},
                           f"30% 附近段落提前揭底：{'、'.join(q['midpoint_spoiler_hits'])}",
                           "卡点处只露证据或反常，不由叙述者宣布真相；把揭底移到卡点之后"))
    return out, q


# ---------------- main ----------------
def lint(path, platform, ir=None, mode="shadow", title=None, paywall_section=None):
    raw = Path(path).read_text(encoding="utf-8")
    if not title and ir:
        title = ((ir.get("meta") or {}).get("title"))
    doc = Doc(raw, title=title)
    findings = []
    details = {}
    pw = None
    if platform == "fanqie":
        f, s, ok = layer_a_fanqie(doc, mode)
        findings += f
        details["surface"] = s
        details["fanqie_surface_pass_all"] = ok
    elif platform == "yanyan":
        f, s, pw = layer_a_yanyan(doc, mode, paywall_section)
        findings += f
        details["surface"] = s
        details["yanyan_paywall"] = pw
    else:
        details["surface"] = surface_stats(doc)
    findings += platform_fingerprint(doc, platform)
    f, info = title_prop_gate(doc, doc.title, ir)
    findings += f
    details["title_prop"] = info
    f, info = ending_gate(doc, ir)
    findings += f
    details["ending"] = info
    f, info = foreshadow_gate(doc, ir)
    findings += f
    details["foreshadowing"] = info
    f, info = paywall_gate(doc, platform, pw)
    findings += f
    details["paywall_hook"] = info
    f, q = layer_c_quality(doc, platform)
    findings += f
    details["quality"] = q
    blocking = [x for x in findings if x["severity"] == "blocking"]
    warn = [x for x in findings if x["severity"] == "warn"]
    # Layer C 只作诊断，不计入 score，保持既有分数口径可比
    warn_scored = [x for x in warn if x.get("layer") != "C"]
    score = max(0, 100 - 15 * len(blocking) - 3 * len(warn_scored))
    return {
        "path": str(path), "platform": platform, "mode": mode, "title": doc.title,
        "sections": len(doc.sections), "paragraphs": doc.n,
        "blocking_count": len(blocking), "warn_count": len(warn),
        "quality_warn_count": len([x for x in warn if x.get("layer") == "C"]),
        "blocking_codes": sorted({x["code"] for x in blocking}),
        "all_codes": sorted({x["code"] for x in findings}),
        "score": score, "passed": not blocking,
        "findings": findings, "details": details,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("story")
    ap.add_argument("--platform", choices=["fanqie", "yanyan", "literary"], required=True)
    ap.add_argument("--ir")
    ap.add_argument("--mode", choices=["shadow", "enforce"], default="shadow")
    ap.add_argument("--title")
    ap.add_argument("--paywall-section")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    ir = None
    if a.ir:
        try:
            ir = json.loads(Path(a.ir).read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            print(f"无法读取 IR：{e}")
            return 2
    if not Path(a.story).exists():
        print(f"找不到稿件：{a.story}")
        return 2
    rep = lint(a.story, a.platform, ir, a.mode, a.title, a.paywall_section)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"{rep['path']}  平台 {a.platform}  模式 {a.mode}  blocking {rep['blocking_count']}  warn {rep['warn_count']}  score {rep['score']}")
        for x in rep["findings"]:
            loc = ", ".join(f"{k}={v}" for k, v in x["location"].items() if v is not None)
            print(f"  [{x['severity']}] {x['code']} ({loc}) {x['evidence']} → {x['fix_hint']}")
        pw = rep["details"].get("yanyan_paywall")
        if pw:
            print(f"  盐言后台付费点仿真 {pw['sim_pct']}%（显示约 {pw['sim_display']}%）")
    if a.mode == "enforce" and rep["blocking_count"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
