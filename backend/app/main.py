# backend/app/main.py
import logging
import time
from contextlib import asynccontextmanager
from typing import List

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session, select

from app.core.db import get_session, init_db, engine
from app.models import Camera, CameraCreate, CameraRead
from app.services.media import add_stream_to_mediamtx, check_stream_health, remove_stream_from_mediamtx
from app.services.onvif_discovery import discovery_onvif_devices
from app.services.onvif_service import get_rtsp_url_from_camera

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Request/Response Models
class BatchAddRequest(BaseModel):
    """Request model for batch adding cameras"""
    ips: List[str]
    username: str
    password: str
    port: int = 80


class BatchAddResponse(BaseModel):
    """Response model for batch add operation"""
    message: str
    status: str
    camera_count: int

class CameraStatusUpdate(BaseModel):
    status: str  # online, offline, maintenance, error

# ============================================================================
# Startup Functions
# ============================================================================

def restore_all_streams() -> None:
    """
    Restore all camera streams to MediaMTX on startup.
    
    This function is called during application startup to re-register
    all active cameras with MediaMTX after a restart.
    """
    try:
        with Session(engine) as session:
            # Get all cameras from database
            cameras = session.exec(select(Camera)).all()
            
            if not cameras:
                logger.info("No cameras found in database to restore")
                return
            
            logger.info(f"Found {len(cameras)} cameras in database")
            
            success_count = 0
            fail_count = 0
            
            for camera in cameras:
                try:
                    # Only restore online cameras with valid RTSP URLs
                    if camera.rtsp_url and camera.status == "online":
                        logger.info(
                            f"Restoring stream for camera {camera.id}: "
                            f"{camera.name} ({camera.ip_address})"
                        )
                        
                        if add_stream_to_mediamtx(camera.id, camera.rtsp_url):
                            success_count += 1
                        else:
                            fail_count += 1
                            logger.warning(f"Failed to restore stream for camera {camera.id}")
                    else:
                        logger.debug(
                            f"Skipping camera {camera.id}: "
                            f"status={camera.status}, has_rtsp={bool(camera.rtsp_url)}"
                        )
                        
                except Exception as e:
                    fail_count += 1
                    logger.error(f"Error restoring stream for camera {camera.id}: {e}")
            
            logger.info(
                f"Stream restoration completed. "
                f"Success: {success_count}, Failed: {fail_count}"
            )
            
    except Exception as e:
        logger.error(f"Error during stream restoration: {e}")


# Application Lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: Initialize database and restore streams on startup"""
    # 1. Initialize database
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized successfully")
    
    # 2. Wait for MediaMTX to be ready
    logger.info("Waiting for MediaMTX service to be ready...")
    time.sleep(3)  # Give MediaMTX time to start
    
    # 3. Restore all camera streams to MediaMTX
    logger.info("Restoring camera streams to MediaMTX...")
    restore_all_streams()
    
    yield
    
    logger.info("Application shutdown")


# FastAPI Application
app = FastAPI(
    title="VMS Core API",
    description="Video Management System Core API",
    version="1.0.0",
    lifespan=lifespan
)


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/", tags=["Health"])
def read_root():
    """Health check endpoint"""
    return {"message": "VMS System Ready", "db": "Connected"}

@app.get("/cameras/{camera_id}/health", tags=["Cameras"])
def get_camera_health(camera_id: int):
    """Kiểm tra camera có đang phát hình không"""
    status = check_stream_health(camera_id)
    return status

@app.post(
    "/cameras",
    response_model=CameraRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Cameras"]
)
def create_camera(
    camera: CameraCreate,
    session: Session = Depends(get_session)
):
    """Create a new camera and start streaming"""
    try:
        # 1. Lưu vào Database
        db_camera = Camera.model_validate(camera)
        session.add(db_camera)
        session.commit()
        session.refresh(db_camera)
        
        # 2. 👇 BỔ SUNG: Kích hoạt luồng sang MediaMTX ngay lập tức 👇
        if db_camera.rtsp_url:
            logger.info(f"Registering stream for new camera: {db_camera.name}")
            try:
                # Gọi service để thêm luồng vào MediaMTX
                success = add_stream_to_mediamtx(db_camera.id, db_camera.rtsp_url)
                if not success:
                    logger.warning("Camera created but failed to start stream on MediaMTX")
            except Exception as stream_err:
                logger.error(f"Error starting stream: {stream_err}")
                # Không raise lỗi ở đây để vẫn trả về thông tin camera đã tạo
        
        logger.info(f"Camera created successfully: {db_camera.name} ({db_camera.ip_address})")
        return db_camera

    except Exception as e:
        logger.error(f"Error creating camera: {e}")
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create camera"
        )


@app.get("/cameras", response_model=List[CameraRead], tags=["Cameras"])
def read_cameras(session: Session = Depends(get_session)):
    """Get all cameras"""
    cameras = session.exec(select(Camera)).all()
    logger.info(f"Retrieved {len(cameras)} cameras")
    return cameras

@app.patch("/cameras/{camera_id}/status", response_model=CameraRead, tags=["Cameras"])
def update_camera_status(
    camera_id: int, 
    status_update: CameraStatusUpdate,
    session: Session = Depends(get_session)
):
    """
    Cập nhật trạng thái Camera và đồng bộ với MediaMTX.
    - Nếu set 'offline': Ngắt luồng.
    - Nếu set 'online': Bật lại luồng.
    """
    # 1. Tìm camera trong DB
    camera = session.get(Camera, camera_id)
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    
    old_status = camera.status
    new_status = status_update.status.lower() # Chuẩn hóa chữ thường
    
    # 2. Cập nhật DB
    camera.status = new_status
    session.add(camera)
    session.commit()
    session.refresh(camera)
    
    logger.info(f"🔄 Updating Camera {camera_id} status: {old_status} -> {new_status}")

    # 3. Xử lý logic đồng bộ MediaMTX (Side Effects)
    try:
        if new_status == "online":
            # Nếu bật Online -> Gọi MediaMTX add stream
            if camera.rtsp_url:
                add_stream_to_mediamtx(camera.id, camera.rtsp_url)
            else:
                logger.warning(f"Camera {camera_id} set to Online but has no RTSP URL")
                
        elif new_status in ["offline", "maintenance", "error"]:
            # Nếu tắt -> Gọi MediaMTX xóa stream để đỡ tốn tài nguyên
            remove_stream_from_mediamtx(camera.id)
            
    except Exception as e:
        logger.error(f"Failed to sync status with MediaMTX: {e}")
        # Không raise lỗi ở đây để việc update DB vẫn thành công
        
    return camera


@app.get("/cameras/scan", tags=["Cameras"])
def scan_network():
    """Scan network for ONVIF devices"""
    logger.info("Starting network scan for ONVIF devices...")
    try:
        devices = discovery_onvif_devices()
        logger.info(f"Network scan completed. Found {len(devices)} devices")
        return devices
    except Exception as e:
        logger.error(f"Error during network scan: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to scan network"
        )


@app.post(
    "/cameras/batch-add",
    response_model=BatchAddResponse,
    tags=["Cameras"]
)
async def batch_add_cameras(
    req: BatchAddRequest,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    """
    Add multiple cameras in batch mode.
    Processing is done in the background to avoid blocking the request.
    """
    logger.info(f"Received batch add request for {len(req.ips)} cameras")
    
    background_tasks.add_task(
        process_batch_cameras,
        req.ips,
        req.username,
        req.password,
        req.port,
        session
    )
    
    return BatchAddResponse(
        message=f"Processing {len(req.ips)} cameras in background",
        status="processing",
        camera_count=len(req.ips)
    )


@app.post("/cameras/restore-streams", tags=["Cameras"])
def restore_streams_endpoint():
    """
    Manually trigger restoration of all camera streams to MediaMTX.
    Useful after MediaMTX restart or connection issues.
    """
    logger.info("Manual stream restoration triggered via API")
    
    try:
        restore_all_streams()
        return {
            "message": "Stream restoration completed",
            "status": "success"
        }
    except Exception as e:
        logger.error(f"Error during manual stream restoration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to restore streams: {str(e)}"
        )


# ============================================================================
# Background Task Functions
# ============================================================================

def process_batch_cameras(
    ips: List[str],
    username: str,
    password: str,
    port: int,
    db_session: Session
):
    """
    Process batch camera addition in background.
    
    Args:
        ips: List of camera IP addresses
        username: Camera username
        password: Camera password
        port: Camera port
        db_session: Database session
    """
    success_count = 0
    fail_count = 0
    
    logger.info(f"Starting batch processing for {len(ips)} cameras")
    
    for ip in ips:
        try:
            # Check if camera already exists
            existing_camera = db_session.exec(
                select(Camera).where(Camera.ip_address == ip)
            ).first()
            
            if existing_camera:
                logger.warning(f"Camera with IP {ip} already exists, skipping")
                continue
            
            # Attempt to connect and get RTSP URL
            probe_result = get_rtsp_url_from_camera(ip, port, username, password)
            
            if probe_result['status'] == 'success':
                main_rtsp = list(probe_result['profiles'].values())[0]
                
                # Create new camera record
                new_camera = Camera(
                    name=f"Camera {ip}",
                    ip_address=ip,
                    username=username,
                    password=password,
                    rtsp_url=main_rtsp,
                    status="online"
                )
                
                db_session.add(new_camera)
                db_session.commit()
                db_session.refresh(new_camera)
                
                # Register stream with MediaMTX
                add_stream_to_mediamtx(new_camera.id, main_rtsp)
                
                success_count += 1
                logger.info(f"Successfully added camera {ip}")
            else:
                fail_count += 1
                logger.error(f"Failed to connect to camera {ip}: Authentication or network error")
                
        except Exception as e:
            fail_count += 1
            logger.error(f"Error processing camera {ip}: {e}")
            db_session.rollback()
    
    logger.info(f"Batch processing completed. Success: {success_count}, Failed: {fail_count}")