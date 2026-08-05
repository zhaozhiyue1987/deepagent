"""Skill manager for managing agent skills."""

import json
import os
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class SkillConfig(BaseModel):
    """Skill configuration model."""
    skill_id: str = Field(description="Unique skill identifier")
    name: str = Field(description="Skill name (lowercase, hyphens only)")
    description: str = Field(description="What the skill does")
    path: str = Field(description="Path to SKILL.md file")
    allowed_tools: list[str] = Field(default_factory=list, description="Recommended tools")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class SkillManager:
    """Manages agent skills with JSON file persistence."""

    def __init__(self, storage_path: str = "data/skills.json"):
        """Initialize skill manager.

        Args:
            storage_path: Path to JSON file for skill storage
        """
        self.storage_path = storage_path
        self.skills: dict[str, SkillConfig] = {}
        self._load_skills()

    def _load_skills(self) -> None:
        """Load skills from storage."""
        if os.path.exists(self.storage_path):
            with open(self.storage_path, "r", encoding="utf-8") as f:
                skills_data = json.load(f)
                for skill_data in skills_data:
                    skill = SkillConfig(**skill_data)
                    self.skills[skill.skill_id] = skill

    def _save_skills(self) -> None:
        """Save skills to storage."""
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(
                [skill.model_dump(mode="json") for skill in self.skills.values()],
                f,
                indent=2,
                ensure_ascii=False,
            )

    def create_skill(
        self,
        name: str,
        description: str,
        path: str,
        allowed_tools: list[str] = None,
        metadata: dict = None,
    ) -> SkillConfig:
        """Create a new skill.

        Args:
            name: Skill name
            description: Skill description
            path: Path to SKILL.md file
            allowed_tools: Recommended tools
            metadata: Additional metadata

        Returns:
            Created skill configuration
        """
        skill_id = f"skill_{len(self.skills) + 1:03d}"
        while skill_id in self.skills:
            skill_id = f"skill_{int(skill_id.split('_')[1]) + 1:03d}"

        skill = SkillConfig(
            skill_id=skill_id,
            name=name,
            description=description,
            path=path,
            allowed_tools=allowed_tools or [],
            metadata=metadata or {},
        )
        
        self.skills[skill_id] = skill
        self._save_skills()
        
        return skill

    def get_skill(self, skill_id: str) -> Optional[SkillConfig]:
        """Get skill by ID.

        Args:
            skill_id: Skill ID

        Returns:
            Skill configuration or None
        """
        return self.skills.get(skill_id)

    def list_skills(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[SkillConfig]:
        """List skills with pagination.

        Args:
            limit: Maximum number of skills to return
            offset: Number of skills to skip

        Returns:
            List of skill configurations
        """
        skills_list = list(self.skills.values())
        return skills_list[offset:offset + limit]

    def update_skill(
        self,
        skill_id: str,
        **kwargs,
    ) -> Optional[SkillConfig]:
        """Update skill.

        Args:
            skill_id: Skill ID
            **kwargs: Fields to update

        Returns:
            Updated skill or None if not found
        """
        if skill_id not in self.skills:
            return None
        
        skill = self.skills[skill_id]
        
        for key, value in kwargs.items():
            if hasattr(skill, key):
                setattr(skill, key, value)
        
        skill.updated_at = datetime.now()
        self._save_skills()
        
        return skill

    def delete_skill(self, skill_id: str) -> bool:
        """Delete skill.

        Args:
            skill_id: Skill ID

        Returns:
            True if deleted, False if not found
        """
        if skill_id not in self.skills:
            return False
        
        del self.skills[skill_id]
        self._save_skills()
        
        return True
