import io
import zipfile

import pytest

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
    GenerationError,
)
from app.services.scenario_config_service import (
    ScenarioConfigService,
    UnknownConfigError,
)
from app.services.scenario_documents import (
    RevisionMismatchError,
    ScenarioNotFoundError,
)

BLOB = {
    "format_version": 2,
    "scenario_text": [{"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0}]}],
}


class SummaryGenerator(ConfigGenerator):
    key = "summary"
    title = "Summary"
    files = (ConfigFileSpec("cars", "Cars"), ConfigFileSpec("map", "Map"))

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        return [
            GeneratedFile("cars", "cars.txt", str(len(document.cars))),
            GeneratedFile("map", "map.txt", document.map),
        ]


class FailingGenerator(ConfigGenerator):
    files = (ConfigFileSpec("out", "Out"),)

    def __init__(self, key: str):
        self.key = key
        self.title = key

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        raise GenerationError(f"{self.key} cannot run", code=f"{self.key}.failed")


class InputsGenerator(ConfigGenerator):
    """Reports the inputs the service filled in."""

    key = "inputs"
    title = "Inputs"
    files = (ConfigFileSpec("inputs", "Inputs"),)
    needs_map_offsets = True
    needs_opendrive = True

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        offsets = document.map_offsets
        text = f"{offsets and (offsets.x, offsets.y)} {document.opendrive}"
        return [GeneratedFile("inputs", "inputs.txt", text)]


@pytest.fixture
def service(fake_scenario_reader):
    def build(
        *generators: ConfigGenerator, map_name="Town05", opendrive=None, blob=BLOB
    ) -> ScenarioConfigService:
        reader = fake_scenario_reader(
            blob, revision=3, map_name=map_name, opendrive=opendrive
        )
        chosen = generators or (SummaryGenerator(),)
        return ScenarioConfigService(reader, {g.key: g for g in chosen})

    return build


def test_file_is_built_from_the_saved_scenario(service):
    download = service().file("sc-1", "summary", "map")

    assert (download.name, download.content) == ("map.txt", "Town05")
    assert download.media_type == "text/plain"


def test_requested_revision_must_be_current(service):
    assert service().file("sc-1", "summary", "cars", revision=3).content == "1"
    with pytest.raises(RevisionMismatchError) as exc:
        service().file("sc-1", "summary", "cars", revision=2)
    assert exc.value.current == 3


@pytest.mark.parametrize(
    ("scenario", "generator", "file", "error"),
    [
        ("missing", "summary", "cars", ScenarioNotFoundError),
        ("sc-1", "unknown", "cars", UnknownConfigError),
        ("sc-1", "summary", "unknown", UnknownConfigError),
    ],
)
def test_unknown_names_are_reported(service, scenario, generator, file, error):
    with pytest.raises(error):
        service().file(scenario, generator, file)


def test_archive_holds_each_generator_in_its_own_folder(service):
    download = service().archive("sc-1")

    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.namelist() == ["summary/cars.txt", "summary/map.txt"]
        assert archive.read("summary/map.txt") == b"Town05"
    assert (download.name, download.media_type) == (
        "sc-1-r3-configs.zip",
        "application/zip",
    )


@pytest.mark.parametrize("name", ["", "..", "../cars.txt", "a\\b"])
def test_generated_files_refuse_unsafe_names(name):
    with pytest.raises(ValueError):
        GeneratedFile("cars", name, "")


def test_inputs_a_generator_needs_are_filled_in(service):
    opendrive = '<OpenDRIVE><geometry x="4" y="-2"/></OpenDRIVE>'

    on_town01 = service(InputsGenerator(), map_name="Town01", opendrive=opendrive)
    elsewhere = service(InputsGenerator(), map_name="Town05")

    town01 = on_town01.file("sc-1", "inputs", "inputs").content
    assert town01 == f"(4.0, -2.0) {opendrive}"
    assert elsewhere.file("sc-1", "inputs", "inputs").content == "None None"


def test_default_archive_skips_failing_generators_and_says_why(service):
    download = service(SummaryGenerator(), FailingGenerator("a")).archive("sc-1")

    assert download.skipped == ("a",)
    with zipfile.ZipFile(io.BytesIO(download.content)) as archive:
        assert archive.read("SKIPPED.txt") == b"a: a cannot run\n"
        assert "summary/cars.txt" in archive.namelist()


def test_saved_offsets_win_over_the_opendrive(service):
    blob = {**BLOB, "map_offsets": {"x": 1, "y": 2}}
    opendrive = '<OpenDRIVE><geometry x="4" y="-2"/></OpenDRIVE>'

    download = service(InputsGenerator(), opendrive=opendrive, blob=blob).file(
        "sc-1", "inputs", "inputs"
    )

    assert download.content.startswith("(1.0, 2.0)")
