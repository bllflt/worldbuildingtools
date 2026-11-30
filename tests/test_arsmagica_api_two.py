from sqlmodel import select

from charservice.models.model import Character
from charservice.modules.arsmagica.enums import AbilityTypeCode
from charservice.modules.arsmagica.models import (
    Ability,
    AbilityType,
    Category,
    CharacterXAbility,
    CharacterXFlaw,
    CharacterXVirtue,
    Flaw,
    Virtue,
)


class TestArsMagicaApiTwo:
    def test_character_virtue_with_simple_template(self, db_session, client):

        category = Category(code="General")
        db_session.add(category)
        db_session.commit()

        virtue = Virtue(
            name="Voice of the (Land)",
            description="ou have a deep understanding of a type of terrain.",
            level="Minor",
            category=category.code,
            display_template="Voice of the {land}",
        )
        db_session.add(virtue)
        db_session.commit()

        character = Character(story_uuid="test-story", name="Test character")
        db_session.add(character)
        db_session.commit()

        c_x_virtue = CharacterXVirtue(
            character_id=character.id, virtue=virtue.name, parameters={"land": "Forest"}
        )
        db_session.add(c_x_virtue)
        db_session.commit()
        response = client.get(f"/api/v1/characters/{character.id}/virtues")
        assert response.status_code == 200
        assert response.json() == [
            {
                "name": "Voice of the (Land)",
                "display_value": "Voice of the Forest",
            },
        ]

    def test_character_flaw_with_complex_template(self, db_session, client):

        category = Category(code="General")
        db_session.add(category)
        db_session.commit()

        flaw = Flaw(
            name="Necessary (Realm) Aura for (Ability)",
            description="Due to some connection with a given supernatural realm",
            level="Minor",
            category=category.code,
            display_template="Necessary {realm} Aura for {ability}",
        )
        db_session.add(flaw)
        db_session.commit()

        ability_type = AbilityType(code=AbilityTypeCode.GENERAL)
        db_session.add(ability_type)
        db_session.commit()

        ability = Ability(
            name="(Dead Language)",
            description="Something about dead languages",
            type=AbilityTypeCode.GENERAL,
            specialties="special",
            display_template="{language}",
        )
        db_session.add(ability)
        db_session.commit()

        character = Character(story_uuid="test-story", name="Test character")
        db_session.add(character)
        db_session.commit()

        c_x_ability_one = CharacterXAbility(
            character_id=character.id,
            ability=ability.name,
            score=3,
            exp=15,
            speciality="grammar",
            parameters={"language": "Latin"},
        )
        db_session.add(c_x_ability_one)
        db_session.commit()

        c_x_flaw = CharacterXFlaw(
            character_id=character.id,
            flaw=flaw.name,
            parameters={"realm": "magic", "character_ability_id": c_x_ability_one.id},
        )
        db_session.add(c_x_flaw)
        db_session.commit()
        response = client.get(f"/api/v1/characters/{character.id}/flaws")
        assert response.status_code == 200
        assert response.json() == [
            {
                "name": flaw.name,
                "display_value": "Necessary magic Aura for Latin",
            },
        ]

    def test_post_character_flaw_with_complex_template(self, db_session, client):
    
            category = Category(code="General")
            db_session.add(category)
            db_session.commit()
    
            flaw = Flaw(
                name="Necessary (Realm) Aura for (Ability)",
                description="Due to some connection with a given supernatural realm",
                level="Minor",
                category=category.code,
                display_template="Necessary {realm} Aura for {ability}",
            )
            db_session.add(flaw)
            db_session.commit()
    
            ability_type = AbilityType(code=AbilityTypeCode.GENERAL)
            db_session.add(ability_type)
            db_session.commit()
    
            ability = Ability(
                name="(Dead Language)",
                description="Something about dead languages",
                type=AbilityTypeCode.GENERAL,
                specialties="special",
                display_template="{language}",
            )
            db_session.add(ability)
            db_session.commit()
    
            character = Character(story_uuid="test-story", name="Test character")
            db_session.add(character)
            db_session.commit()
    
            c_x_ability_one = CharacterXAbility(
                character_id=character.id,
                ability=ability.name,
                score=3,
                exp=15,
                speciality="grammar",
                parameters={"language": "Latin"},
            )
            db_session.add(c_x_ability_one)
            db_session.commit()

            response = client.post(
                f"/api/v1/characters/{character.id}/flaws/",
                json={
                    "name": flaw.name,
                    "parameters": {
                        "realm": "magic",
                        "character_ability_id": c_x_ability_one.id,
                    },
                },
            )
            assert response.status_code == 204

            c_x_flaw = db_session.exec(
                select(CharacterXFlaw).where(
                    CharacterXFlaw.character_id == character.id,
                    CharacterXFlaw.flaw == flaw.name,
                )
            ).one()
            assert c_x_flaw.parameters == {
                "realm": "magic",
                "character_ability_id": c_x_ability_one.id,
            }