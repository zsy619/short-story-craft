#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Context Compiler —— 按写作阶段输出最小必需上下文清单与字符数（只读，只用 Python 标准库）。

用法:
  python3 compile_context.py --stage ideation|outline_ir|draft_beat|lint_repair|platform_compile|export [--list] [--summary]
  python3 compile_context.py --all [--json] [--bundle 输出目录] [--summary]

路由表: references/stage-context-map.json（人读版 references/stage-context-map.md）。
条目写法:
  "SKILL.md"                         整个文件
  "SKILL.md#小节标题前缀"             只取该 Markdown 小节（到下一个同级或更高级标题为止）
  "references/*.md"                  目录下匹配文件
技能根目录 = 本脚本所在 scripts/ 的上一级，因此技能包单独下载后即可使用，不依赖外部绝对路径。
字符数 = Unicode 字符数（含空白）。全量基线 = 包内全部 .md（不含 README.md / CHANGELOG.md 等人读文档与 notes/）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAP = ROOT / "references" / "stage-context-map.json"
STAGES = ["ideation", "outline_ir", "draft_beat", "lint_repair", "platform_compile", "export"]
HUMAN_ONLY = {"README.md", "CHANGELOG.md"}


def extract_section(text, heading_prefix):
    lines = text.splitlines()
    start, level = None, None
    for i, l in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", l)
        if m and start is None and m.group(2).strip().startswith(heading_prefix):
            start, level = i, len(m.group(1))
            continue
        if m and start is not None and len(m.group(1)) <= level:
            return "\n".join(lines[start:i])
    if start is None:
        return None
    return "\n".join(lines[start:])


def resolve(entry):
    path_part, _, sec = entry.partition("#")
    out = []
    paths = sorted(ROOT.glob(path_part)) if any(ch in path_part for ch in "*?[") else [ROOT / path_part]
    for p in paths:
        if not p.is_file():
            out.append((path_part + (("#" + sec) if sec else ""), None))
            continue
        text = p.read_text(encoding="utf-8")
        rel = str(p.relative_to(ROOT))
        if sec:
            sub = extract_section(text, sec)
            if sub is None:
                out.append((rel + "#" + sec, None))
                continue
            out.append((rel + "#" + sec, sub))
        else:
            out.append((rel, text))
    return out


def full_baseline():
    files = []
    for p in sorted(ROOT.rglob("*.md")):
        rel = p.relative_to(ROOT)
        if p.name in HUMAN_ONLY or "notes" in rel.parts:
            continue
        files.append(p)
    return files, sum(len(p.read_text(encoding="utf-8")) for p in files)


def stage_report(stage, cfg):
    entries = cfg["stages"][stage]
    items, missing, seen = [], [], set()
    total = 0
    for e in entries:
        for rel, text in resolve(e):
            if text is None:
                missing.append(rel)
                continue
            if rel in seen:
                continue
            seen.add(rel)
            items.append({"entry": rel, "chars": len(text)})
            total += len(text)
    return {"stage": stage, "items": items, "chars": total, "missing": missing}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=STAGES)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="只列清单")
    ap.add_argument("--summary", action="store_true", help="只打印阶段汇总，不列文件")
    ap.add_argument("--bundle", help="把该阶段上下文拼成一个文件写入此目录（不改技能文件）")
    a = ap.parse_args()
    if not MAP.exists():
        print(f"缺少路由表 {MAP}")
        return 2
    cfg = json.loads(MAP.read_text(encoding="utf-8"))
    base_files, base_chars = full_baseline()
    stages = STAGES if a.all or not a.stage else [a.stage]
    reports = []
    for s in stages:
        r = stage_report(s, cfg)
        r["baseline_chars"] = base_chars
        r["ratio_vs_baseline"] = round(r["chars"] / base_chars, 4) if base_chars else None
        r["reduction_pct"] = round((1 - r["chars"] / base_chars) * 100, 1) if base_chars else None
        reports.append(r)
        if a.bundle:
            out = Path(a.bundle)
            out.mkdir(parents=True, exist_ok=True)
            parts = []
            for it in r["items"]:
                rel = it["entry"]
                p, _, sec = rel.partition("#")
                text = (ROOT / p).read_text(encoding="utf-8")
                if sec:
                    text = extract_section(text, sec) or ""
                parts.append(f"<!-- {rel} -->\n{text}")
            (out / f"{s}.md").write_text("\n\n".join(parts), encoding="utf-8")
    result = {"skill": cfg.get("skill"), "baseline_files": len(base_files), "baseline_chars": base_chars, "stages": reports}
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{cfg.get('skill')} 全量基线：{len(base_files)} 个 .md，{base_chars} 字符")
        for r in reports:
            print(f"[{r['stage']}] {r['chars']} 字符，占全量 {r['ratio_vs_baseline']*100:.1f}%，下降 {r['reduction_pct']}%")
            if not a.summary:
                for it in r["items"]:
                    print(f"    - {it['entry']}  ({it['chars']})")
            for m in r["missing"]:
                print(f"    ! 缺失 {m}")
    return 1 if any(r["missing"] for r in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
