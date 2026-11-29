from typing import Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, Column, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship, SQLModel


class Category(SQLModel, table=True):
    __tablename__ = "categories"  # type: ignore[override]

    code: str = Field(default=None, primary_key=True, min_length=1)


class Virtue(SQLModel, table=True):
    __tablename__ = "virtues"  # type: ignore[override]

    name: str = Field(default=None, primary_key=True, min_length=1)
    description: str = Field(min_length=1)
    category: str = Field(foreign_key="categories.code", ondelete="CASCADE")
    level: str = Field(
        sa_column_args=[CheckConstraint("level IN ('Minor', 'Major', 'Free')")],
    )
    tainted: bool | None = Field(default=False)
    embedding: list[float] | None = Field(default=None, sa_type=Vector(384))
    display_template: str | None = Field(default=None)
    conflicts_with: list["VirtueConflict"] = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": "Virtue.name == VirtueConflict.virtue",
        }
    )
    requires_one_of: list["VirtueRequirement"] = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": "Virtue.name == VirtueRequirement.virtue",
        }
    )


class VirtueConflict(SQLModel, table=True):
    __tablename__ = "virtue_conflicts"  # type: ignore[override]

    virtue: str = Field(
        foreign_key="virtues.name", ondelete="CASCADE", primary_key=True
    )
    conflicts_with: str = Field(
        foreign_key="virtues.name", ondelete="CASCADE", primary_key=True
    )


class VirtueRequirement(SQLModel, table=True):
    __tablename__ = "virtue_requirements"  # type: ignore[override]

    virtue: str = Field(
        foreign_key="virtues.name", ondelete="CASCADE", primary_key=True
    )
    requires: str = Field(
        foreign_key="virtues.name", ondelete="CASCADE", primary_key=True
    )


class CharacterXVirtue(SQLModel, table=True):
    __tablename__ = "character_x_virtue"  # type: ignore[override]
    __table_args__ = (UniqueConstraint("character_id", "virtue"),)

    id: int = Field(default=None, primary_key=True)
    character_id: UUID = Field(
        default=None,
        foreign_key="character.id",
        ondelete="CASCADE",
    )
    virtue: str = Field(foreign_key="virtues.name", ondelete="CASCADE")
    parameters: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))


class Flaw(SQLModel, table=True):
    __tablename__ = "flaws"  # type: ignore[override]

    name: str = Field(default=None, primary_key=True, min_length=1)
    description: str = Field(min_length=1)
    category: str = Field(foreign_key="categories.code", ondelete="CASCADE")
    level: str = Field(
        sa_column_args=[CheckConstraint("level IN ('Minor', 'Major')")],
    )
    embedding: list[float] | None = Field(default=None, sa_type=Vector(384))
    display_template: str | None = Field(default=None)

class CharacterXFlaw(SQLModel, table=True):
    __tablename__ = "character_x_flaw"  # type: ignore[override]
    __table_args__ = (UniqueConstraint("character_id", "flaw"),)

    id: int = Field(default=None, primary_key=True)
    character_id: UUID = Field(
        default=None,
        foreign_key="character.id",
        ondelete="CASCADE",
    )
    flaw: str = Field(foreign_key="flaws.name", ondelete="CASCADE")
    parameters: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))


class AbilityType(SQLModel, table=True):
    __tablename__ = "ability_types"  # type: ignore[override]

    code: str = Field(default=None, primary_key=True, min_length=1)


class Ability(SQLModel, table=True):
    __tablename__ = "abilities"  # type: ignore[override]

    name: str = Field(default=None, primary_key=True, min_length=1)
    description: str = Field(min_length=1)
    type: str | None = Field(foreign_key="ability_types.code", ondelete="CASCADE")
    specialties: str | None = Field(default=None)
    embedding: list[float] | None = Field(default=None, sa_type=Vector(384))
    display_template: str | None = Field(default=None)


class CharacterXAbility(SQLModel, table=True):
    __tablename__ = "character_x_ability"  # type: ignore[override]
    __table_args__ = (UniqueConstraint("character_id", "ability"),)

    id: int = Field(default=None, primary_key=True)
    character_id: UUID = Field(
        default=None,
        foreign_key="character.id",
        ondelete="CASCADE",
    )
    ability: str = Field(foreign_key="abilities.name", ondelete="CASCADE")
    speciality: str | None = Field(default=None)
    exp: int | None = Field(default=None)
    score: int | None = Field(default=None)
    parameters: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))


class Characteristics(SQLModel, table=True):
    __tablename__ = "characteristics"  # type: ignore[override]

    character_id: UUID = Field(
        default=None,
        foreign_key="character.id",
        ondelete="CASCADE",
        primary_key=True,
    )
    intelligence: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    perception: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    strength: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    stamina: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    presence: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    communication: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    dexterity: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    quickness: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
