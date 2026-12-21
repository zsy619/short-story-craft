#!/usr/bin/env python3
"""短篇小说确定性脚本质检工具（纯 Python 3 标准库，只读检测，可选导出干净粘贴版）。

功能：
1. 开篇前 300 字张力与钩子信号检测（信息墙/清嗓子预警、对话与动作信号）
2. 中文去 AI 味与节奏量化检测（高频 AI 滑词、上帝腔、破折号密度、裁决词、重复退化、句长节奏）
3. 分节结构与双层反转/中段转折区校验（支持可选付费卡点区间参考）
4. 跨稿人名/地名/职业避重检索（扫描既有作品目录，输出 0 命中或逐条命中上下文）
5. 平台干净粘贴版导出与校验（剥离 Markdown 标记、统一换行、0 残留校验）
6. 50 分去 AI 味评分卡（5 维 × 10 分；总分 <40 或任一维 <7 触发定向重写，最多 2 轮）+ 声线锚点与 --voice-ref 声线保真对比
7. 中文 AI 套话/翻译腔与公文、互联网黑话机检（叙述部分）
8. 双口径字数（非空白字符 / 纯汉字）与可选标题长度预检（默认上限 25，含标点与数字）
9. 开篇「事情要从……说起」长倒叙信号与结尾高频总结套话：只提示，不作 blocking

原则：检测器是毛刺探测器，不是裁判；有力短句不为检测器牺牲。

用法示例：
  python3 scripts/short_story_qa.py 稿件.md
  python3 scripts/short_story_qa.py 稿件.md --paywall-min 40 --paywall-max 48
  python3 scripts/short_story_qa.py 稿件.md --dedup-dir /workspace/stories --terms "乔知宁,槐州市,质检员"
  python3 scripts/short_story_qa.py 稿件.md --deai50-only            # 改前体检
  python3 scripts/short_story_qa.py 改后.md --voice-ref 改前.md --json  # 改后复测声线
  python3 scripts/short_story_qa.py 稿件.md --export-clean 稿件_干净粘贴版.txt --strip-section-numbers
  python3 scripts/short_story_qa.py 稿件.md --title "短故事名称" --max-title-len 25
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HAN_RE = re.compile(r"[\u4e00-\u9fff]")
QUOTE_RE = re.compile(r"[「“]([^」”]*)[」”]")
DASH_RE = re.compile(r"——|--")
HEADING_RE = re.compile(r"^\s*#{1,3}\s+(.*)$")
SECTION_NUM_RE = re.compile(
    r"^\s*(?:第[零〇一二三四五六七八九十百千万两0-9０-９]+[章节回卷集篇话部幕]|[（(]?[0-9０-９一二三四五六七八九十]+[）)、.．\s]+)\s*"
)
MD_RESIDUAL_PATTERNS = [
    (re.compile(r"^\s*#{1,6}\s+", re.M), "Markdown 标题符号(#)"),
    (re.compile(r"\*\*[^*\n]+\*\*"), "Markdown 粗体(**)"),
    (re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"), "Markdown 斜体(*)"),
    (re.compile(r"^\s*>\s+", re.M), "Markdown 引用(>)"),
    (re.compile(r"^\s*[-*_]{3,}\s*$", re.M), "Markdown 分割线(---/***)"),
    (re.compile(r"\x60{3}"), "Markdown 代码块"),
    (re.compile(r"<!--.*?-->", re.S), "HTML 注释"),
]

# 分级 AI 腔词表（阻塞级 = 强 AI 套路/上帝腔；建议级 = 高频滑词/高压副词/裁决词）
BLOCKING_AI_PATTERNS = [
    (re.compile(r"而[他她它我]不知道的是"), "上帝腔「而X不知道的是」"),
    (re.compile(r"值得注意的是|不可否认的是|综上所述|总而言之|由此可见"), "论文/报告衔接腔"),
    (re.compile(r"在这个.*?的时代|随着.*?的发展"), "宏大社论起手式"),
    (re.compile(r"命运的齿轮开始转动|空气仿佛凝固"), "高频网文AI陈词"),
]

SUGGEST_AI_PATTERNS = [
    (re.compile(r"不是[^，。！？\n]{1,16}，而是"), "「不是A，而是B」排比滑词"),
    (re.compile(r"一丝(?:冷笑|苦笑|笑意|寒意|慌乱|异样|不安|愧疚|得意|嘲讽)?"), "高频微情绪滑词「一丝」"),
    (re.compile(r"不由得|不禁|下意识地|情不自禁"), "弱驱动副词「不由得/不禁/下意识地」"),
    (re.compile(r"猛地|死死地?|骤然|瞬间|刹那间"), "高压动作副词密集风险"),
    (re.compile(r"眼底闪过|眸色一沉|嘴角微扬|瞳孔骤缩|指尖发白"), "模板化微表情"),
    (re.compile(r"与此同时|换句话说|事实上|某种程度上"), "书面翻译/衔接腔"),
]

JUDGMENT_PATTERNS = [
    (re.compile(r"其实|毕竟|他没有别的办法|她没有别的办法|说到底|归根结底"), "作者代判/说教裁决词"),
]

ENDING_PREACH_RE = re.compile(
    r"(?:这一刻[，,]?我终于明白|原来[，,]?人生就是|这让我懂得了|从那以后我学会了|这就是所谓的|或许这就是)"
)

# 开篇长倒叙信号：只提示，不作 blocking
FLASHBACK_OPENING_RE = re.compile(
    r"(?:事情|故事|这事)要从[^。！？\n]{0,16}说起|"
    r"要从(?:[一二三四五六七八九十两0-9０-９]+(?:个)?(?:年|月|天|日)|很久|那时)前说起"
)

# 结尾高频抽象总结套话：只提示，不作 blocking
ENDING_SELF_SLOGAN_RE = re.compile(
    r"永远只属于我自己|只为自己而?活|从此只为自己|我只属于我自己"
)

ACTION_SIGNALS = re.compile(
    r"[推拉抓捏拍摔撕砸翻掏递塞按敲盯抬低转走跑冲停坐站跪笑哭喊问说看听闻摸]"
)


def strip_markdown_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def count_han(text: str) -> int:
    return len(HAN_RE.findall(text))


def count_non_whitespace(text: str) -> int:
    """平台编辑器常见口径：去掉空白后的字符数（汉字、标点、数字、字母均计 1）。"""
    return sum(1 for ch in text if not ch.isspace())


def title_char_len(title: str) -> int:
    """标题长度：含标点与数字，每个字符计 1；只去掉首尾空白。"""
    return len(title.strip())


def check_title(title: str, max_len: int = 25) -> dict[str, Any]:
    cleaned = title.strip()
    length = title_char_len(cleaned)
    over = length > max_len
    return {
        "title": cleaned,
        "length": length,
        "max_len": max_len,
        "ok": not over,
        "over_by": max(0, length - max_len),
        "rule": f"标题须在 {max_len} 字以内（含标点与数字）",
        "editor_hint": "请输入25字以内的短故事名称" if max_len == 25 else None,
    }


NUMBER_OR_CONFLICT_RE = re.compile(
    r"[0-9０-９]+|[一二三四五六七八九十百千万两]+(?:块|元|万|千|百|天|日|号|点|分|小时|个月)|"
    r"扣|罚|裁|辞|降|欠|倒挂|末位|加班|奖金|绩效|报价|交接|验收"
)


def split_sections(text: str) -> list[tuple[str, str]]:
    clean = strip_markdown_comments(text)
    sections: list[tuple[str, str]] = []
    title: str | None = None
    buf: list[str] = []
    for line in clean.splitlines():
        m = HEADING_RE.match(line)
        if m:
            if title is not None or any(b.strip() for b in buf):
                sections.append((title or "(导语/无标题)", "\n".join(buf).strip()))
            title = m.group(1).strip()
            buf = []
        else:
            buf.append(line)
    if title is not None or any(b.strip() for b in buf):
        sections.append((title or "(全文)", "\n".join(buf).strip()))
    return sections


def check_opening(body: str) -> dict[str, Any]:
    """检查前 300 汉字的张力与信息墙风险。"""
    chars = []
    han_seen = 0
    for ch in body:
        chars.append(ch)
        if HAN_RE.match(ch):
            han_seen += 1
            if han_seen >= 300:
                break
    head = "".join(chars)
    paras = [p.strip() for p in head.splitlines() if p.strip()]
    quotes = QUOTE_RE.findall(head)
    quote_han = sum(count_han(q) for q in quotes)
    action_hits = len(ACTION_SIGNALS.findall(head))
    long_paras = [p for p in paras if count_han(p) >= 140]
    short_paras = [p for p in paras if 0 < count_han(p) <= 15]
    conflict_or_number_hits = len(NUMBER_OR_CONFLICT_RE.findall(head))
    has_action_or_dialogue = action_hits >= 1 or quote_han >= 1
    has_conflict_or_number = conflict_or_number_hits >= 1
    warnings = []
    hints = []
    if len(long_paras) >= 1 and quote_han == 0 and action_hits < 4:
        warnings.append("前300字存在长说明段且缺少动作/对白，疑似「信息墙/清嗓子开局」")
    if action_hits < 3 and quote_han < 10:
        warnings.append("前300字动作与对话信号偏弱，建议前移核心冲突或承压动作")
    if not (has_conflict_or_number and has_action_or_dialogue):
        warnings.append("前300字未同时具备「具体冲突/数字」与「动作或对话」，建议把账目、节点或错位写进现场")
    if paras and len(short_paras) / max(len(paras), 1) >= 0.7 and len(paras) >= 6:
        hints.append("前300字段落偏短，移动端短段节奏仅提示，不作 blocking；请人工看是否碎段藏住了空人物")
    flashback_chars = []
    flashback_han = 0
    for ch in body:
        flashback_chars.append(ch)
        if HAN_RE.match(ch):
            flashback_han += 1
            if flashback_han >= 600:
                break
    flashback_hits = FLASHBACK_OPENING_RE.findall("".join(flashback_chars))
    if flashback_hits:
        hints.append(
            "开篇出现「事情要从……说起」式长倒叙信号，请人工核对是否卸掉了前300字张力；此项只提示，不作 blocking"
        )
    return {
        "checked_han": han_seen,
        "paragraph_count": len(paras),
        "dialogue_han": quote_han,
        "action_signal_hits": action_hits,
        "conflict_or_number_hits": conflict_or_number_hits,
        "has_conflict_or_number": has_conflict_or_number,
        "has_action_or_dialogue": has_action_or_dialogue,
        "short_paragraph_count": len(short_paras),
        "long_info_wall_paras": len(long_paras),
        "flashback_signal_hits": flashback_hits,
        "warnings": warnings,
        "hints": hints,
    }


def check_deai_and_rhythm(text: str) -> dict[str, Any]:
    clean = strip_markdown_comments(text)
    body_lines = [ln for ln in clean.splitlines() if not HEADING_RE.match(ln)]
    body = "\n".join(body_lines)
    total_han = count_han(body)
    per_k = max(total_han / 1000.0, 0.1)

    blocking_hits: list[dict[str, Any]] = []
    for rx, label in BLOCKING_AI_PATTERNS:
        matches = rx.findall(body)
        if matches:
            blocking_hits.append({"rule": label, "count": len(matches), "samples": matches[:3]})

    suggest_hits: list[dict[str, Any]] = []
    for rx, label in SUGGEST_AI_PATTERNS:
        matches = rx.findall(body)
        if matches:
            density = round(len(matches) / per_k, 2)
            if len(matches) >= 3 or density >= 0.6:
                suggest_hits.append({
                    "rule": label,
                    "count": len(matches),
                    "per_1k_han": density,
                    "samples": matches[:3],
                })

    judgment_hits: list[dict[str, Any]] = []
    for rx, label in JUDGMENT_PATTERNS:
        matches = rx.findall(body)
        if matches:
            judgment_hits.append({"rule": label, "count": len(matches), "samples": matches[:4]})

    dash_count = len(DASH_RE.findall(body))
    dash_per_k = round(dash_count / per_k, 2)

    sents = [s.strip() for s in re.split(r"[。！？!?…\n]+", body) if count_han(s) > 0]
    sent_lens = [count_han(s) for s in sents]
    avg_len = round(statistics.mean(sent_lens), 1) if sent_lens else 0.0
    std_len = round(statistics.pstdev(sent_lens), 1) if len(sent_lens) > 1 else 0.0
    short_ratio = round(sum(1 for n in sent_lens if n <= 6) / max(len(sent_lens), 1), 3)

    paras = [p.strip() for p in body.splitlines() if count_han(p) >= 6]
    adj_head_repeats = 0
    for i in range(1, len(paras)):
        h1 = "".join(HAN_RE.findall(paras[i - 1]))[:3]
        h2 = "".join(HAN_RE.findall(paras[i]))[:3]
        if len(h1) == 3 and h1 == h2:
            adj_head_repeats += 1

    four_grams = Counter()
    for p in paras:
        han_seq = "".join(HAN_RE.findall(p))
        for i in range(0, len(han_seq) - 3):
            four_grams[han_seq[i : i + 4]] += 1
    top_repeats = [(g, c) for g, c in four_grams.most_common(8) if c >= max(6, int(per_k * 1.2))]

    warnings = []
    if dash_per_k > 1.2:
        warnings.append(f"破折号偏密：{dash_count} 处（{dash_per_k}/千字，建议 ≤1.0/千字）")
    if adj_head_repeats >= 4:
        warnings.append(f"相邻段首 3 字重复 {adj_head_repeats} 次，存在句式起手复读风险")
    if std_len < 5.5 and len(sent_lens) >= 20:
        warnings.append(f"句长方差偏低（均值 {avg_len} / 标准差 {std_len}），节奏可能过于均匀")

    return {
        "total_han": total_han,
        "blocking_count": sum(h["count"] for h in blocking_hits),
        "blocking_hits": blocking_hits,
        "suggest_count": sum(h["count"] for h in suggest_hits),
        "suggest_hits": suggest_hits,
        "judgment_hits": judgment_hits,
        "dash_count": dash_count,
        "dash_per_1k_han": dash_per_k,
        "sentence_count": len(sent_lens),
        "avg_sentence_han": avg_len,
        "std_sentence_han": std_len,
        "short_sentence_ratio": short_ratio,
        "adjacent_para_head_repeats": adj_head_repeats,
        "high_freq_4grams": top_repeats,
        "warnings": warnings,
    }


def check_structure(
    sections: list[tuple[str, str]],
    paywall_min: float | None,
    paywall_max: float | None,
) -> dict[str, Any]:
    total_han = sum(count_han(b) for _, b in sections)
    cum = 0
    sec_rows = []
    paywall_candidates = []
    for idx, (title, body) in enumerate(sections, 1):
        h = count_han(body)
        cum += h
        pct = round(cum / max(total_han, 1) * 100, 2)
        sec_rows.append({"index": idx, "title": title, "han": h, "cum_pct": pct})
        if paywall_min is not None and paywall_max is not None:
            if paywall_min <= pct <= paywall_max:
                paywall_candidates.append({"index": idx, "title": title, "cum_pct": pct})

    ending_preach = []
    ending_slogan_hits = []
    if sections:
        last_body = sections[-1][1]
        tail_paras = [p.strip() for p in last_body.splitlines() if p.strip()][-3:]
        tail_text = "\n".join(tail_paras)
        for m in ENDING_PREACH_RE.finditer(tail_text):
            ending_preach.append(m.group(0))
        for m in ENDING_SELF_SLOGAN_RE.finditer(tail_text):
            ending_slogan_hits.append(m.group(0))

    warnings = []
    hints = []
    if paywall_min is not None and paywall_max is not None and len(sections) > 1:
        if not paywall_candidates:
            warnings.append(
                f"未找到累计字数落在 {paywall_min}%–{paywall_max}% 区间的小节末点，请检查付费/中段卡点落位"
            )
    if ending_preach:
        warnings.append(f"末段命中说教/总结腔：{ending_preach}（建议删去题旨解说，停在余味处）")
    if ending_slogan_hits:
        hints.append(
            f"末段命中抽象总结套话：{ending_slogan_hits}（建议停在具体动作、有态度的短台词或可站队的处境；此项只提示，不作 blocking）"
        )

    return {
        "section_count": len(sections),
        "total_han": total_han,
        "sections": sec_rows,
        "paywall_candidates": paywall_candidates,
        "ending_preach_hits": ending_preach,
        "ending_slogan_hits": ending_slogan_hits,
        "warnings": warnings,
        "hints": hints,
    }


def run_dedup(dedup_dir: Path, terms: list[str], exclude_file: Path | None) -> dict[str, Any]:
    hits: dict[str, list[dict[str, Any]]] = {t: [] for t in terms}
    scanned_files = 0
    excl = exclude_file.resolve() if exclude_file else None
    for ext in ("*.md", "*.txt"):
        for fp in sorted(dedup_dir.rglob(ext)):
            if excl and fp.resolve() == excl:
                continue
            try:
                content = fp.read_text(encoding="utf8", errors="ignore")
            except OSError:
                continue
            scanned_files += 1
            for lineno, line in enumerate(content.splitlines(), 1):
                for t in terms:
                    if t and t in line:
                        if len(hits[t]) < 5:
                            hits[t].append({
                                "file": str(fp),
                                "line": lineno,
                                "excerpt": line.strip()[:80],
                            })
    total_hits = sum(len(v) for v in hits.values())
    return {
        "dedup_dir": str(dedup_dir),
        "scanned_files": scanned_files,
        "terms_checked": len(terms),
        "total_hits": total_hits,
        "zero_collision": total_hits == 0,
        "hits": {k: v for k, v in hits.items() if v},
    }


def check_clean_text(text: str) -> list[dict[str, Any]]:
    issues = []
    for rx, label in MD_RESIDUAL_PATTERNS:
        found = rx.findall(text)
        if found:
            issues.append({"rule": label, "count": len(found)})
    return issues


def export_clean_text(text: str, strip_section_numbers: bool = False) -> str:
    s = strip_markdown_comments(text)
    s = re.sub(r"\x60{3}.*?\x60{3}", "", s, flags=re.S)
    out_lines: list[str] = []
    for raw in s.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.match(r"^[-*_]{3,}$", line):
            continue
        m = HEADING_RE.match(line)
        if m:
            title = m.group(1).strip()
            if strip_section_numbers:
                title = SECTION_NUM_RE.sub("", title).strip()
            if title:
                out_lines.append(title)
            continue
        line = re.sub(r"^>\s*", "", line)
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", line)
        out_lines.append(line)
    return "\n\n".join(out_lines) + "\n"


# ---------------------------------------------------------------------------
# vNext 新增：50 分去 AI 味评分卡 + 声线锚点（体检优先；只读，不改稿）
# 来源映射：avoid-ai-writing（先体检/保声线）· humanizer 26 类 / Humanizer-zh 31 检查点
#          · stop-slop 5 维 × 10 分 · no-ai-slop 最小改动与 eval 复查闭环
# 立场：分数与命中是毛刺线索，不是判决；只为好读，不为躲检测；有辨识度的笔法不为分数磨平。
# ---------------------------------------------------------------------------

DEAI50_PASS_TOTAL = 40
DEAI50_PASS_DIM = 7
DEAI50_MAX_ROUNDS = 2

# 中文 AI 高频套话 / 翻译腔 / 总结升华（humanizer + Humanizer-zh）
ZH_AI_CLICHE_PATTERNS = [
    (re.compile(r"值得一提的是|值得注意的是|不得不说|不可否认"), "论文衔接腔「值得一提的是/不得不说」"),
    (re.compile(r"不仅如此|更重要的是|与此同时|换句话说|某种程度上|总的来说|总体而言"), "翻译/书面衔接腔"),
    (re.compile(r"事实上[，,]|显而易见|毋庸置疑"), "书面断言腔"),
    (re.compile(r"在这个[^。！？\n]{0,12}的(?:时代|世界)|随着[^。！？\n]{0,16}的(?:发展|深入|推进|普及)"), "宏大社论起手「随着……的发展」"),
    (re.compile(r"[嘴唇]角(?:勾起|扬起|浮现|噙着|泛起|扯出)(?:了)?一抹|一抹(?:笑意|弧度|冷笑|苦笑|嘲讽|讥讽|红晕)"), "模板神态「一抹弧度/笑意」"),
    (re.compile(r"空气(?:仿佛|似乎|瞬间)?凝固|时间(?:仿佛|似乎)(?:静止|停滞)|命运的齿轮"), "高频 AI 陈词"),
    (re.compile(r"空气中弥漫着|空气里弥漫着|眼中闪过|眼底闪过|眸[中底光]"), "模板化氛围/眼神"),
    (re.compile(r"而[他她它我]不知道的是|殊不知"), "上帝腔"),
]
# 公文 / 互联网黑话（Humanizer-zh §12 点名「赋能、闭环」；职场/现代/现实文叙述中误入）
ZH_JARGON_PATTERNS = [
    (re.compile(r"赋能|闭环|抓手|底层逻辑|顶层设计|组合拳|颗粒度|方法论|护城河|降本增效|链路|心智"), "公文/互联网黑话"),
    (re.compile(r"维度"), "黑话「维度」"),
]
# 情绪直接贴标签（展示而非告知）
EMOTION_LABEL_RE = re.compile(
    r"(?:感到|感觉到|心中|心里|内心)(?:一阵|一股|无比|十分|非常|深深的?|难以言喻的?)?(?:愤怒|委屈|悲伤|难过|恐惧|害怕|绝望|无力|愧疚|失落|痛苦|复杂|酸楚|喜悦|紧张|焦虑)"
    r"|(?:愤怒|悲伤|绝望|恐惧|愧疚|委屈)(?:涌上心头|涌了上来|袭来)"
    r"|复杂的情绪|五味杂陈|百感交集"
)
# 总结升华尾句
SUMMARY_ENDING_RE = re.compile(
    r"这一刻[，,]?.{0,6}(?:终于)?(?:明白|懂得|知道)|或许这就是|这就是所谓的|原来[，,]?(?:人生|生活|这世上)|"
    r"从那以后[，,]?.{0,6}(?:学会|懂得)|人生就是|生活还在继续|未来(?:可期|充满)|一切都(?:变了|结束了)"
)
NOT_BUT_RE = re.compile(r"不(?:只|仅|单单)?是[^，。！？\n]{1,20}[，,](?:而|更)是|不是[^。！？\n]{1,20}。\s*(?:而|却)是")
FANGFU_RE = re.compile(r"仿佛|似乎|好像")
ABSTRACT_NOUN_RE = re.compile(r"意义|命运|成长|人生|价值|灵魂|时光|岁月")
DE_CHAIN_RE = re.compile(r"的[^的，。！？\n]{1,8}的[^的，。！？\n]{1,8}的")
TRIAD_RE = re.compile(r"[^，。！？、\n]{1,6}、[^，。！？、\n]{1,6}(?:、|和|与)[^，。！？、\n]{1,6}")
CONCRETE_RE = re.compile(
    r"[0-9０-９一二三四五六七八九十百千万两]+(?:块|元|万|千|百|年|月|日|号|点|分|秒|次|页|张|层|楼|斤|米|厘米|岁|个|只|条|杯|碗|遍)"
    r"|[桌椅门窗杯碗筷锅盆纸笔手机钥匙发票单据账本信封盒箱袋瓶灯床被鞋衣袖口兜口袋墙地砖台阶楼梯车轮烟火水雨雪]"
)
VOICE_PARTICLES = "啊呀嘛呢吧啦呗咧哦噢哎唉"
PRONOUNS = ["我", "你", "他", "她", "它", "我们", "他们"]


def _deai_body(text: str) -> str:
    clean = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return "\n".join(ln for ln in clean.splitlines() if not re.match(r"^\s*#{1,6}\s+", ln))


def _han(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def _narration_only(body: str) -> str:
    """去掉引号内对白，只留叙述（公文黑话在人物对白里可能是职业口语，不算叙述腔）。"""
    return re.sub(r"[「“][^」”]*[」”]", "", body)


def _sentences(body: str) -> list[str]:
    return [s.strip() for s in re.split(r"[。！？!?…\n]+", body) if _han(s) > 0]


def voice_anchors(text: str) -> dict:
    """声线锚点：句长分布、人称与口癖、叙述体温（对白占比、语气词、感叹/问句）。"""
    import statistics as _st
    body = _deai_body(text)
    han = max(_han(body), 1)
    lens = [_han(s) for s in _sentences(body)]
    lens_sorted = sorted(lens)
    def pct(p):
        if not lens_sorted:
            return 0
        return lens_sorted[min(len(lens_sorted) - 1, int(p * (len(lens_sorted) - 1)))]
    quotes = re.findall(r"[「“]([^」”]*)[」”]", body)
    dlg = sum(_han(q) for q in quotes)
    narr = _narration_only(body)
    per_k = lambda n: round(n / han * 1000, 2)
    pron = {p: narr.count(p) for p in PRONOUNS}
    pron_total = max(sum(pron.values()), 1)
    first = pron["我"] + pron["我们"]
    person = "第一人称倾向" if first / pron_total >= 0.45 else ("第三人称倾向" if (pron["他"] + pron["她"]) / pron_total >= 0.45 else "混合/不明显")
    paras = [p.strip() for p in body.splitlines() if _han(p) > 0]
    sents_all = _sentences(body)
    return {
        "han": _han(body),
        "sentence_count": len(lens),
        "sentence_len_mean": round(_st.mean(lens), 1) if lens else 0.0,
        "sentence_len_std": round(_st.pstdev(lens), 1) if len(lens) > 1 else 0.0,
        "sentence_len_p10": pct(0.10),
        "sentence_len_p90": pct(0.90),
        "short_sentence_ratio": round(sum(1 for n in lens if n <= 6) / max(len(lens), 1), 3),
        "paragraph_count": len(paras),
        "avg_paragraph_han": round(_han(body) / max(len(paras), 1), 1),
        "person": person,
        "pronoun_counts": pron,
        "dialogue_ratio": round(dlg / han, 3),
        "particle_per_1k": per_k(sum(body.count(c) for c in VOICE_PARTICLES)),
        "exclaim_question_per_1k": per_k(body.count("！") + body.count("!") + body.count("？") + body.count("?")),
        "ellipsis_dash_per_1k": per_k(body.count("……") + len(re.findall(r"——", body))),
        "_sentences": len(sents_all),
    }


def compare_voice(before: dict, after: dict) -> dict:
    """声线保真：对比改前/改后（或作者样本/改后）锚点漂移。"""
    drift = []
    notes = []
    b_mean, a_mean = before["sentence_len_mean"], after["sentence_len_mean"]
    if b_mean:
        r = (a_mean - b_mean) / b_mean
        if abs(r) > 0.25:
            drift.append(f"平均句长变化 {r:+.0%}（{b_mean} → {a_mean}）")
    b_std, a_std = before["sentence_len_std"], after["sentence_len_std"]
    if b_std >= 4 and a_std < b_std * 0.7:
        drift.append(f"句长起伏被抹平（标准差 {b_std} → {a_std}）")
    if before["person"] != after["person"] and "不明显" not in before["person"] + after["person"]:
        drift.append(f"人称倾向改变（{before['person']} → {after['person']}）")
    if abs(after["dialogue_ratio"] - before["dialogue_ratio"]) > 0.15:
        drift.append(f"对白占比变化 {before['dialogue_ratio']:.0%} → {after['dialogue_ratio']:.0%}")
    bp, ap = before["particle_per_1k"], after["particle_per_1k"]
    if bp >= 3 and ap < bp * 0.5:
        drift.append(f"语气词/口癖密度下降过半（{bp} → {ap}/千字）")
    if before["short_sentence_ratio"] >= 0.15 and after["short_sentence_ratio"] < before["short_sentence_ratio"] * 0.4:
        notes.append("有力短句比例明显下降，检查是否被合并成平庸长句")
    return {"drift": drift, "notes": notes, "voice_preserved": not drift}


def _deduct(score: float, amount: float) -> float:
    return max(0.0, score - amount)


def deai50_score(text: str, voice_ref: dict | None = None) -> dict:
    """5 维 × 10 分 = 50 分。返回各维度得分、扣分依据、声线锚点与是否触发定向重写。"""
    import statistics as _st
    body = _deai_body(text)
    narr = _narration_only(body)
    han = max(_han(body), 1)
    per_k = han / 1000.0

    def hits(patterns, src):
        out = []
        for rx, label in patterns:
            m = rx.findall(src)
            if m:
                out.append({"rule": label, "count": len(m), "samples": sorted(set(m))[:3]})
        return out

    # 维度 1 词汇洁净度
    d1, d1_why = 10.0, []
    cliche = hits(ZH_AI_CLICHE_PATTERNS, body)
    cliche_n = sum(h["count"] for h in cliche)
    if cliche_n:
        d1 = _deduct(d1, min(6.0, cliche_n / max(per_k, 0.3) * 1.2))
        d1_why.append(f"中文 AI 套话/翻译腔 {cliche_n} 处")
    jargon = hits(ZH_JARGON_PATTERNS, narr)
    jargon_n = sum(h["count"] for h in jargon)
    if jargon_n:
        d1 = _deduct(d1, min(4.0, jargon_n * 1.0))
        d1_why.append(f"叙述中公文/互联网黑话 {jargon_n} 处")

    # 维度 2 句式节奏自然度
    d2, d2_why = 10.0, []
    lens = [_han(s) for s in _sentences(body)]
    std = _st.pstdev(lens) if len(lens) > 1 else 0.0
    if len(lens) >= 20 and std < 5.5:
        d2 = _deduct(d2, 2.0); d2_why.append(f"句长过于均匀（标准差 {std:.1f}）")
    # 节拍器节奏：只看叙述句（对白天然短促，不算），且要求连续 5 句长度几乎一致
    narr_lens = [_han(x) for x in _sentences(narr)]
    same_runs = 0
    run = 1
    for i in range(1, len(narr_lens)):
        if abs(narr_lens[i] - narr_lens[i - 1]) <= 1 and narr_lens[i] >= 4:
            run += 1
            if run == 5:
                same_runs += 1
        else:
            run = 1
    if same_runs >= 1 and same_runs / max(per_k, 0.3) >= 0.5:
        d2 = _deduct(d2, min(2.0, same_runs * 0.5)); d2_why.append(f"连续 5 句以上长度相近 {same_runs} 处（节拍器节奏）")
    # 句式开头复读：只看叙述句，比前两个汉字（「我」「她」单字起手多为正常人称声口）
    sents = _sentences(narr)
    opener_runs = 0
    run = 1
    for i in range(1, len(sents)):
        a = "".join(re.findall(r"[\u4e00-\u9fff]", sents[i - 1]))[:2]
        b = "".join(re.findall(r"[\u4e00-\u9fff]", sents[i]))[:2]
        if len(a) == 2 and a == b:
            run += 1
            if run == 3:
                opener_runs += 1
        else:
            run = 1
    if opener_runs >= 2:
        d2 = _deduct(d2, min(2.0, opener_runs * 0.7)); d2_why.append(f"连续 3 句同两字起手 {opener_runs} 处（句式开头复读）")
    dashes = len(re.findall(r"——|--", body))
    if dashes / max(per_k, 0.1) > 1.2:
        d2 = _deduct(d2, 1.5); d2_why.append(f"破折号偏密（{dashes} 处，{dashes / max(per_k, 0.1):.1f}/千字）")
    nb = len(NOT_BUT_RE.findall(body))
    if nb >= 2 or (nb and nb / max(per_k, 0.1) >= 0.8):
        d2 = _deduct(d2, min(2.0, nb * 0.8)); d2_why.append(f"「不是A，而是B」假对比 {nb} 处")
    tri = len(TRIAD_RE.findall(narr))
    if tri / max(per_k, 0.1) >= 3:
        d2 = _deduct(d2, 1.0); d2_why.append(f"三项并列偏密（{tri} 处）")
    de_chain = len(DE_CHAIN_RE.findall(narr))
    if de_chain / max(per_k, 0.1) >= 2:
        d2 = _deduct(d2, 1.0); d2_why.append(f"层叠「的」长定语 {de_chain} 处")

    # 维度 3 细节具象度
    d3, d3_why = 10.0, []
    fangfu = len(FANGFU_RE.findall(body))
    if fangfu / max(per_k, 0.1) >= 3:
        d3 = _deduct(d3, min(3.0, fangfu / max(per_k, 0.1) * 0.6)); d3_why.append(f"「仿佛/似乎/好像」偏密（{fangfu} 处）")
    abstract = len(ABSTRACT_NOUN_RE.findall(narr))
    concrete = len(CONCRETE_RE.findall(body))
    if han >= 300 and concrete / max(per_k, 0.1) < 4:
        d3 = _deduct(d3, 2.0); d3_why.append(f"具体数字/物件偏少（{concrete} 处，{concrete / max(per_k, 0.1):.1f}/千字）")
    if abstract >= 3 and abstract > concrete:
        d3 = _deduct(d3, 2.0); d3_why.append(f"抽象名词多于具体细节（抽象 {abstract} / 具体 {concrete}）")

    # 维度 4 情绪克制（展示而非告知）
    d4, d4_why = 10.0, []
    emo = EMOTION_LABEL_RE.findall(body)
    if emo:
        d4 = _deduct(d4, min(5.0, len(emo) / max(per_k, 0.3) * 1.5)); d4_why.append(f"情绪直接贴标签 {len(emo)} 处")
    tail_paras = [p.strip() for p in body.splitlines() if p.strip()][-3:]
    tail = "\n".join(tail_paras)
    summ = SUMMARY_ENDING_RE.findall(tail)
    if summ:
        d4 = _deduct(d4, 3.0); d4_why.append(f"结尾总结升华 {summ[:2]}")
    judge = len(re.findall(r"其实|毕竟|说到底|归根结底", narr))
    if judge / max(per_k, 0.1) >= 2:
        d4 = _deduct(d4, 1.5); d4_why.append(f"作者裁决词偏密（{judge} 处）")

    # 维度 5 声线保真度
    anchors = voice_anchors(text)
    d5, d5_why = 10.0, []
    voice_cmp = None
    if voice_ref is not None:
        voice_cmp = compare_voice(voice_ref, anchors)
        d5 = _deduct(d5, 3.5 * len(voice_cmp["drift"]))
        d5_why.extend(voice_cmp["drift"])
        if voice_cmp["notes"]:
            d5 = _deduct(d5, 0.5 * len(voice_cmp["notes"]))
            d5_why.extend(voice_cmp["notes"])
    else:
        if len(lens) >= 20 and std < 4.5:
            d5 = _deduct(d5, 1.5); d5_why.append("句长起伏过小，叙述体温偏平（无参照，仅提示）")
        d5_why.append("未提供改前稿/作者样本（--voice-ref），声线保真只能粗判；改写前后请带 --voice-ref 复测")

    dims = [
        ("词汇洁净度", d1, d1_why),
        ("句式节奏自然度", d2, d2_why),
        ("细节具象度", d3, d3_why),
        ("情绪克制（展示而非告知）", d4, d4_why),
        ("声线保真度", d5, d5_why),
    ]
    rows = [{"dimension": n, "score": round(s, 1), "max": 10, "reasons": w} for n, s, w in dims]
    total = round(sum(r["score"] for r in rows), 1)
    weak = [r["dimension"] for r in rows if r["score"] < DEAI50_PASS_DIM]
    passed = total >= DEAI50_PASS_TOTAL and not weak
    return {
        "total": total,
        "max": 50,
        "pass_line": f"总分 ≥ {DEAI50_PASS_TOTAL}/50 且每维 ≥ {DEAI50_PASS_DIM}/10",
        "passed": passed,
        "rewrite_required": not passed,
        "weak_dimensions": weak,
        "dimensions": rows,
        "cliche_hits": cliche,
        "jargon_hits": jargon,
        "voice_anchors": {k: v for k, v in anchors.items() if not k.startswith("_")},
        "voice_compare": voice_cmp,
        "rewrite_loop": (
            "过关：保留原稿，不为提分继续磨稿。" if passed else
            f"未过关：只针对弱项维度（{'、'.join(weak) or '总分'}）做最小定向改写，保留声线锚点与剧情事实；"
            f"改后带 --voice-ref <改前稿> 复测；最多 {DEAI50_MAX_ROUNDS} 轮，仍不过则停下交作者定夺。"
        ),
        "note": "分数是毛刺线索，不是判决；对白中的职业口语、作者有意的笔法请人工复核，不为分数磨平。",
    }


def print_deai50(rep: dict, title: str = "50 分去 AI 味评分卡") -> None:
    flag = "过关" if rep["passed"] else "未过关→定向重写"
    print(f"{title}：{rep['total']}/50 [{flag}]（过关线：{rep['pass_line']}）")
    for r in rep["dimensions"]:
        why = "；".join(r["reasons"]) or "-"
        print(f"  {r['dimension']}：{r['score']}/10 ｜ {why}")
    va = rep["voice_anchors"]
    print(f"  声线锚点：{va['person']} | 句长均值 {va['sentence_len_mean']} / 标准差 {va['sentence_len_std']}（P10 {va['sentence_len_p10']}–P90 {va['sentence_len_p90']}）| 对白占比 {va['dialogue_ratio']:.0%} | 语气词 {va['particle_per_1k']}/千字")
    print(f"  闭环：{rep['rewrite_loop']}")


def main() -> int:
    ap = argparse.ArgumentParser(description="短篇小说确定性脚本质检工具")
    ap.add_argument("file", help="待检稿件（.md 或 .txt）")
    ap.add_argument("--paywall-min", type=float, default=None, help="可选：中段/付费卡点下限百分比（如 35 或 42）")
    ap.add_argument("--paywall-max", type=float, default=None, help="可选：中段/付费卡点上限百分比（如 42 或 48）")
    ap.add_argument("--dedup-dir", type=str, default=None, help="可选：跨稿避重扫描目录")
    ap.add_argument("--terms", type=str, default="", help="可选：逗号分隔的待避重词（人名,地名,职业等）")
    ap.add_argument("--terms-file", type=str, default=None, help="可选：每行一个避重词的文件")
    ap.add_argument("--export-clean", type=str, default=None, help="可选：导出平台干净粘贴版文件路径")
    ap.add_argument("--strip-section-numbers", action="store_true", help="导出干净版时同步去除标题序号")
    ap.add_argument("--check-clean", action="store_true", help="检查输入文件自身是否存在 Markdown 残留")
    ap.add_argument("--json", action="store_true", help="以 JSON 格式输出完整报告")
    ap.add_argument("--voice-ref", default=None, help="可选：改前稿或作者样本，用于声线锚点对比（声线保真度）")
    ap.add_argument("--deai50-only", action="store_true", help="只输出 50 分去 AI 味评分卡（体检报告）")
    ap.add_argument("--title", default=None, help="可选：待检标题；检查是否超过 --max-title-len")
    ap.add_argument("--max-title-len", type=int, default=25, help="标题字符上限（含标点与数字），默认 25")
    args = ap.parse_args()

    src = Path(args.file)
    if not src.exists():
        print(f"错误：文件不存在 {src}", file=sys.stderr)
        return 2

    text = src.read_text(encoding="utf8")
    sections = split_sections(text)
    full_body = "\n".join(b for _, b in sections)
    counts = {
        "non_whitespace": count_non_whitespace(strip_markdown_comments(text)),
        "han": count_han(strip_markdown_comments(text)),
        "body_han": count_han(full_body),
        "note": "非空白字符数为平台编辑器常见口径；纯汉字数仅计汉字。两套数字须并列标注，不可互相替代。",
    }
    title_check = None
    if args.title is not None:
        title_check = check_title(args.title, max_len=args.max_title_len)
    voice_ref = None
    if args.voice_ref:
        vrf = Path(args.voice_ref)
        if not vrf.exists():
            print(f"错误：声线参照文件不存在 {vrf}", file=sys.stderr)
            return 2
        voice_ref = voice_anchors(vrf.read_text(encoding="utf8"))
    deai50 = deai50_score(text, voice_ref)

    report: dict[str, Any] = {
        "file": str(src),
        "counts": counts,
        "opening": check_opening(full_body),
        "deai_rhythm": check_deai_and_rhythm(text),
        "structure": check_structure(sections, args.paywall_min, args.paywall_max),
        "deai50": deai50,
    }
    if title_check is not None:
        report["title_check"] = title_check
    if voice_ref is not None:
        report["voice_ref_anchors"] = {k: v for k, v in voice_ref.items() if not k.startswith("_")}

    if args.check_clean:
        report["clean_check_issues"] = check_clean_text(text)

    if args.dedup_dir:
        terms = [t.strip() for t in re.split(r"[,，\s]+", args.terms) if t.strip()]
        if args.terms_file:
            tf = Path(args.terms_file)
            if tf.exists():
                terms.extend(
                    ln.strip() for ln in tf.read_text(encoding="utf8").splitlines()
                    if ln.strip() and not ln.strip().startswith("#")
                )
        terms = list(dict.fromkeys(terms))
        report["dedup"] = run_dedup(Path(args.dedup_dir), terms, exclude_file=src)

    if args.export_clean:
        cleaned = export_clean_text(text, strip_section_numbers=args.strip_section_numbers)
        out_path = Path(args.export_clean)
        out_path.write_text(cleaned, encoding="utf8")
        residual = check_clean_text(cleaned)
        report["export_clean"] = {
            "output_file": str(out_path),
            "han_count": count_han(cleaned),
            "residual_issues": residual,
            "clean_ok": len(residual) == 0,
        }

    if args.deai50_only and not args.json:
        print(f"=== 去 AI 味改前体检：{src.name} ===")
        print(
            f"非空白字符数（平台编辑器口径）：{counts['non_whitespace']} | "
            f"纯汉字数：{counts['han']}"
        )
        if title_check is not None:
            flag = "通过" if title_check["ok"] else "超限"
            print(
                f"标题长度：{title_check['length']}/{title_check['max_len']}（含标点与数字）[{flag}]"
            )
        print_deai50(deai50)
    elif args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        dr = report["deai_rhythm"]
        op = report["opening"]
        st = report["structure"]
        print(f"=== 短篇质检报告：{src.name} ===")
        print(
            f"非空白字符数（平台编辑器口径）：{counts['non_whitespace']} | "
            f"纯汉字数：{counts['han']}"
        )
        print(f"总汉字：{dr['total_han']} | 小节数：{st['section_count']} | 句数：{dr['sentence_count']}（均长 {dr['avg_sentence_han']} / 标准差 {dr['std_sentence_han']} / 碎句比 {dr['short_sentence_ratio']}）")
        if title_check is not None:
            flag = "通过" if title_check["ok"] else "超限"
            print(
                f"标题长度：{title_check['length']}/{title_check['max_len']}（含标点与数字）[{flag}]"
                + (f" 超 {title_check['over_by']} 字" if not title_check["ok"] else "")
            )
            if not title_check["ok"] and title_check.get("editor_hint"):
                print(f"  [标题拦截] 编辑器可能提示「{title_check['editor_hint']}」")
        print(f"开篇前300字：实测 {op['checked_han']} 字 | 对话 {op['dialogue_han']} 字 | 动作信号 {op['action_signal_hits']} 次 | 警告 {len(op['warnings'])}")
        for w in op["warnings"]:
            print(f"  [开篇预警] {w}")
        for h in op.get("hints", []):
            print(f"  [开篇提示] {h}")
        print(f"去AI味体检：阻塞 {dr['blocking_count']} | 建议 {dr['suggest_count']} | 破折号 {dr['dash_count']}（{dr['dash_per_1k_han']}/千字） | 裁决词 {sum(h['count'] for h in dr['judgment_hits'])}")
        for h in dr["blocking_hits"]:
            print(f"  [阻塞] {h['rule']}: {h['count']} 次 {h['samples']}")
        for h in dr["suggest_hits"]:
            print(f"  [建议] {h['rule']}: {h['count']} 次 ({h['per_1k_han']}/千字) {h['samples']}")
        for h in dr["judgment_hits"]:
            print(f"  [裁决词] {h['rule']}: {h['count']} 次 {h['samples']}")
        for w in dr["warnings"] + st["warnings"]:
            print(f"  [预警] {w}")
        for h in st.get("hints", []):
            print(f"  [结尾提示] {h}")
        if st["paywall_candidates"]:
            print("中段/付费卡点候选：", ", ".join(f"第{c['index']}节({c['title']} {c['cum_pct']}%)" for c in st["paywall_candidates"]))
        if "dedup" in report:
            dd = report["dedup"]
            print(f"跨稿避重：扫描 {dd['scanned_files']} 文件，检查 {dd['terms_checked']} 词，命中 {dd['total_hits']} 处（{'0 命中通过' if dd['zero_collision'] else '存在撞词'}）")
            for k, v in dd["hits"].items():
                print(f"  [撞词] {k}: {v[0]['file']}:{v[0]['line']} -> {v[0]['excerpt']}")
        print_deai50(deai50)
        if "export_clean" in report:
            ec = report["export_clean"]
            print(f"干净粘贴版：{ec['output_file']}（{ec['han_count']} 汉字，残留 {len(ec['residual_issues'])} 处）")
        if "clean_check_issues" in report:
            print(f"原稿 Markdown 残留检查：{len(report['clean_check_issues'])} 类")
    if title_check is not None and not title_check["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())