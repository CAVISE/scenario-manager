from abc import ABC, abstractmethod


class ISumoNetworkRepository(ABC):
    """Uploaded SUMO networks (.net.xml), addressed by the sha256 of their bytes."""

    @abstractmethod
    def exists(self, sha256: str) -> bool: ...

    @abstractmethod
    def get(self, sha256: str) -> str | None:
        """The network text, up to 50 MB."""

    @abstractmethod
    def add(self, sha256: str, content: str) -> None:
        """Store the network; one with the same hash is kept as it is."""
