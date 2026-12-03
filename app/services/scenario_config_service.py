"""Simulator configs built from a saved scenario revision."""

import io
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigGenerator,
    GeneratedFile,
    GenerationError,
)
from app.config_generation.sumo_networks import built_in_sumo_network
from app.config_generation.text import NumberOutOfRangeError
from app.repositories.scenario_reader_interface import IScenarioReader
from app.repositories.sumo_network_repository_interface import ISumoNetworkRepository
from app.services.scenario_documents import editor_map_offsets_of, load_scenario


_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


class UnknownConfigError(LookupError):
    pass


@dataclass(frozen=True)
class ConfigIssue:
    generator: str
    code: str
    message: str


class ConfigGenerationError(Exception):
    def __init__(self, issues: list[ConfigIssue]):
        super().__init__("; ".join(issue.message for issue in issues))
        self.issues = issues


@dataclass(frozen=True)
class ConfigDownload:
    name: str
    content: str | bytes
    media_type: str
    revision: int
    skipped: tuple[str, ...] = ()
    """Generators left out of a default archive because they failed."""


class ScenarioConfigService:
    def __init__(
        self,
        reader: IScenarioReader,
        generators: Mapping[str, ConfigGenerator],
        sumo_networks: ISumoNetworkRepository,
    ):
        self._reader = reader
        self._generators = generators
        self._sumo_networks = sumo_networks

    def file(
        self,
        scenario_id: str,
        generator_key: str,
        file_key: str,
        revision: int | None = None,
    ) -> ConfigDownload:
        generator = self._generator(generator_key)
        if file_key not in {spec.key for spec in generator.files}:
            raise UnknownConfigError(f"{generator.title} has no file '{file_key}'")
        document, current = self._document([generator], scenario_id, revision)
        (file,) = _generate(generator, document, file_key)
        return ConfigDownload(file.name, file.content, file.media_type, current)

    def archive(
        self,
        scenario_id: str,
        generator_keys: Sequence[str] = (),
        revision: int | None = None,
    ) -> ConfigDownload:
        """Every file of the given generators, one folder per generator; fails
        with the issues of every generator. With no generators given, every
        generator that can build the scenario; the others are listed in
        `skipped` and explained in SKIPPED.txt inside the archive."""
        chosen = list(dict.fromkeys(generator_keys))
        generators = [self._generator(key) for key in chosen or self._generators]
        document, revision = self._document(generators, scenario_id, revision)
        entries: list[tuple[str, GeneratedFile]] = []
        issues: list[ConfigIssue] = []
        skipped: list[str] = []
        notes: list[str] = []
        for generator in generators:
            try:
                files = _generate(generator, document)
            except ConfigGenerationError as exc:
                if chosen:
                    issues += exc.issues
                else:
                    skipped.append(generator.key)
                    reasons = "\n".join(
                        f"{generator.key}: {i.message}" for i in exc.issues
                    )
                    notes.append(reasons)
                continue
            entries += [(generator.key, file) for file in files]
        if issues:
            raise ConfigGenerationError(issues)

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            contents = [
                (f"{folder}/{file.name}", file.content) for folder, file in entries
            ]
            if notes:
                contents.append(("SKIPPED.txt", "\n".join(notes) + "\n"))
            for name, content in contents:
                # A fixed date keeps the bytes of a revision's archive stable.
                entry = zipfile.ZipInfo(name, _ZIP_DATE)
                archive.writestr(entry, content, zipfile.ZIP_DEFLATED)
        name = f"{scenario_id}-r{revision}-configs.zip"
        return ConfigDownload(
            name, buffer.getvalue(), "application/zip", revision, tuple(skipped)
        )

    def _document(
        self,
        generators: Sequence[ConfigGenerator],
        scenario_id: str,
        revision: int | None,
    ) -> tuple[ScenarioDocument, int]:
        """The saved revision with the inputs these generators ask for."""
        offsets = any(generator.needs_map_offsets for generator in generators)
        loaded = load_scenario(
            self._reader, scenario_id, revision, with_opendrive=offsets
        )
        document = loaded.document
        updates: dict[str, object] = {}
        if offsets:
            opendrive = loaded.stored.opendrive
            updates["map_offsets"] = editor_map_offsets_of(document, opendrive)
        if any(generator.needs_sumo_network for generator in generators):
            uploaded = document.settings.sumo.network
            updates["sumo_network"] = (
                self._sumo_networks.get(uploaded.sha256)
                if uploaded is not None
                else built_in_sumo_network(document.map)
            )
        return document.model_copy(update=updates), loaded.stored.revision

    def _generator(self, key: str) -> ConfigGenerator:
        try:
            return self._generators[key]
        except KeyError:
            raise UnknownConfigError(f"Unknown config generator '{key}'") from None


def _generate(
    generator: ConfigGenerator, document: ScenarioDocument, file_key: str | None = None
) -> list[GeneratedFile]:
    try:
        if file_key is None:
            return generator.generate(document)
        return [generator.generate_file(document, file_key)]
    except GenerationError as exc:
        issue = ConfigIssue(generator.key, exc.code, str(exc))
    except NumberOutOfRangeError as exc:
        issue = ConfigIssue(generator.key, "generation.number_out_of_range", str(exc))
    raise ConfigGenerationError([issue])
