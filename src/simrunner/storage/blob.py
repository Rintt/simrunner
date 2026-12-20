"""Read-only access to blob storage. Raises domain errors, never HTTP errors."""

import xml.etree.ElementTree as ET
from typing import Protocol

import httpx

from simrunner.errors import NotFound, StorageUnavailable


class BlobStore(Protocol):
    async def list_names(self, prefix: str) -> list[str]: ...
    async def download(self, name: str) -> bytes: ...


class AzureBlobStore:
    """A public Azure blob container, accessed with plain HTTP (List Blobs API and downloads)."""

    def __init__(self, client: httpx.AsyncClient, container_url: str) -> None:
        self._client = client
        self._url = container_url

    async def _get(self, url: str, params: dict[str, str] | None = None) -> httpx.Response:
        try:
            return await self._client.get(url, params=params)
        except httpx.TransportError as e:  # DNS, refused connection, TLS, timeout
            raise StorageUnavailable(f"blob storage unreachable: {e}") from e

    async def download(self, name: str) -> bytes:
        resp = await self._get(f"{self._url}/{name}")
        if resp.status_code == 404:
            raise NotFound(f"{name} not found")
        if resp.is_error:
            raise StorageUnavailable(f"blob storage answered {resp.status_code}")
        return resp.content

    async def list_names(self, prefix: str) -> list[str]:
        """Names of all blobs under prefix. Follows Azure's pagination (at most 5,000 names per page)."""
        names: list[str] = []
        marker = ""
        while True:
            params = {"restype": "container", "comp": "list", "prefix": prefix}
            if marker:
                params["marker"] = marker
            resp = await self._get(self._url, params)
            if resp.is_error:
                raise StorageUnavailable(f"blob listing answered {resp.status_code}")
            root = ET.fromstring(resp.content)
            names += [name for blob in root.iter("Blob") if (name := blob.findtext("Name"))]
            marker = root.findtext("NextMarker") or ""
            if not marker:
                return names
