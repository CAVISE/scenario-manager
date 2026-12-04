"""Uploading SUMO networks, stored by content hash."""

import hashlib

from app.config_generation.generator import GenerationError
from app.config_generation.generators.sumo.network import has_net_root, parse_network
from app.repositories.sumo_network_repository_interface import ISumoNetworkRepository

MAX_NETWORK_BYTES = 50 * 1024 * 1024


class InvalidSumoNetworkError(ValueError):
    pass


class SumoNetworkService:
    def __init__(self, repository: ISumoNetworkRepository):
        self._repository = repository

    def upload(self, content: bytes) -> str:
        """Stores a network once, checked as SUMO generation reads it; returns
        its sha256."""
        sha256 = hashlib.sha256(content).hexdigest()
        if self._repository.exists(sha256):
            return sha256
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InvalidSumoNetworkError("The network is not UTF-8 text") from exc
        if not has_net_root(text):
            raise InvalidSumoNetworkError("The file is not a SUMO .net.xml network")
        try:
            parse_network(text)
        except GenerationError as exc:
            raise InvalidSumoNetworkError(str(exc)) from exc
        self._repository.add(sha256, text)
        return sha256
