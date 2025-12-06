# backend/app/models.py
from typing import Optional, Dict, Any

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field


class CameraBase(SQLModel):
    """Base camera model with shared fields"""
    name: str = Field(description="Camera display name")
    rtsp_url: str = Field(description="RTSP stream URL")
    
    # Connection Information
    ip_address: Optional[str] = Field(
        default=None,
        description="Camera IP address"
    )
    username: Optional[str] = Field(
        default=None,
        description="Camera authentication username"
    )
    password: Optional[str] = Field(
        default=None,
        description="Camera authentication password"
    )
    
    # AI Configuration (stored as JSON)
    ai_config: Dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column(JSONB),
        description="AI detection and analysis configuration"
    )
    
    # Status
    status: str = Field(
        default="offline",
        description="Camera status: online, offline, or error"
    )


class Camera(CameraBase, table=True):
    """Camera database model"""
    __tablename__ = "cameras"
    
    id: Optional[int] = Field(
        default=None,
        primary_key=True,
        description="Unique camera identifier"
    )


class CameraCreate(CameraBase):
    """Schema for creating a new camera"""
    pass


class CameraRead(CameraBase):
    """Schema for reading camera data"""
    id: int
