# -*- coding: utf-8 -*-
"""tests/test_code_ownership.py —— 每个代码文件都有主讲+互审

AI 辅助说明: 见 README「诚信声明」。
"""

from __future__ import annotations

from tools.check_code_ownership import check


def test_every_code_file_has_owner_and_reviewer() -> None:
    result = check()
    assert result["missing"] == [], f"未分配: {result['missing']}"
    assert result["stale"] == [], f"残留条目: {result['stale']}"
    assert result["invalid"] == [], f"角色无效: {result['invalid']}"
