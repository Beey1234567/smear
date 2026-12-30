#!/usr/bin/env python3
"""Refresh the built-in skill after editing .agents/skills/smear/SKILL.md."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
source = ROOT / ".agents/skills/smear/SKILL.md"
text = source.read_text(encoding="utf-8")
literal = json.dumps(text, ensure_ascii=False).replace("$", r"\$")
(ROOT / "dropin/skill.blood").write_text(
    "/// Generated from .agents/skills/smear/SKILL.md by dropin/tools/embed_skill.py.\n"
    "namespace dropin\n\n"
    f"pub const AGENT_SKILL: str = {literal}\n", encoding="utf-8"
)
