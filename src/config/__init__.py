"""Centralized, typed application configuration.

Import `get_settings()` to retrieve the cached `Settings` singleton. Never
read environment variables directly from `os.getenv` outside this module.
"""

from src.config.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
