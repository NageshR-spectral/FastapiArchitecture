import io
import uuid
import asyncio
import tempfile
import pandas as pd
from azure.storage.blob import BlobServiceClient

from src.config import get_settings

_settings = get_settings()
CONNECTION_STRING = _settings.azure_storage_connection_string
CONTAINER_NAME    = _settings.azure_storage_container_name
# 1 MB Threshold: Safer for Basic Plan B1/B2
MEMORY_THRESHOLD = 1 * 1024 * 1024  

async def download_blob(filename: str) -> pd.DataFrame:
    """
    Smart Downloader for Azure App Service (Basic Plan).
    - < 1MB: Process in RAM (Fast)
    - > 1MB: Offload to Disk (Prevents OOM)
    """
    if not CONNECTION_STRING:
        raise ValueError("Azure Storage Connection String is missing.")

    blob_service_client = BlobServiceClient.from_connection_string(CONNECTION_STRING)
    blob_client = blob_service_client.get_blob_client(container=CONTAINER_NAME, blob=filename)

    # 1. Check size lightweight (Metadata only)
    properties = blob_client.get_blob_properties()
    file_size = properties.size

    # 2. Strategy Selection
    if file_size < MEMORY_THRESHOLD:
        # Small files: fast in-memory processing
        return _process_via_memory(blob_client, filename)
    else:
        # Large files: Run entirely in a separate thread to unblock the Event Loop
        # This includes both the Download AND the Pandas Parsing
        return await asyncio.to_thread(_process_via_disk, blob_client, filename)

def _process_via_memory(blob_client, filename):
    """Approach 1: RAM (Fastest for tiny files)"""
    stream = io.BytesIO()
    blob_client.download_blob().readinto(stream)
    stream.seek(0)
    return _convert_to_dataframe(stream, filename)

def _process_via_disk(blob_client, filename):
    """Approach 2: Disk (Protects Worker RAM)"""
    # Use system temp directory (Cross-platform safe)
    temp_dir = tempfile.gettempdir() 
    temp_filename = f"temp_{uuid.uuid4()}_{filename}"
    temp_path = os.path.join(temp_dir, temp_filename)

    try:
        # A. Stream download directly to disk (Low RAM usage)
        with open(temp_path, "wb") as f:
            download_stream = blob_client.download_blob()
            download_stream.readinto(f)
        
        # B. Convert to DataFrame from disk path
        # This allows Pandas to use memory-mapping features where supported
        df = _convert_to_dataframe(temp_path, filename)
        return df

    finally:
        # C. Aggressive Cleanup
        # Essential on Azure to prevent "No space left on device" errors
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception:
            pass  # Don't crash the app if deletion fails, but log it if you have logging

def _convert_to_dataframe(source, filename):
    """
    Optimized Converter
    """
    name_lower = filename.lower()
    
    # Ensure stream is at start (if it's a stream)
    if hasattr(source, 'seek'):
        source.seek(0)

    if name_lower.endswith('.csv'):
        # CRITICAL: low_memory=True processes file in chunks to infer types.
        # It uses less RAM than False (which reads whole file to guess types).
        return pd.read_csv(
            source, 
            low_memory=True, 
            engine="c"  # C engine is faster and more memory efficient
        )
    
    elif name_lower.endswith('.xlsx'):
        # Excel files are zip archives; they are memory heavy by nature.
        return pd.read_excel(source, engine='openpyxl')
    
    elif name_lower.endswith('.xls'):
        return pd.read_excel(source, engine='xlrd')
    
    elif name_lower.endswith('.json'):
        return pd.read_json(source)
    
    elif name_lower.endswith('.xml'):
        return pd.read_xml(source)
    
    elif name_lower.endswith('.parquet'):
        # Parquet is the most memory-efficient format
        return pd.read_parquet(source)

    else:
        raise ValueError(f"Unsupported file format: {filename}")