"""Uploading and downloading SUMO networks, stored by content hash."""

import hashlib
from dataclasses import dataclass

from app.config_generation.generator import GenerationError
from app.config_generation.generators.sumo.network import (
    is_sumo_net_xml,
    parse_network,
)
from app.repositories.sumo_network_repository_interface import ISumoNetworkRepository

MAX_NETWORK_BYTES = 50 * 1024 * 1024


class InvalidSumoNetworkError(ValueError):
    pass


class SumoNetworkNotFoundError(LookupError):
    pass


@dataclass(frozen=True)
class SumoNetworkUpload:
    sha256: str
    created: bool


class SumoNetworkService:
    def __init__(self, repository: ISumoNetworkRepository):
        self._repository = repository

    def upload(self, content: bytes) -> SumoNetworkUpload:
        if len(content) > MAX_NETWORK_BYTES:
            raise InvalidSumoNetworkError("The network is larger than 50 MB")
        sha256 = hashlib.sha256(content).hexdigest()
        if self._repository.exists(sha256):
            return SumoNetworkUpload(sha256, created=False)
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InvalidSumoNetworkError("The network is not UTF-8 text") from exc
        if not is_sumo_net_xml(text):
            raise InvalidSumoNetworkError("The file is not a SUMO .net.xml network")
        try:
            parse_network(text)  # reports lane and number problems now
        except GenerationError as exc:
            raise InvalidSumoNetworkError(str(exc)) from exc
        self._repository.add(sha256, text)
        return SumoNetworkUpload(sha256, created=True)

    def download(self, sha256: str) -> str:
        content = self._repository.get(sha256)
        if content is None:
            raise SumoNetworkNotFoundError(f"SUMO network {sha256} not found")
        return content
