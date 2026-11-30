from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Generic, TypeVar
from uuid import UUID

from sqlmodel import Session, SQLModel, select

from charservice.modules.arsmagica.models import (
    Ability,
    Characteristics,
    CharacterXAbility,
    CharacterXFlaw,
    CharacterXVirtue,
    Flaw,
    Virtue,
)
from charservice.services.query import BaseQuery, build_query_statement

TraitT = TypeVar("TraitT", bound=SQLModel)


@dataclass(slots=True)
class VirtueQuery(BaseQuery):
    """Query parameters for retrieving Virtue objects."""


@dataclass(slots=True)
class FlawQuery(BaseQuery):
    """Query parameters for retrieving Flaw objects."""


class CharacterTraitService(Generic[TraitT]):
    model: type[TraitT]
    association_model: type[SQLModel]
    name_field: str
    character_id_field: str
    association_field: str
    trait_name: str

    @classmethod
    def get_traits(
        cls, session: Session, query: BaseQuery | None = None
    ) -> Sequence[Any]:
        if query is None:
            query = BaseQuery()
        stmt = build_query_statement(
            cls.model,
            fields=query.fields,
            sort=query.sort,
            name=query.name,
            q=query.q,
            mode=query.mode,
            limit=query.limit,
        )
        return session.exec(stmt).all()

    @classmethod
    def get_trait_by_name(cls, session: Session, name: str) -> TraitT | None:
        stmt = select(cls.model).where(getattr(cls.model, cls.name_field) == name)
        return session.exec(stmt).one_or_none()

    @classmethod
    def get_traits_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[str]:
        stmt = select(getattr(cls.association_model, cls.association_field)).where(
            getattr(cls.association_model, cls.character_id_field) == character_id
        )
        return session.exec(stmt).all()

    @classmethod
    def get_trait_associations_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[SQLModel]:
        stmt = select(cls.association_model).where(
            getattr(cls.association_model, cls.character_id_field) == character_id
        )
        return session.exec(stmt).all()

    @classmethod
    def get_display_traits_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[dict[str, Any]]:
        association_trait = getattr(cls.association_model, cls.association_field)
        association_character_id = getattr(
            cls.association_model, cls.character_id_field
        )
        stmt = (
            select(cls.association_model, cls.model.display_template)
            .join(cls.model, association_trait == getattr(cls.model, cls.name_field))
            .where(association_character_id == character_id)
        )
        results = session.exec(stmt).all()

        ability_ids = set()
        for association, _ in results:
            ability_id = (association.parameters or {}).get("character_ability_id")
            if isinstance(ability_id, int) and not isinstance(ability_id, bool):
                ability_ids.add(ability_id)

        ability_display_values: dict[int, str | None] = {}
        if ability_ids:
            ability_stmt = (
                select(CharacterXAbility, Ability.display_template)
                .join(Ability, CharacterXAbility.ability == Ability.name)
                .where(
                    CharacterXAbility.character_id == character_id,
                    CharacterXAbility.id.in_(ability_ids),
                )
            )
            ability_display_values = {
                association.id: CharacterTraitService._format_template(
                    display_template, association.parameters or {}
                )
                for association, display_template in session.exec(ability_stmt).all()
            }

        return [
            {
                "name": getattr(association, cls.association_field),
                "display_value": cls._format_display_value(
                    display_template,
                    association.parameters or {},
                    ability_display_values,
                ),
            }
            for association, display_template in results
        ]

    @staticmethod
    def _format_display_value(
        display_template: str | None,
        parameters: dict[str, Any],
        ability_display_values: dict[int, str | None] | None = None,
    ) -> str | None:
        if display_template is None:
            return None

        formatting_parameters = parameters.copy()
        ability_id = formatting_parameters.get("character_ability_id")
        if ability_id is not None:
            if (
                not isinstance(ability_id, int)
                or isinstance(ability_id, bool)
                or ability_display_values is None
            ):
                return None
            ability_display_value = ability_display_values.get(ability_id)
            if ability_display_value is None:
                return None
            formatting_parameters["ability"] = ability_display_value

        return CharacterTraitService._format_template(
            display_template, formatting_parameters
        )

    @staticmethod
    def _format_template(
        display_template: str | None, parameters: dict[str, Any]
    ) -> str | None:
        if display_template is None:
            return None
        try:
            return display_template.format_map(parameters)
        except KeyError:
            return None

    @classmethod
    def add_trait_to_character(
        cls,
        session: Session,
        character_id: UUID,
        trait: str,
        **association_fields: Any,
    ) -> None:
        if cls.get_trait_by_name(session, trait) is None:
            raise ValueError(f"{cls.trait_name.capitalize()} '{trait}' does not exist.")

        trait_field = getattr(cls.association_model, cls.association_field)
        stmt = select(cls.association_model).where(
            getattr(cls.association_model, cls.character_id_field) == character_id,
            trait_field == trait,
        )
        existing_entry = session.exec(stmt).one_or_none()

        if existing_entry:
            raise ValueError(
                f"Character '{character_id}' already has the "
                f"{cls.trait_name} '{trait}'."
            )

        new_entry = cls.association_model(
            **{
                **association_fields,
                "character_id": character_id,
                cls.association_field: trait,
            }
        )
        session.add(new_entry)
        session.commit()

    @classmethod
    def remove_trait_from_character(
        cls, session: Session, character_id: UUID, trait: str
    ) -> None:
        stmt = select(cls.association_model).where(
            getattr(cls.association_model, cls.character_id_field) == character_id,
            getattr(cls.association_model, cls.association_field) == trait,
        )
        entry = session.exec(stmt).one_or_none()

        if not entry:
            raise ValueError(
                f"Character '{character_id}' does not have the "
                f"{cls.trait_name} '{trait}'."
            )

        session.delete(entry)
        session.commit()


class VirtueService(CharacterTraitService[Virtue]):
    model = Virtue
    association_model = CharacterXVirtue
    name_field = "name"
    character_id_field = "character_id"
    association_field = "virtue"
    trait_name = "virtue"

    @classmethod
    def get_virtues(
        cls, session: Session, query: VirtueQuery | None = None
    ) -> Sequence[Any]:
        return cls.get_traits(session, query)

    @classmethod
    def get_virtue_by_name(cls, session: Session, name: str) -> Virtue | None:
        return cls.get_trait_by_name(session, name)

    @classmethod
    def get_virtues_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[str]:
        return cls.get_traits_of_character(session, character_id)

    @classmethod
    def update_virtue_of_character(
        cls,
        session: Session,
        character_id: UUID,
        virtue: str,
        parameters: dict[str, Any] | None = None,
    ) -> None:
        cls.add_trait_to_character(
            session, character_id, virtue, parameters=parameters or {}
        )

    @classmethod
    def remove_virtue_of_character(
        cls, session: Session, character_id: UUID, virtue: str
    ) -> None:
        cls.remove_trait_from_character(session, character_id, virtue)


class FlawService(CharacterTraitService[Flaw]):
    model = Flaw
    association_model = CharacterXFlaw
    name_field = "name"
    character_id_field = "character_id"
    association_field = "flaw"
    trait_name = "flaw"

    @classmethod
    def get_flaws(
        cls, session: Session, query: FlawQuery | None = None
    ) -> Sequence[Any]:
        return cls.get_traits(session, query)

    @classmethod
    def get_flaw_by_name(cls, session: Session, name: str) -> Flaw | None:
        return cls.get_trait_by_name(session, name)

    @classmethod
    def get_flaws_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[str]:
        return cls.get_traits_of_character(session, character_id)

    @classmethod
    def update_flaw_of_character(
        cls,
        session: Session,
        character_id: UUID,
        flaw: str,
        parameters: dict[str, Any] | None = None,
    ) -> None:
        cls.add_trait_to_character(
            session, character_id, flaw, parameters=parameters or {}
        )

    @classmethod
    def remove_flaw_of_character(
        cls, session: Session, character_id: UUID, flaw: str
    ) -> None:
        cls.remove_trait_from_character(session, character_id, flaw)


class AbilityService(CharacterTraitService[Ability]):
    model = Ability
    association_model = CharacterXAbility
    name_field = "name"
    character_id_field = "character_id"
    association_field = "ability"
    trait_name = "ability"

    @classmethod
    def get_abilities(
        cls, session: Session, query: BaseQuery | None = None
    ) -> Sequence[Any]:
        return cls.get_traits(session, query)

    @classmethod
    def get_ability_by_name(cls, session: Session, name: str) -> Ability | None:
        return cls.get_trait_by_name(session, name)

    @classmethod
    def get_abilities_of_character(
        cls, session: Session, character_id: UUID
    ) -> Sequence[str]:
        return cls.get_traits_of_character(session, character_id)

    @classmethod
    def get_character_abilities(
        cls, session: Session, character_id: UUID
    ) -> Sequence[dict[str, Any]]:
        stmt = (
            select(CharacterXAbility, Ability.display_template)
            .join(Ability, CharacterXAbility.ability == Ability.name)
            .where(CharacterXAbility.character_id == character_id)
        )
        return [
            {
                "id": association.id,
                "name": association.ability,
                "speciality": association.speciality,
                "exp": association.exp,
                "score": association.score,
                "display_value": CharacterTraitService._format_template(
                    display_template, association.parameters or {}
                ),
            }
            for association, display_template in session.exec(stmt).all()
        ]

    @classmethod
    def update_ability_of_character(
        cls,
        session: Session,
        character_id: UUID,
        ability: str,
        score: int | None = None,
        exp: int | None = None,
        speciality: str | None = None,
        parameters: dict[str, Any] | None = None,
    ) -> None:
        cls.add_trait_to_character(
            session,
            character_id,
            ability,
            score=score,
            exp=exp,
            speciality=speciality,
            parameters=parameters or {},
        )

    @classmethod
    def remove_ability_of_character(
        cls, session: Session, character_id: UUID, ability: str
    ) -> None:
        cls.remove_trait_from_character(session, character_id, ability)


class CharacteristicsService:
    @classmethod
    def get_characteristics(
        cls, session: Session, character_id: UUID
    ) -> Characteristics | None:
        stmt = select(Characteristics).where(
            Characteristics.character_id == character_id
        )
        return session.exec(stmt).one_or_none()

    @classmethod
    def update_characteristics(
        cls, session: Session, character_id: UUID, **update: dict[str, int]
    ) -> None:
        characteristics = cls.get_characteristics(session, character_id)

        for field, value in update.items():
            if hasattr(characteristics, field):
                setattr(characteristics, field, value)
            else:
                raise ValueError(f"Invalid field '{field}' for Characteristics.")
        session.commit()
