from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .annotation import CHARACTER_TAG_GROUPS, CharacterAnnotation
from .tag_collection import TagCollection, normalize_tag


CHARACTER_OWNERSHIP_GROUP_LABELS = {
    "appearance": "Appearance",
    "clothing": "Clothing",
    "pose": "Pose",
    "expression": "Expression",
    "actions": "Actions",
    "other": "Other",
}


class CharacterOwnershipError(ValueError):
    """Raised when an image-specific Character owner choice is not exact."""


@dataclass(frozen=True)
class CharacterOwnerChoice:
    key: str
    tag_id: str
    character_id: str
    assignment_id: str
    label: str
    existing: bool


@dataclass(frozen=True)
class CharacterOwnerCompatibility:
    """Explain how confirmed appearance evidence relates one owner choice to a fact."""

    owner_key: str
    state: str
    explanation: str

    @property
    def supported(self) -> bool:
        return self.state == "supported"


@dataclass(frozen=True)
class SubjectWorkOption:
    """One confirmed Character Source Tag selectable for a single subject."""

    tag_id: str
    display: str
    kind: str = "unspecified"


@dataclass(frozen=True)
class SubjectWorkChoice:
    """The reviewed depicted-work choice for one confirmed image subject."""

    assignment_id: str
    character_id: str
    label: str
    slot: int
    current_tag_id: str | None
    options: tuple[SubjectWorkOption, ...]


@dataclass(frozen=True)
class CharacterOwnershipFact:
    tag_id: str
    display: str
    role: str
    linked_id: str
    owner_keys: tuple[str, ...]
    owner_groups: tuple[str, ...]
    preserved_owner_count: int = 0
    compatibility: tuple[CharacterOwnerCompatibility, ...] = ()

    @property
    def role_label(self) -> str:
        if self.role == "character_outfit":
            return "Character Outfit"
        return "Confirmed Tag"


@dataclass(frozen=True)
class CharacterOwnershipView:
    owners: tuple[CharacterOwnerChoice, ...]
    facts: tuple[CharacterOwnershipFact, ...]


class CharacterOwnershipService:
    """Review exact optional per-image ownership without duplicating Tag facts."""

    def __init__(self, tags, characters, categories=None) -> None:
        self.tags = tags
        self.characters = characters
        self.categories = categories

    def _role(self, tag) -> str:
        if tag is None:
            return ""
        role = (
            self.categories.effective_semantic_role(tag.category)
            if self.categories is not None else tag.category
        )
        if role == "copyright_series":
            role = "character_source"
        return str(role or "")

    def _reviewed_link_index(self):
        links = {
            "character_identity": {},
            "character_outfit": {},
        }
        for role, records, kind in (
            (
                "character_identity",
                self.characters.characters.values(),
                "character",
            ),
            (
                "character_outfit",
                self.characters.outfits.values(),
                "outfit",
            ),
        ):
            for record in records:
                link = self.characters.effective_knowledge_tag(kind, record.id)
                if not isinstance(link, dict) or link.get("status") != "reviewed":
                    continue
                tag_id = str(link.get("tag_id") or "")
                if tag_id:
                    links[role].setdefault(tag_id, []).append(record)
        return links

    def _stable_id(self, annotation, value: str) -> str:
        key = normalize_tag(value)
        return str(annotation.tag_identities.get(key) or "")

    def _matches_tag(self, annotation, value: str, tag_id: str) -> bool:
        return bool(tag_id) and self._stable_id(annotation, value) == tag_id

    @staticmethod
    def _image_wide_containers(annotation):
        for values in annotation.global_tags.values():
            yield values
        for values in annotation.scene.values():
            yield values
        for values in annotation.custom_groups.values():
            yield values
        yield annotation.sdxl_tags
        yield annotation.uncategorized
        yield annotation.visual_style.style_tags

    def _is_image_wide(self, annotation, tag_id: str) -> bool:
        return any(
            self._matches_tag(annotation, value, tag_id)
            for values in self._image_wide_containers(annotation)
            for value in values
        )

    def _remove_image_wide(self, annotation, tag_id: str) -> None:
        for values in self._image_wide_containers(annotation):
            values[:] = [
                value for value in values
                if not self._matches_tag(annotation, value, tag_id)
            ]

    def _owner_choices(self, annotation, values: Iterable[str], links):
        identities = []
        seen_characters = set()
        for value in values:
            tag = self.tags.find(value) if self.tags is not None else None
            if tag is None or self._role(tag) != "character_identity":
                continue
            if self._stable_id(annotation, value) != tag.id:
                continue
            linked = tuple(links["character_identity"].get(tag.id, ()))
            if len(linked) != 1 or linked[0].id in seen_characters:
                continue
            character = linked[0]
            seen_characters.add(character.id)
            matches = sorted(
                (
                    assignment for assignment in annotation.characters
                    if assignment.character_id == character.id
                ),
                key=lambda item: (item.slot, item.id),
            )
            if matches:
                for assignment in matches:
                    identities.append(CharacterOwnerChoice(
                        key=assignment.id,
                        tag_id=tag.id,
                        character_id=character.id,
                        assignment_id=assignment.id,
                        label=f"{character.name} — Character {assignment.slot}",
                        existing=True,
                    ))
            else:
                identities.append(CharacterOwnerChoice(
                    key=f"new:{character.id}",
                    tag_id=tag.id,
                    character_id=character.id,
                    assignment_id="",
                    label=character.name,
                    existing=False,
                ))
        return tuple(identities)

    def _character_source_name(self, source_id: str) -> str:
        series = self.characters.series.get(source_id) if source_id else None
        return str(getattr(series, "name", "") or "a different Character Source")

    def _outfit_compatibility(self, owners, outfit):
        """Relate each confirmed owner to one outfit using exact reviewed links only."""
        associated = tuple(self.characters.associated_character_ids(outfit.id))
        names = {
            character_id: str(
                getattr(self.characters.characters.get(character_id), "name", "")
                or character_id
            )
            for character_id in associated
        }
        outfit_source = self.characters.character_source_id("outfit", outfit.id)
        results = []
        for choice in owners:
            character = self.characters.characters.get(choice.character_id)
            if character is None:
                continue
            owner_source = self.characters.character_source_id(
                "character", character.id,
            )
            if outfit_source and owner_source and outfit_source != owner_source:
                state = "source_mismatch"
                explanation = (
                    f"{outfit.name} belongs to "
                    f"{self._character_source_name(outfit_source)}, while "
                    f"{character.name} is confirmed under "
                    f"{self._character_source_name(owner_source)}. A shared "
                    "franchise or another relationship does not establish this outfit."
                )
            elif character.id in associated:
                state = "supported"
                explanation = (
                    f"{outfit.name} is linked to {character.name} in System "
                    "Knowledge, so the confirmed appearance evidence supports "
                    "this owner."
                )
            elif associated:
                linked_names = ", ".join(
                    names[character_id]
                    for character_id in associated if names.get(character_id)
                )
                state = "conflicting"
                explanation = (
                    f"Existing evidence links {outfit.name} to {linked_names}, "
                    f"not {character.name}. Keeping this owner is your explicit "
                    "override; a shared source or another relationship does not "
                    "transfer the outfit."
                )
            else:
                state = "unconfirmed"
                explanation = (
                    f"No reviewed link connects {outfit.name} to {character.name}. "
                    "Keeping this owner is an explicit assignment, not an inference."
                )
            results.append(CharacterOwnerCompatibility(
                choice.key, state, explanation,
            ))
        return tuple(results)

    def _reviewed_source_index(self):
        """Map each reviewed Character Source Tag to its series record."""

        index = {}
        for record in self.characters.series.values():
            link = self.characters.effective_knowledge_tag("series", record.id)
            if not isinstance(link, dict) or link.get("status") != "reviewed":
                continue
            tag_id = str(link.get("tag_id") or "")
            if tag_id:
                index.setdefault(tag_id, []).append(record)
        return index

    def _subject_work_options(self, annotation, values, source_index):
        """Return only exact confirmed Character Source Tags on this image."""

        options = []
        seen = set()
        for value in values:
            tag = self.tags.find(value) if self.tags is not None else None
            if tag is None or self._role(tag) != "character_source":
                continue
            if self._stable_id(annotation, value) != tag.id or tag.id in seen:
                continue
            seen.add(tag.id)
            linked = tuple(source_index.get(tag.id, ()))
            kind = linked[0].effective_kind if len(linked) == 1 else "unspecified"
            options.append(SubjectWorkOption(tag.id, tag.display, kind))
        options.sort(key=lambda item: (item.display.casefold(), item.tag_id))
        return tuple(options)

    def _confirmed_identity_tag_id(self, annotation, character_id, links, values):
        for tag_id, records in links["character_identity"].items():
            if len(records) != 1 or records[0].id != character_id:
                continue
            if any(
                self._matches_tag(annotation, value, tag_id)
                for value in values
            ):
                return tag_id
        return ""

    def subject_work_choices(
        self, annotation, values: Iterable[str],
    ) -> tuple[SubjectWorkChoice, ...]:
        """Describe the reviewed depicted work for each confirmed image subject.

        This is a review surface, not an inference. A subject starts unreviewed,
        and the only selectable values are the image's own confirmed Character
        Source Tags plus an explicit Unknown work decision. Character origin,
        Part Of/Sequel To/Adaptation Of links, folder routing and franchise
        membership never prefill a subject's work.
        """

        values = tuple(TagCollection(values))
        links = self._reviewed_link_index()
        options = self._subject_work_options(
            annotation, values, self._reviewed_source_index(),
        )
        choices = []
        for assignment in sorted(
            annotation.characters, key=lambda item: (item.slot, item.id),
        ):
            character = (
                self.characters.characters.get(assignment.character_id)
                if assignment.character_id else None
            )
            if character is None:
                continue
            if not self._confirmed_identity_tag_id(
                annotation, character.id, links, values,
            ):
                continue
            choices.append(SubjectWorkChoice(
                assignment_id=assignment.id,
                character_id=character.id,
                label=f"{character.name} — Character {assignment.slot}",
                slot=assignment.slot,
                current_tag_id=assignment.work_tag_id,
                options=options,
            ))
        return tuple(choices)

    def set_subject_work(
        self, annotation, values: Iterable[str], *,
        assignment_id: str, work_tag_id: str | None,
    ) -> bool:
        """Record one subject's depicted work without touching other subjects.

        ``work_tag_id=None`` returns the subject to unreviewed, and the empty
        string records an explicit Unknown work decision. A non-empty value must
        be one of the image's confirmed Character Source Tags (or the choice
        already stored for this subject), so the write cannot inherit a source
        from the character's origin, a relationship or a franchise.
        """

        choice = next(
            (
                item for item in self.subject_work_choices(annotation, values)
                if item.assignment_id == str(assignment_id)
            ),
            None,
        )
        if choice is None:
            raise CharacterOwnershipError(
                "The selected Character subject is no longer confirmed on this image."
            )
        selected = None if work_tag_id is None else str(work_tag_id).strip()
        allowed = {option.tag_id for option in choice.options}
        if (
            selected
            and selected not in allowed
            and selected != choice.current_tag_id
        ):
            raise CharacterOwnershipError(
                "The selected work is no longer confirmed on this image."
            )
        assignment = next(
            (
                item for item in annotation.characters
                if item.id == choice.assignment_id
            ),
            None,
        )
        if assignment is None or assignment.character_id != choice.character_id:
            raise CharacterOwnershipError(
                "The selected Character subject is no longer current."
            )
        before = annotation.to_dict()
        assignment.work_tag_id = selected
        return annotation.to_dict() != before

    def analyze(
        self, annotation, values: Iterable[str],
    ) -> CharacterOwnershipView:
        values = tuple(TagCollection(values))
        links = self._reviewed_link_index()
        owners = self._owner_choices(annotation, values, links)
        choices_by_assignment = {
            choice.assignment_id: choice
            for choice in owners if choice.assignment_id
        }
        facts = []
        seen_ids = set()
        for value in values:
            tag = self.tags.find(value) if self.tags is not None else None
            if tag is None or tag.id in seen_ids:
                continue
            if self._stable_id(annotation, value) != tag.id:
                continue
            role = self._role(tag)
            if role in {"character_identity", "character_source"}:
                continue
            linked_id = ""
            outfit_record = None
            if role == "character_outfit":
                linked = tuple(links[role].get(tag.id, ()))
                if len(linked) != 1:
                    continue
                linked_id = linked[0].id
                outfit_record = linked[0]
            owner_keys = []
            owner_groups = []
            preserved_owner_count = 0
            for assignment in annotation.characters:
                groups = []
                if role == "character_outfit":
                    if linked_id in assignment.outfit_ids:
                        groups.append("clothing")
                else:
                    groups.extend(
                        group
                        for group, group_values in assignment.tags.items()
                        if any(
                            self._matches_tag(annotation, raw, tag.id)
                            for raw in group_values
                        )
                    )
                if not groups:
                    continue
                choice = choices_by_assignment.get(assignment.id)
                if choice is None:
                    preserved_owner_count += 1
                    continue
                owner_keys.extend([choice.key] * len(groups))
                owner_groups.extend(groups)
            if not (
                role == "character_outfit"
                or self._is_image_wide(annotation, tag.id)
                or owner_keys
            ):
                continue
            seen_ids.add(tag.id)
            facts.append(CharacterOwnershipFact(
                tag_id=tag.id,
                display=value,
                role=role,
                linked_id=linked_id,
                owner_keys=tuple(dict.fromkeys(owner_keys)),
                owner_groups=tuple(dict.fromkeys(owner_groups)),
                preserved_owner_count=preserved_owner_count,
                compatibility=(
                    self._outfit_compatibility(owners, outfit_record)
                    if outfit_record is not None else ()
                ),
            ))
        facts.sort(key=lambda item: (
            0 if item.role == "character_outfit" else 1,
            item.display.casefold(), item.tag_id,
        ))
        return CharacterOwnershipView(owners=owners, facts=tuple(facts))

    @staticmethod
    def _bare_assignment(assignment: CharacterAnnotation) -> bool:
        return bool(assignment.character_id) and not (
            assignment.role
            or assignment.outfit_ids
            or assignment.all_tags()
            or assignment.extra_fields
        )

    def _remove_fact_from_assignment(
        self, annotation, assignment, fact: CharacterOwnershipFact,
    ) -> None:
        if fact.role == "character_outfit":
            assignment.outfit_ids = [
                value for value in assignment.outfit_ids
                if value != fact.linked_id
            ]
            return
        for group, values in assignment.tags.items():
            assignment.tags[group] = [
                value for value in values
                if not self._matches_tag(annotation, value, fact.tag_id)
            ]

    def _choice_assignment(self, annotation, choice: CharacterOwnerChoice):
        if choice.assignment_id:
            assignment = next((
                item for item in annotation.characters
                if item.id == choice.assignment_id
            ), None)
            if assignment is None or assignment.character_id != choice.character_id:
                raise CharacterOwnershipError(
                    "The selected Character ownership context is no longer current."
                )
            return assignment
        return annotation.add_character(character_id=choice.character_id)

    def set_fact_owners(
        self, annotation, values: Iterable[str], *, fact_tag_id: str,
        owner_keys: Iterable[str], group: str = "",
    ) -> bool:
        view = self.analyze(annotation, values)
        fact = next(
            (item for item in view.facts if item.tag_id == fact_tag_id), None,
        )
        if fact is None:
            raise CharacterOwnershipError(
                "The selected confirmed Tag is no longer eligible for Character ownership."
            )
        choices = {choice.key: choice for choice in view.owners}
        selected = tuple(dict.fromkeys(str(value) for value in owner_keys if str(value)))
        if any(key not in choices for key in selected):
            raise CharacterOwnershipError(
                "A selected Character identity is no longer confirmed on this image."
            )
        if fact.role != "character_outfit" and selected:
            if group not in CHARACTER_TAG_GROUPS:
                raise CharacterOwnershipError(
                    "Choose the Character fact group before applying ownership."
                )
        before = annotation.to_dict()
        touched = set()
        for choice in view.owners:
            if not choice.assignment_id:
                continue
            assignment = next((
                item for item in annotation.characters
                if item.id == choice.assignment_id
            ), None)
            if assignment is None:
                continue
            self._remove_fact_from_assignment(annotation, assignment, fact)
            touched.add(assignment.id)
        for key in selected:
            assignment = self._choice_assignment(annotation, choices[key])
            touched.add(assignment.id)
            if fact.role == "character_outfit":
                if fact.linked_id not in assignment.outfit_ids:
                    assignment.outfit_ids.append(fact.linked_id)
            else:
                assignment.tags[group] = TagCollection((
                    *assignment.tags.get(group, ()), fact.display,
                )).to_list()
        annotation.characters = [
            assignment for assignment in annotation.characters
            if assignment.id not in touched or not self._bare_assignment(assignment)
        ]
        annotation.sort_characters()
        self.place_fact(
            annotation, fact_tag_id=fact.tag_id, display=fact.display,
            owned=bool(selected), role=fact.role,
        )
        return annotation.to_dict() != before

    def place_fact(
        self, annotation, *, fact_tag_id: str, display: str,
        owned: bool, role: str = "",
    ) -> None:
        tag = self.tags.tags.get(fact_tag_id) if self.tags is not None else None
        role = self._role(tag) or role
        if role == "character_outfit":
            return
        if owned:
            self._remove_image_wide(annotation, fact_tag_id)
            return
        if not self._is_image_wide(annotation, fact_tag_id):
            annotation.sdxl_tags = TagCollection((
                *annotation.sdxl_tags, display,
            )).to_list()
