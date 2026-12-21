#!/usr/bin/env python3
"""short_story_qa.py 自测（纯 Python 3 标准库）。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "short_story_qa.py"
sys.path.insert(0, str(SCRIPT.parent))

import short_story_qa as qa  # noqa: E402


SAMPLE = """# 试稿

他把验收单拍在桌上。奖金扣了三千八。

「末位名单在这儿。」她说。

第二天交接截止。
"""


def run_cli(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        check=False,
    )


class CountAndTitleTests(unittest.TestCase):
    def test_non_whitespace_counts_punctuation_and_digits(self) -> None:
        text = "扣了 3800 元。\n"
        self.assertEqual(qa.count_han(text), 3)
        self.assertEqual(qa.count_non_whitespace(text), 8)

    def test_title_len_includes_punctuation_and_digits(self) -> None:
        title = "扣了3800，我走了"
        self.assertEqual(qa.title_char_len(title), 10)
        ok = qa.check_title("一二三四五六七八九十一二三四五六七八九十一二三四五", max_len=25)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["length"], 25)
        over = qa.check_title("一二三四五六七八九十一二三四五六七八九十一二三四五六", max_len=25)
        self.assertFalse(over["ok"])
        self.assertEqual(over["length"], 26)
        self.assertEqual(over["over_by"], 1)

    def test_custom_max_title_len(self) -> None:
        result = qa.check_title("短标题", max_len=2)
        self.assertFalse(result["ok"])
        self.assertEqual(result["max_len"], 2)


class OpeningHintTests(unittest.TestCase):
    def test_opening_requires_conflict_and_action(self) -> None:
        weak = qa.check_opening("那年夏天天气很好，大家都觉得日子还过得去。")
        self.assertTrue(any("具体冲突/数字" in w for w in weak["warnings"]))
        strong = qa.check_opening("他把验收单拍在桌上。奖金扣了三千八。「末位名单在这儿。」")
        self.assertTrue(strong["has_conflict_or_number"])
        self.assertTrue(strong["has_action_or_dialogue"])
        self.assertFalse(any("具体冲突/数字" in w for w in strong["warnings"]))

    def test_short_paragraph_is_hint_not_blocking_field(self) -> None:
        body = "\n".join(["他推门。", "她抬头。", "灯灭了。", "风停了。", "表停了。", "人走了。"])
        result = qa.check_opening(body)
        self.assertTrue(result["hints"])
        self.assertIn("不作 blocking", result["hints"][0])

    def test_opening_flashback_is_hint_not_blocking(self) -> None:
        result = qa.check_opening("他把辞呈拍在桌上。事情要从三个月前说起。奖金扣了三千八。")
        self.assertTrue(result["flashback_signal_hits"])
        self.assertTrue(any("长倒叙" in h and "不作 blocking" in h for h in result["hints"]))

    def test_opening_without_flashback_has_no_flashback_hint(self) -> None:
        result = qa.check_opening("他把验收单拍在桌上。奖金扣了三千八。「末位名单在这儿。」")
        self.assertFalse(result["flashback_signal_hits"])
        self.assertFalse(any("长倒叙" in h for h in result["hints"]))


class EndingHintTests(unittest.TestCase):
    def test_ending_slogan_is_hint_not_blocking_field(self) -> None:
        sections = [("尾", "她把工牌放回抽屉。\n\n从此以后，我永远只属于我自己。")]
        result = qa.check_structure(sections, None, None)
        self.assertTrue(result["ending_slogan_hits"])
        self.assertTrue(result["hints"])
        self.assertIn("不作 blocking", result["hints"][0])

    def test_plain_ending_has_no_slogan_hint(self) -> None:
        sections = [("尾", "第二天交接截止。")]
        result = qa.check_structure(sections, None, None)
        self.assertFalse(result["ending_slogan_hits"])
        self.assertFalse(result["hints"])


class CliCompatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.story = self.dir / "story.md"
        self.story.write_text(SAMPLE, encoding="utf8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_help_keeps_legacy_flags_and_adds_title_flags(self) -> None:
        proc = run_cli(["--help"])
        self.assertEqual(proc.returncode, 0)
        for flag in (
            "--paywall-min",
            "--paywall-max",
            "--dedup-dir",
            "--terms",
            "--export-clean",
            "--json",
            "--voice-ref",
            "--deai50-only",
            "--title",
            "--max-title-len",
        ):
            self.assertIn(flag, proc.stdout)

    def test_default_run_prints_dual_counts_and_exits_zero(self) -> None:
        proc = run_cli([str(self.story)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("非空白字符数（平台编辑器口径）", proc.stdout)
        self.assertIn("纯汉字数", proc.stdout)
        self.assertIn("总汉字：", proc.stdout)

    def test_json_includes_counts_and_legacy_keys(self) -> None:
        proc = run_cli([str(self.story), "--json"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        for key in ("opening", "deai_rhythm", "structure", "deai50", "counts"):
            self.assertIn(key, report)
        self.assertGreater(report["counts"]["non_whitespace"], report["counts"]["han"])
        self.assertNotIn("title_check", report)

    def test_title_within_limit_passes(self) -> None:
        title = "一二三四五六七八九十一二三四五六七八九十一二三四五"
        self.assertEqual(len(title), 25)
        proc = run_cli([str(self.story), "--title", title, "--json"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["title_check"]["ok"])
        self.assertEqual(report["title_check"]["length"], 25)

    def test_title_over_limit_fails(self) -> None:
        title = "一二三四五六七八九十一二三四五六七八九十一二三四五六"
        self.assertEqual(len(title), 26)
        proc = run_cli([str(self.story), "--title", title])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("超限", proc.stdout)
        self.assertIn("请输入25字以内的短故事名称", proc.stdout)

    def test_max_title_len_override(self) -> None:
        proc = run_cli([str(self.story), "--title", "四个字啊", "--max-title-len", "3"])
        self.assertEqual(proc.returncode, 1)
        proc_ok = run_cli([str(self.story), "--title", "四个字啊", "--max-title-len", "4"])
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)

    def test_legacy_deai50_and_paywall_flags_still_work(self) -> None:
        proc = run_cli([str(self.story), "--deai50-only"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("非空白字符数（平台编辑器口径）", proc.stdout)
        proc2 = run_cli([str(self.story), "--paywall-min", "40", "--paywall-max", "42"])
        self.assertEqual(proc2.returncode, 0, proc2.stderr)

    def test_missing_file_still_returns_2(self) -> None:
        proc = run_cli([str(self.dir / "missing.md")])
        self.assertEqual(proc.returncode, 2)

    def test_flashback_and_slogan_hints_keep_exit_zero(self) -> None:
        story = self.dir / "hint.md"
        story.write_text(
            "# 试稿\n\n他把辞呈拍在桌上。事情要从三个月前说起。奖金扣了三千八。\n\n"
            "她把工牌放回抽屉。\n\n从此以后，我永远只属于我自己。\n",
            encoding="utf8",
        )
        proc = run_cli([str(story)])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("长倒叙", proc.stdout)
        self.assertIn("永远只属于我自己", proc.stdout)
        self.assertIn("不作 blocking", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
