# backend/app/services/__init__.py
"""
VMS Services Package

This package contains business logic and external service integrations:
- ONVIF device discovery and management
- MediaMTX streaming server integration
"""

from .media import (
    add_stream_to_mediamtx,
    get_stream_info,
    remove_stream_from_mediamtx,
)
from .onvif_discovery import discovery_onvif_devices
from .onvif_service import get_rtsp_url_from_camera

__all__ = [
    "add_stream_to_mediamtx",
    "get_stream_info",
    "remove_stream_from_mediamtx",
    "discovery_onvif_devices",
    "get_rtsp_url_from_camera",
]

