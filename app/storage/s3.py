import mimetypes
from typing import Any, BinaryIO

from app.storage.base import ArtifactStorage, check_key


class S3Storage(ArtifactStorage):
    """Files in an S3 bucket.

    `links` signs download links. It differs from `client` when the backend
    reaches S3 at an address browsers cannot open, such as `http://garage:3900`.
    """

    def __init__(self, client: Any, links: Any, bucket: str, link_expire_seconds: int):
        self._client = client
        self._links = links
        self._bucket = bucket
        self._link_expire_seconds = link_expire_seconds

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
        return self._links.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": check_key(key)},
            ExpiresIn=self._link_expire_seconds,
        )
