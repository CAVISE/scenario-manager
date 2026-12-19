import hashlib

import obstore
from obstore.store import LocalStore, S3Store


class MapFiles:
    def __init__(self, store: LocalStore | S3Store) -> None:
        self._store = store

    def save(self, opendrive: str) -> str:
        data = opendrive.encode()
        sha256 = hashlib.sha256(data).hexdigest()
        try:
            obstore.head(self._store, f"maps/{sha256}.xodr")
        except FileNotFoundError:
            obstore.put(self._store, f"maps/{sha256}.xodr", data)
        return sha256

    def read(self, sha256: str) -> str:
        return bytes(obstore.get(self._store, f"maps/{sha256}.xodr").bytes()).decode()

    def read_catalog(self, name: str) -> str:
        data = obstore.get(self._store, f"assets/maps/{name}.xodr").bytes()
        return bytes(data).decode()

    def delete(self, sha256: str) -> None:
        obstore.delete(self._store, f"maps/{sha256}.xodr")
