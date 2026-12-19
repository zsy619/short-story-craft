#!/usr/bin/env python3
"""短篇小说确定性脚本质检工具（纯 Python 3 标准库，只读检测，可选导出干净粘贴版）。

功能：
1. 开篇前 300 字张力与钩子信号检测（信息墙/清嗓子预警、对话与动作信号）
2. 中文去 AI 味与节奏量化检测（高频 AI 滑词、上帝腔、破折号密度、裁决词、重复退化、句长节奏）
3. 分节结构与双层反转/中段转折区校验（支持可选付费卡点区间参考）
4. 跨稿人名/地名/职业避重检索（扫描既有作品目录，输出 0 命中或逐条命中上下文）
5. 平台干净粘贴版导出与校验（剥离 Markdown 标记、统一换行、0 残留校验）

原则：检测器是毛刺探测器，不是裁判；有力短句不为检测器牺牲。

用法示例：
  python3 scripts/short_story_qa.py 稿件.md
  python3 scripts/short_story_qa.py 稿件.md --paywall-min 40 --paywall-max 48
  python3 scripts/short_story_qa.py 稿件.md --dedup-dir /workspace/stories --terms "乔知宁,槐州市,质检员"
  python3 scripts/short_story_qa.py 稿件.md --export-clean 稿件_干净粘贴版.txt --strip-section-numbers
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

ACTION_SIGNALS = re.compile(
    r"[推拉抓捏拍摔撕砸翻掏递塞按敲盯抬低转走跑冲停坐站跪笑哭喊问说看听闻摸]"
)


def strip_markdown_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def count_han(text: str) -> int:
    return len(HAN_RE.findall(text))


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
    warnings = []
    if len(long_paras) >= 1 and quote_han == 0 and action_hits < 4:
        warnings.append("前300字存在长说明段且缺少动作/对白，疑似「信息墙/清嗓子开局」")
    if action_hits < 3 and quote_han < 10:
        warnings.append("前300字动作与对话信号偏弱，建议前移核心冲突或承压动作")
    return {
        "checked_han": han_seen,
        "paragraph_count": len(paras),
        "dialogue_han": quote_han,
        "action_signal_hits": action_hits,
        "long_info_wall_paras": len(long_paras),
        "warnings": warnings,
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
    if sections:
        last_body = sections[-1][1]
        tail_paras = [p.strip() for p in last_body.splitlines() if p.strip()][-3:]
        tail_text = "\n".join(tail_paras)
        for m in ENDING_PREACH_RE.finditer(tail_text):
            ending_preach.append(m.group(0))

    warnings = []
    if paywall_min is not None and paywall_max is not None and len(sections) > 1:
        if not paywall_candidates:
            warnings.append(
                f"未找到累计字数落在 {paywall_min}%–{paywall_max}% 区间的小节末点，请检查付费/中段卡点落位"
            )
    if ending_preach:
        warnings.append(f"末段命中说教/总结腔：{ending_preach}（建议删去题旨解说，停在余味处）")

    return {
        "section_count": len(sections),
        "total_han": total_han,
        "sections": sec_rows,
        "paywall_candidates": paywall_candidates,
        "ending_preach_hits": ending_preach,
        "warnings": warnings,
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
    args = ap.parse_args()

    src = Path(args.file)
    if not src.exists():
        print(f"错误：文件不存在 {src}", file=sys.stderr)
        return 2

    text = src.read_text(encoding="utf8")
    sections = split_sections(text)
    full_body = "\n".join(b for _, b in sections)

    report: dict[str, Any] = {
        "file": str(src),
        "opening": check_opening(full_body),
        "deai_rhythm": check_deai_and_rhythm(text),
        "structure": check_structure(sections, args.paywall_min, args.paywall_max),
    }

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

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        dr = report["deai_rhythm"]
        op = report["opening"]
        st = report["structure"]
        print(f"=== 短篇质检报告：{src.name} ===")
        print(f"总汉字：{dr['total_han']} | 小节数：{st['section_count']} | 句数：{dr['sentence_count']}（均长 {dr['avg_sentence_han']} / 标准差 {dr['std_sentence_han']} / 碎句比 {dr['short_sentence_ratio']}）")
        print(f"开篇前300字：实测 {op['checked_han']} 字 | 对话 {op['dialogue_han']} 字 | 动作信号 {op['action_signal_hits']} 次 | 警告 {len(op['warnings'])}")
        for w in op["warnings"]:
            print(f"  [开篇预警] {w}")
        print(f"去AI味体检：阻塞 {dr['blocking_count']} | 建议 {dr['suggest_count']} | 破折号 {dr['dash_count']}（{dr['dash_per_1k_han']}/千字） | 裁决词 {sum(h['count'] for h in dr['judgment_hits'])}")
        for h in dr["blocking_hits"]:
            print(f"  [阻塞] {h['rule']}: {h['count']} 次 {h['samples']}")
        for h in dr["suggest_hits"]:
            print(f"  [建议] {h['rule']}: {h['count']} 次 ({h['per_1k_han']}/千字) {h['samples']}")
        for h in dr["judgment_hits"]:
            print(f"  [裁决词] {h['rule']}: {h['count']} 次 {h['samples']}")
        for w in dr["warnings"] + st["warnings"]:
            print(f"  [预警] {w}")
        if st["paywall_candidates"]:
            print("中段/付费卡点候选：", ", ".join(f"第{c['index']}节({c['title']} {c['cum_pct']}%)" for c in st["paywall_candidates"]))
        if "dedup" in report:
            dd = report["dedup"]
            print(f"跨稿避重：扫描 {dd['scanned_files']} 文件，检查 {dd['terms_checked']} 词，命中 {dd['total_hits']} 处（{'0 命中通过' if dd['zero_collision'] else '存在撞词'}）")
            for k, v in dd["hits"].items():
                print(f"  [撞词] {k}: {v[0]['file']}:{v[0]['line']} -> {v[0]['excerpt']}")
        if "export_clean" in report:
            ec = report["export_clean"]
            print(f"干净粘贴版：{ec['output_file']}（{ec['han_count']} 汉字，残留 {len(ec['residual_issues'])} 处）")
        if "clean_check_issues" in report:
            print(f"原稿 Markdown 残留检查：{len(report['clean_check_issues'])} 类")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
