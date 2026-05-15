"""Thin wrapper around Azure BlobServiceClient for uploads.

Connection settings come from `src.config.Settings` — never hardcode keys.
"""

import asyncio
import logging
import os

from azure.storage.blob import BlobServiceClient

from src.config import get_settings

logger = logging.getLogger(__name__)


async def upload_blob_to_azure(file_path: str) -> None:
    settings = get_settings()
    connection_string = settings.azure_storage_connection_string
    container_name    = settings.azure_storage_container_name

    if not connection_string:
        raise ValueError("AZURE_STORAGE_CONNECTION_STRING is not configured")
    if not container_name:
        raise ValueError("AZURE_STORAGE_CONTAINER_NAME is not configured")

    try:
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        container_client    = blob_service_client.get_container_client(container_name)

        file_name = os.path.basename(file_path)
        with open(file_path, "rb") as data:
            container_client.upload_blob(name=file_name, data=data, overwrite=True)
            logger.info("File '%s' uploaded successfully to '%s'.", file_path, container_name)
        await asyncio.sleep(0)  # yield to the event loop
    except Exception:
        logger.exception("Error uploading file %s", file_path)
        raise
