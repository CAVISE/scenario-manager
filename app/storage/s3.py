import mimetypes
from typing import Any, BinaryIO

from app.storage.base import Storage, check_key


class S3Storage(Storage):
    def __init__(self, client: Any, public_client: Any, bucket: str):
        self._client = client
        self._public_client = public_client
        self._bucket = bucket

    def save(self, key: str, data: BinaryIO) -> None:
        content_type = mimetypes.guess_type(key)[0] or "application/octet-stream"
        self._client.upload_fileobj(
            data, self._bucket, check_key(key), ExtraArgs={"ContentType": content_type}
        )

    def open(self, key: str) -> BinaryIO:
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=check_key(key))
        except self._client.exceptions.NoSuchKey as error:
            raise FileNotFoundError(key) from error
        return response["Body"]

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=check_key(key))

    def download_url(self, key: str) -> str:
        return self._public_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": check_key(key)},
            ExpiresIn=3600,
        )
