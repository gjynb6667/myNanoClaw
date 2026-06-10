from __future__ import annotations

import os
from typing import Any

import yaml


class SkillsLoader:
    def __init__(self, skills_dir: str = "skills") -> None:
        self.skills_dir = skills_dir

    def _parse_frontmatter(self, content: str) -> tuple[dict, str]:
        if not content.startswith("---\n"):
            return {}, content

        end = content.find("\n---", 4)
        if end == -1:
            return {}, content

        yaml_text = content[4:end]
        body_start = end + len("\n---")
        if body_start < len(content) and content[body_start : body_start + 1] == "\n":
            body_start += 1

        try:
            metadata = yaml.safe_load(yaml_text) or {}
            if not isinstance(metadata, dict):
                metadata = {}
        except Exception:
            metadata = {}

        return metadata, content[body_start:]

    def list_skills(self) -> list[dict]:
        base = os.path.abspath(self.skills_dir)
        if not os.path.isdir(base):
            return []

        skills: list[dict[str, Any]] = []
        for entry in sorted(os.listdir(base)):
            skill_dir = os.path.join(base, entry)
            if not os.path.isdir(skill_dir):
                continue

            skill_md = os.path.join(skill_dir, "SKILL.md")
            if not os.path.isfile(skill_md):
                continue

            try:
                with open(skill_md, "r", encoding="utf-8") as f:
                    raw = f.read()
            except Exception:
                continue

            meta, _ = self._parse_frontmatter(raw)
            name = meta.get("name") if isinstance(meta, dict) else None
            description = meta.get("description") if isinstance(meta, dict) else None

            skills.append(
                {
                    "name": name if isinstance(name, str) and name.strip() else entry,
                    "description": description if isinstance(description, str) else "",
                    "path": os.path.relpath(skill_dir, start=os.getcwd()).replace("\\", "/"),
                }
            )

        return skills

    def build_skills_summary(self) -> str:
        skills = self.list_skills()
        if not skills:
            return ""

        lines = [
            "你有以下技能可用。当你需要使用某项技能时，",
            "请先用 read_file 工具读取对应的 SKILL.md 文件获取详细指南。",
            "",
            "可用技能：",
        ]

        for s in skills:
            name = s.get("name") or ""
            description = s.get("description") or ""
            path = s.get("path") or ""
            lines.append(f"- {name} ({path}/SKILL.md)：{description}")

        return "\n".join(lines).strip()

    def load_skill(self, name: str) -> str | None:
        if not isinstance(name, str) or not name.strip():
            return None

        base = os.path.abspath(self.skills_dir)
        skill_md = os.path.join(base, name, "SKILL.md")
        if not os.path.isfile(skill_md):
            return None

        try:
            with open(skill_md, "r", encoding="utf-8") as f:
                raw = f.read()
        except Exception:
            return None

        _, body = self._parse_frontmatter(raw)
        return body.strip()

