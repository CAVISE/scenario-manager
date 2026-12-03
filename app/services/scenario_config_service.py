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
from app.config_generation.text import NumberOutOfRangeError
from app.repositories.scenario_reader_interface import IScenarioReader
from app.services.scenario_documents import load_scenario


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


class ScenarioConfigService:
    def __init__(
        self, reader: IScenarioReader, generators: Mapping[str, ConfigGenerator]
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
        loaded = load_scenario(self._reader, scenario_id, revision)
        files = _generate(generator, loaded.document)
        file = next(f for f in files if f.key == file_key)
        return ConfigDownload(
            file.name, file.content, file.media_type, loaded.stored.revision
        )

    def archive(
        self,
        scenario_id: str,
        generator_keys: Sequence[str] = (),
        revision: int | None = None,
    ) -> ConfigDownload:
        """Every file of the given generators (of all when none are given),
        one folder per generator; fails with the issues of every generator."""
        keys = list(dict.fromkeys(generator_keys)) or list(self._generators)
        generators = [self._generator(key) for key in keys]
        loaded = load_scenario(self._reader, scenario_id, revision)
        entries: list[tuple[str, GeneratedFile]] = []
        issues: list[ConfigIssue] = []
        for generator in generators:
            try:
                files = _generate(generator, loaded.document)
            except ConfigGenerationError as exc:
                issues += exc.issues
                continue
            entries += [(generator.key, file) for file in files]
        if issues:
            raise ConfigGenerationError(issues)

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for folder, file in entries:
                # A fixed date keeps the bytes of a revision's archive stable.
                entry = zipfile.ZipInfo(f"{folder}/{file.name}", _ZIP_DATE)
                archive.writestr(entry, file.content, zipfile.ZIP_DEFLATED)
        revision = loaded.stored.revision
        name = f"{scenario_id}-r{revision}-configs.zip"
        return ConfigDownload(name, buffer.getvalue(), "application/zip", revision)

    def _generator(self, key: str) -> ConfigGenerator:
        try:
            return self._generators[key]
        except KeyError:
            raise UnknownConfigError(f"Unknown config generator '{key}'") from None


def _generate(
    generator: ConfigGenerator, document: ScenarioDocument
) -> list[GeneratedFile]:
    try:
        return generator.generate(document)
    except GenerationError as exc:
        issue = ConfigIssue(generator.key, exc.code, str(exc))
    except NumberOutOfRangeError as exc:
        issue = ConfigIssue(generator.key, "generation.number_out_of_range", str(exc))
    raise ConfigGenerationError([issue])
