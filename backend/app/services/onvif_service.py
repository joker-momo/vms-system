# backend/app/services/onvif_service.py
import logging
from typing import Dict, Any

from onvif import ONVIFCamera
from zeep.exceptions import Fault

logger = logging.getLogger(__name__)


def get_rtsp_url_from_camera(
    ip: str,
    port: int,
    username: str,
    password: str
) -> Dict[str, Any]:
    """
    Connect to ONVIF camera and retrieve RTSP stream URLs.
    
    Args:
        ip: Camera IP address
        port: Camera ONVIF port (usually 80 or 8000)
        username: Camera username
        password: Camera password
        
    Returns:
        Dictionary containing:
            - status: 'success' or 'error'
            - profiles: Dictionary of profile names to RTSP URLs (if successful)
            - error: Error message (if failed)
    """
    try:
        logger.info(f"Connecting to ONVIF camera at {ip}:{port}")
        
        # Create ONVIF camera instance
        camera = ONVIFCamera(ip, port, username, password)
        
        # Get media service
        media_service = camera.create_media_service()
        
        # Get all available profiles
        profiles = media_service.GetProfiles()
        
        if not profiles:
            logger.warning(f"No profiles found for camera {ip}")
            return {
                'status': 'error',
                'error': 'No media profiles available'
            }
        
        # Extract RTSP URLs for each profile
        rtsp_urls = {}
        
        for profile in profiles:
            try:
                # Get stream URI for this profile
                stream_setup = {
                    'Stream': 'RTP-Unicast',
                    'Transport': {'Protocol': 'RTSP'}
                }
                
                uri_response = media_service.GetStreamUri({
                    'StreamSetup': stream_setup,
                    'ProfileToken': profile.token
                })
                
                rtsp_url = uri_response.Uri
                profile_name = profile.Name if hasattr(profile, 'Name') else profile.token
                
                rtsp_urls[profile_name] = rtsp_url
                logger.debug(f"Found profile '{profile_name}': {rtsp_url}")
                
            except Exception as e:
                logger.warning(f"Could not get stream URI for profile {profile.token}: {e}")
                continue
        
        if not rtsp_urls:
            logger.error(f"Failed to retrieve any RTSP URLs from camera {ip}")
            return {
                'status': 'error',
                'error': 'Could not retrieve RTSP URLs'
            }
        
        logger.info(f"Successfully retrieved {len(rtsp_urls)} RTSP URLs from camera {ip}")
        
        return {
            'status': 'success',
            'profiles': rtsp_urls
        }
        
    except Fault as e:
        logger.error(f"ONVIF authentication failed for camera {ip}: {e}")
        return {
            'status': 'error',
            'error': 'Authentication failed'
        }
        
    except ConnectionError as e:
        logger.error(f"Connection error for camera {ip}: {e}")
        return {
            'status': 'error',
            'error': 'Connection failed'
        }
        
    except Exception as e:
        logger.error(f"Unexpected error connecting to camera {ip}: {e}")
        return {
            'status': 'error',
            'error': str(e)
        }

