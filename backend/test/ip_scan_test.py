# backend/test/ip_scan_test.py
"""
Scan IP Camera trong mạng LAN bằng cách:
1. Quét dải IP trong subnet
2. Kiểm tra port ONVIF (80, 8000, 8080)
3. Thử kết nối ONVIF để xác nhận
"""

import socket
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
from onvif import ONVIFCamera
import time

# Các port ONVIF phổ biến
ONVIF_PORTS = [80, 8000, 8080, 8081]
TIMEOUT = 1  # Timeout cho mỗi kết nối (giây)

def get_local_ip():
    """Lấy IP của máy tính hiện tại"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except:
        return None

def check_port_open(ip, port, timeout=TIMEOUT):
    """Kiểm tra xem port có mở không"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((ip, port))
        sock.close()
        return result == 0
    except:
        return False

def try_onvif_connection(ip, port, username="admin", password="admin"):
    """Thử kết nối ONVIF để xác nhận là camera"""
    try:
        cam = ONVIFCamera(ip, port, username, password)
        devicemgmt = cam.create_devicemgmt_service()
        device_info = devicemgmt.GetDeviceInformation()
        
        return {
            'ip': ip,
            'port': port,
            'manufacturer': device_info.Manufacturer,
            'model': device_info.Model,
            'firmware': device_info.FirmwareVersion,
            'serial': device_info.SerialNumber,
            'status': 'success'
        }
    except Exception as e:
        return {
            'ip': ip,
            'port': port,
            'status': 'auth_required',
            'error': str(e)
        }

def scan_single_ip(ip_str):
    """Scan một IP để tìm camera"""
    results = []
    
    for port in ONVIF_PORTS:
        if check_port_open(ip_str, port):
            results.append({
                'ip': ip_str,
                'port': port,
                'status': 'open'
            })
    
    return results

def scan_network(subnet="192.168.1.0/24", max_workers=50):
    """
    Scan toàn bộ subnet để tìm camera
    
    Args:
        subnet: Dải IP cần scan (VD: "192.168.1.0/24")
        max_workers: Số thread đồng thời
    """
    print(f"\n🔍 BẮT ĐẦU SCAN MẠNG LAN: {subnet}")
    print("=" * 60)
    
    network = ipaddress.ip_network(subnet, strict=False)
    total_ips = network.num_addresses
    
    print(f"📊 Tổng số IP cần quét: {total_ips}")
    print(f"🧵 Số threads: {max_workers}")
    print(f"🔌 Ports ONVIF: {ONVIF_PORTS}")
    print(f"⏱️  Timeout: {TIMEOUT}s/port")
    print("=" * 60)
    print("⏳ Đang quét... (có thể mất 1-2 phút)\n")
    
    start_time = time.time()
    found_devices = []
    scanned = 0
    
    # Scan đồng thời nhiều IP
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Tạo tasks
        future_to_ip = {
            executor.submit(scan_single_ip, str(ip)): str(ip)
            for ip in network.hosts()
        }
        
        # Xử lý kết quả
        for future in as_completed(future_to_ip):
            scanned += 1
            ip = future_to_ip[future]
            
            # Hiển thị progress mỗi 10 IP
            if scanned % 10 == 0:
                progress = (scanned / total_ips) * 100
                print(f"⏳ Progress: {scanned}/{total_ips} ({progress:.1f}%)", end='\r')
            
            try:
                results = future.result()
                if results:
                    found_devices.extend(results)
                    print(f"✅ Tìm thấy: {ip:15s} - Ports: {[r['port'] for r in results]}")
            except Exception as e:
                pass
    
    elapsed = time.time() - start_time
    
    print("\n" + "=" * 60)
    print(f"✅ HOÀN TẤT! Tìm thấy {len(found_devices)} thiết bị trong {elapsed:.1f}s")
    print("=" * 60)
    
    return found_devices

def get_camera_details(ip, port, username, password):
    """Lấy thông tin chi tiết từ camera"""
    try:
        print(f"   🔌 Đang kết nối {ip}:{port}...")
        
        cam = ONVIFCamera(ip, port, username, password)
        
        # Device info
        devicemgmt = cam.create_devicemgmt_service()
        device_info = devicemgmt.GetDeviceInformation()
        
        print(f"   ✅ Kết nối thành công!")
        print(f"   📦 Model:        {device_info.Model}")
        print(f"   🏭 Manufacturer: {device_info.Manufacturer}")
        print(f"   🔢 Serial:       {device_info.SerialNumber}")
        print(f"   💿 Firmware:     {device_info.FirmwareVersion}")
        
        # RTSP URLs
        media = cam.create_media_service()
        profiles = media.GetProfiles()
        
        print(f"   📹 Số profiles:  {len(profiles)}")
        
        for idx, profile in enumerate(profiles, 1):
            try:
                stream_setup = {
                    'Stream': 'RTP-Unicast',
                    'Transport': {'Protocol': 'RTSP'}
                }
                uri_response = media.GetStreamUri({
                    'StreamSetup': stream_setup,
                    'ProfileToken': profile.token
                })
                
                profile_name = profile.Name if hasattr(profile, 'Name') else f"Profile {idx}"
                print(f"   📺 {profile_name}: {uri_response.Uri}")
                
            except Exception as e:
                print(f"   ⚠️ Không lấy được RTSP cho profile {idx}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Lỗi: {e}")
        return False

def main():
    print("\n" + "=" * 60)
    print("🎥 IP CAMERA SCANNER - Quét Camera trong LAN")
    print("=" * 60)
    
    # Tự động detect subnet
    local_ip = get_local_ip()
    if local_ip:
        # Tạo subnet /24 từ IP local (VD: 192.168.1.100 -> 192.168.1.0/24)
        ip_parts = local_ip.split('.')
        default_subnet = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.0/24"
        print(f"📍 IP máy bạn: {local_ip}")
        print(f"🌐 Subnet mặc định: {default_subnet}")
    else:
        default_subnet = "192.168.1.0/24"
        print(f"⚠️ Không detect được IP, dùng mặc định: {default_subnet}")
    
    # Hỏi subnet
    subnet_input = input(f"\n🔍 Nhập subnet cần scan (Enter = '{default_subnet}'): ").strip()
    subnet = subnet_input if subnet_input else default_subnet
    
    # Validate subnet
    try:
        ipaddress.ip_network(subnet, strict=False)
    except:
        print(f"❌ Subnet không hợp lệ: {subnet}")
        return
    
    # Bắt đầu scan
    devices = scan_network(subnet)
    
    if not devices:
        print("\n⚠️ Không tìm thấy thiết bị nào có port ONVIF mở.")
        print("💡 Gợi ý:")
        print("   - Kiểm tra camera có bật ONVIF không")
        print("   - Thử subnet khác (VD: 192.168.0.0/24)")
        print("   - Kiểm tra firewall")
        return
    
    # Hiển thị danh sách
    print("\n📋 DANH SÁCH THIẾT BỊ PHÁT HIỆN:")
    print("-" * 60)
    for idx, device in enumerate(devices, 1):
        print(f"📷 #{idx} - IP: {device['ip']:15s} | Port: {device['port']}")
    print("-" * 60)
    
    # Hỏi có muốn lấy thông tin chi tiết
    get_details = input("\n🔍 Lấy thông tin chi tiết ONVIF? (y/n): ").strip().lower()
    
    if get_details != 'y':
        print("✅ Hoàn tất!")
        return
    
    # Nhập credentials
    print("\n💡 Nhập thông tin xác thực ONVIF:")
    username = input("👤 Username (mặc định 'admin'): ").strip() or "admin"
    password = input("🔑 Password: ").strip() or "admin"
    
    # Lấy thông tin chi tiết
    print("\n" + "=" * 60)
    print("🔌 ĐANG KẾT NỐI VÀ LẤY THÔNG TIN CHI TIẾT...")
    print("=" * 60)
    
    for idx, device in enumerate(devices, 1):
        print(f"\n📷 CAMERA #{idx}")
        print(f"   🌐 IP: {device['ip']}")
        print(f"   🔌 Port: {device['port']}")
        
        get_camera_details(device['ip'], device['port'], username, password)
        print("-" * 60)
    
    print(f"\n✅ HOÀN TẤT! Đã quét {len(devices)} thiết bị.")

if __name__ == "__main__":
    main()

