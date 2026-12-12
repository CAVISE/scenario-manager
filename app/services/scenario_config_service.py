"""Simulator configs built from a saved scenario revision."""

import io
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import ConfigGenerator, GenerationError
from app.repositories.scenario_reader_interface import IScenarioReader
from app.services.scenario_documents import load_scenario


class UnknownConfigError(LookupError):
    pass


@dataclass(frozen=True)
class ConfigDownload:
    name: str
    content: str | bytes
    media_type: str
    skipped: tuple[str, ...] = ()
    """Generators left out of an archive because they cannot build the scenario."""


class ScenarioConfigService:
    def __init__(
        self,
        reader: IScenarioReader,
        generators: Mapping[str, ConfigGenerator],
    ):
        self._reader = reader
        self._generators = generators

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
        document, _ = self._document([generator], scenario_id, revision)
        file = generator.generate_file(document, file_key)
        return ConfigDownload(file.name, file.content, file.media_type)

    def archive(self, scenario_id: str, revision: int | None = None) -> ConfigDownload:
        """Every file of every generator that can build the scenario, one
        folder per generator; the others are listed in `skipped` and
        explained in SKIPPED.txt inside the archive."""
        generators = list(self._generators.values())
        document, revision = self._document(generators, scenario_id, revision)
        contents: list[tuple[str, str | bytes]] = []
        skipped: dict[str, str] = {}
        for generator in generators:
            try:
                files = generator.generate(document)
            except GenerationError as exc:
                skipped[generator.key] = str(exc)
                continue
            contents += [
                (f"{generator.key}/{file.name}", file.content) for file in files
            ]
        if skipped:
            notes = "".join(f"{key}: {message}\n" for key, message in skipped.items())
            contents.append(("SKIPPED.txt", notes))

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, content in contents:
                # ZipInfo's fixed default date keeps the archive's bytes stable.
                entry = zipfile.ZipInfo(name)
                archive.writestr(entry, content, zipfile.ZIP_DEFLATED)
        return ConfigDownload(
            f"{scenario_id}-r{revision}-configs.zip",
            buffer.getvalue(),
            "application/zip",
            tuple(skipped),
        )

    def _document(
        self,
        generators: Sequence[ConfigGenerator],
        scenario_id: str,
        revision: int | None,
    ) -> tuple[ScenarioDocument, int]:
        """The saved revision, with its OpenDRIVE if a generator reads it."""
        with_opendrive = any(generator.needs_opendrive for generator in generators)
        loaded = load_scenario(
            self._reader, scenario_id, revision, with_opendrive=with_opendrive
        )
        return loaded.document, loaded.stored.revision

    def _generator(self, key: str) -> ConfigGenerator:
        try:
            return self._generators[key]
        except KeyError:
            raise UnknownConfigError(f"Unknown config generator '{key}'") from None
