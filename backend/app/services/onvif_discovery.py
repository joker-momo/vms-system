# backend/app/services/onvif_discovery.py
import logging
import time
from typing import List, Dict, Any

from wsdiscovery.discovery import ThreadedWSDiscovery as WSDiscovery

logger = logging.getLogger(__name__)

# Discovery configuration
DISCOVERY_TIMEOUT = 3  # seconds to wait for device responses


def discovery_onvif_devices() -> List[Dict[str, Any]]:
    """
    Discover ONVIF devices on the local network using WS-Discovery protocol.
    
    This method broadcasts a multicast probe and waits for ONVIF-compliant
    devices to respond. No IP range scanning is required.
    
    Returns:
        List of discovered devices with IP, manufacturer, and connection details
    """
    logger.info("Starting ONVIF device discovery via WS-Discovery")
    
    wsd = WSDiscovery()
    wsd.start()
    
    try:
        # Wait for devices to respond to discovery
        # searchServices() will automatically broadcast and wait
        logger.debug("Waiting for device responses...")
        time.sleep(DISCOVERY_TIMEOUT)
        
        found_devices = []
        
        # Process discovered services
        for service in wsd.searchServices():
            device_info = _process_discovered_service(service)
            if device_info:
                found_devices.append(device_info)
        
        # Remove duplicate IPs (a camera may respond with multiple services)
        unique_devices = {device['ip']: device for device in found_devices}.values()
        unique_devices_list = list(unique_devices)
        
        logger.info(f"Discovery completed. Found {len(unique_devices_list)} unique ONVIF devices")
        
        return unique_devices_list
        
    except Exception as e:
        logger.error(f"Error during ONVIF discovery: {e}")
        return []
        
    finally:
        wsd.stop()


def _process_discovered_service(service) -> Dict[str, Any] | None:
    """
    Process a discovered WS-Discovery service and extract device information.
    
    Args:
        service: WS-Discovery service object
        
    Returns:
        Device information dictionary or None if processing fails
    """
    try:
        # Get XAddrs (typically: http://192.168.1.64:80/onvif/device_service)
        xaddrs = service.getXAddrs()
        
        if not xaddrs:
            return None
        
        url = xaddrs[0]
        
        # Extract IP address from URL
        ip_address = _extract_ip_from_url(url)
        if not ip_address:
            return None
        
        # Extract manufacturer information from scopes
        manufacturer = _extract_manufacturer(service.getScopes())
        
        logger.debug(f"Discovered device: {ip_address} ({manufacturer})")
        
        return {
            "ip": ip_address,
            "manufacturer": manufacturer,
            "xaddr": url,
            "status": "new"
        }
        
    except Exception as e:
        logger.warning(f"Failed to process discovered service: {e}")
        return None


def _extract_ip_from_url(url: str) -> str | None:
    """
    Extract IP address from ONVIF service URL.
    
    Args:
        url: Service URL (e.g., http://192.168.1.64:80/onvif/device_service)
        
    Returns:
        IP address string or None if extraction fails
    """
    try:
        # Parse URL: http://192.168.1.64:80/... -> 192.168.1.64
        ip_address = url.split('//')[1].split(':')[0]
        return ip_address
    except (IndexError, AttributeError):
        logger.warning(f"Could not extract IP from URL: {url}")
        return None


def _extract_manufacturer(scopes: list) -> str:
    """
    Extract manufacturer information from ONVIF scopes.
    
    Args:
        scopes: List of scope URIs from WS-Discovery
        
    Returns:
        Manufacturer name or "Unknown" if not found
    """
    manufacturer = "Unknown"
    
    for scope in scopes:
        scope_str = str(scope)
        
        # Check for name scope
        if "onvif://www.onvif.org/name/" in scope_str:
            manufacturer = scope_str.split("/")[-1]
            break
        # Check for hardware scope
        elif "onvif://www.onvif.org/hardware/" in scope_str:
            manufacturer = scope_str.split("/")[-1]
            break
    
    return manufacturer
