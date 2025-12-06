# backend/app/core/__init__.py
"""
VMS Core Package

This package contains core system components:
- Database configuration and session management
"""

from .db import engine, get_session, init_db

__all__ = [
    "engine",
    "get_session",
    "init_db",
]

