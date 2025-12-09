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

PUBLIC_VIEWER_HOST = "localhost" 
WEBRTC_PORT = "8889"


def add_stream_to_mediamtx(camera_id: int, rtsp_url: str) -> bool:
    """
    Thêm luồng và in ra Link WebRTC để test.
    """
    path_name = f"cam_{camera_id}"
    
    # Payload chuẩn
    payload = {
        "source": rtsp_url,
        "sourceOnDemand": True,
        "sourceProtocol": "tcp" # Bắt buộc TCP cho Docker
    }
    
    add_url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/config/paths/add/{path_name}"
    
    try:
        response = requests.post(add_url, json=payload, timeout=REQUEST_TIMEOUT)
        
        success = False
        if response.status_code == 200:
            success = True
        elif response.status_code == 400 and "already exists" in response.text.lower():
            # Nếu tồn tại rồi thì coi như thành công (hoặc update)
            # update_stream_in_mediamtx(path_name, payload) # Uncomment nếu muốn update
            success = True
            
        if success:
            # 🔥 IN LOG LINK WEBRTC RA ĐÂY 🔥
            webrtc_link = f"http://{PUBLIC_VIEWER_HOST}:{WEBRTC_PORT}/{path_name}"
            logger.info("="*50)
            logger.info(f"✅ MEDIA STREAM READY!")
            logger.info(f"🎥 Camera ID: {camera_id}")
            logger.info(f"🔗 WebRTC Link: {webrtc_link}")
            logger.info("="*50)
            return True
        else:
            logger.error(f"❌ Failed to add stream {path_name}: {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Error adding stream {path_name}: {e}")
        return False

def check_stream_health(camera_id: int) -> Dict[str, Any]:
    """
    Kiểm tra xem luồng video có thực sự đang chạy không.
    Gọi API MediaMTX để xem trạng thái 'ready'.
    """
    path_name = f"cam_{camera_id}"
    url = f"{MEDIAMTX_API_URL}/{MEDIAMTX_API_VERSION}/paths/get/{path_name}"
    
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        
        if response.status_code == 200:
            data = response.json()
            # MediaMTX trả về thông tin path, trong đó có trạng thái source
            # sourceReady: true nghĩa là camera đã kết nối và đang gửi video
            is_ready = data.get("sourceReady", False)
            
            status_msg = "🟢 ONLINE (Streaming)" if is_ready else "🟠 WAITING (No Source)"
            logger.info(f"Health Check {path_name}: {status_msg}")
            
            return {
                "exists": True,
                "ready": is_ready,
                "bytes_received": data.get("bytesReceived", 0)
            }
        else:
            logger.warning(f"Health Check {path_name}: 🔴 NOT FOUND")
            return {"exists": False, "ready": False}
            
    except Exception as e:
        logger.error(f"Error checking health for {path_name}: {e}")
        return {"exists": False, "ready": False, "error": str(e)}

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