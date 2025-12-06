# backend/app/services/media.py
import logging
import os
from typing import Dict, Any

import requests

# Cấu hình Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# MediaMTX Configuration
MEDIAMTX_API_URL = os.getenv("MEDIAMTX_URL", "http://mediamtx:9997")
MEDIAMTX_API_VERSION = "v3"  # MediaMTX 1.8.5 uses v3 API
REQUEST_TIMEOUT = 5  # seconds


def add_stream_to_mediamtx(camera_id: int, rtsp_url: str) -> bool:
    """
    Thêm hoặc Cập nhật luồng vào MediaMTX.
    """
    path_name = f"cam_{camera_id}"
    
    # Payload cấu hình
    payload = {
        "source": rtsp_url,
        "sourceOnDemand": "yes",  # Dùng string "yes" cho chắc chắn tương thích
        "sourceProtocol": "tcp"
    }
    
    # 1. Thử tạo mới (ADD)
    add_url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/config/paths/add/{path_name}"
    
    try:
        logger.info(f"Adding stream to MediaMTX: {path_name}")
        response = requests.post(add_url, json=payload, timeout=REQUEST_TIMEOUT)
        
        if response.status_code == 200:
            logger.info(f"✅ Stream created successfully: {path_name}")
            return True
            
        elif response.status_code == 400 and "already exists" in response.text.lower():
            # 2. Nếu đã tồn tại -> Cập nhật (PATCH)
            logger.info(f"⚠️ Stream {path_name} exists. Updating source...")
            return update_stream_in_mediamtx(path_name, payload)
            
        else:
            logger.error(f"❌ Failed to add stream {path_name}: {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error adding stream {path_name}: {e}")
        return False


def update_stream_in_mediamtx(path_name: str, payload: dict) -> bool:
    """
    Hàm phụ trợ để cập nhật luồng đã có (dùng khi đổi IP camera)
    """
    patch_url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/config/paths/patch/{path_name}"
    try:
        # MediaMTX hỗ trợ PATCH để sửa đổi config của 1 path
        response = requests.post(patch_url, json=payload, timeout=REQUEST_TIMEOUT)
        
        if response.status_code == 200:
            logger.info(f"✅ Stream updated successfully: {path_name}")
            return True
        else:
            logger.error(f"❌ Failed to update stream {path_name}: {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Error updating stream {path_name}: {e}")
        return False


def remove_stream_from_mediamtx(camera_id: int) -> bool:
    """
    Xóa luồng khỏi MediaMTX
    """
    path_name = f"cam_{camera_id}"
    url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/config/paths/delete/{path_name}"
    
    try:
        logger.info(f"Removing stream from MediaMTX: {path_name}")
        response = requests.delete(url, timeout=REQUEST_TIMEOUT)
        
        if response.status_code == 200:
            logger.info(f"🗑️ Stream removed successfully: {path_name}")
            return True
        elif response.status_code == 404:
            logger.warning(f"Stream {path_name} not found (already deleted?)")
            return True
        else:
            logger.warning(f"Failed to remove stream {path_name}: {response.status_code}")
            return False
            
    except Exception as e:
        logger.warning(f"Error removing stream {path_name}: {e}")
        return False


def get_stream_info(camera_id: int) -> Dict[str, Any] | None:
    path_name = f"cam_{camera_id}"
    url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/config/paths/get/{path_name}"
    
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        if response.status_code == 200:
            return response.json()
        return None
    except Exception:
        return None