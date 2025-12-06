# backend/test/scan_test.py
from wsdiscovery.discovery import ThreadedWSDiscovery as WSDiscovery
from onvif import ONVIFCamera
import time

def extract_ip_from_url(url):
    """Trích xuất IP từ URL: http://192.168.1.64:80/... -> 192.168.1.64"""
    try:
        return url.split('//')[1].split(':')[0]
    except:
        return None

def get_camera_details(ip, port, username, password):
    """Kết nối ONVIF và lấy thông tin chi tiết camera"""
    try:
        print(f"   🔌 Đang kết nối ONVIF {ip}:{port}...")
        
        # Tạo kết nối ONVIF
        cam = ONVIFCamera(ip, port, username, password)
        
        # 1. Lấy Device Information
        devicemgmt = cam.create_devicemgmt_service()
        device_info = devicemgmt.GetDeviceInformation()
        
        print(f"   ✅ Kết nối thành công!")
        print(f"   📦 Model:        {device_info.Model}")
        print(f"   🏭 Manufacturer: {device_info.Manufacturer}")
        print(f"   🔢 Serial:       {device_info.SerialNumber}")
        print(f"   💿 Firmware:     {device_info.FirmwareVersion}")
        
        # 2. Lấy Media Profiles và RTSP URLs
        media = cam.create_media_service()
        profiles = media.GetProfiles()
        
        print(f"   📹 Số profiles:  {len(profiles)}")
        
        for idx, profile in enumerate(profiles, 1):
            try:
                # Lấy RTSP URL cho profile này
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
                print(f"   ⚠️ Không lấy được RTSP cho profile {idx}: {e}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Lỗi kết nối: {e}")
        return False

def test_scan():
    print("\n📡 ĐANG QUÉT MẠNG LAN TÌM CAMERA (WS-Discovery)...")
    print("=======================================================")
    
    # 1. Khởi tạo module quét
    wsd = WSDiscovery()
    
    # 2. Bắt đầu quét
    wsd.start()
    
    # 3. Chờ 3 giây để các camera có thời gian trả lời
    print("⏳ Đang chờ phản hồi (3s)...")
    time.sleep(3)
    
    # 4. Lấy danh sách dịch vụ đã tìm thấy
    services = wsd.searchServices()
    
    print(f"✅ Đã tìm thấy: {len(services)} thiết bị.")
    print("=======================================================\n")

    if len(services) == 0:
        print("⚠️ Không tìm thấy thiết bị nào.")
        print("👉 Lưu ý: Lỗi 'OSError [Errno 22]' trên Mac là bình thường, đừng lo.")
        print("👉 Đảm bảo Mac và Camera đang chung Wifi/LAN.")
        wsd.stop()
        return

    # Thu thập thông tin cơ bản trước
    camera_list = []
    for service in services:
        xaddrs = service.getXAddrs()
        if not xaddrs:
            continue
            
        url = xaddrs[0]
        ip = extract_ip_from_url(url)
        
        if not ip:
            continue
        
        # Lấy tên hãng từ Scopes
        manufacturer = "Unknown"
        try:
            scopes = service.getScopes()
            for scope in scopes:
                scope_str = str(scope)
                if "name" in scope_str or "hardware" in scope_str:
                    manufacturer = scope_str.split("/")[-1]
                    break
        except:
            pass
        
        camera_list.append({
            'ip': ip,
            'url': url,
            'manufacturer': manufacturer
        })
    
    # Hiển thị danh sách camera đã tìm thấy
    print("📋 DANH SÁCH CAMERA ĐƯỢC TÌM THẤY:")
    print("-------------------------------------------------------")
    for idx, cam in enumerate(camera_list, 1):
        print(f"📷 #{idx} - IP: {cam['ip']:15s} | Hãng: {cam['manufacturer']}")
    print("-------------------------------------------------------\n")
    
    # Hỏi có muốn lấy thông tin chi tiết không
    get_details = input("🔍 Lấy thông tin chi tiết? (y/n, mặc định 'n'): ").strip().lower()
    
    if get_details != 'y':
        print("✅ Hoàn tất quét!")
        wsd.stop()
        return
    
    # Hỏi username/password để kết nối chi tiết
    print("\n💡 Nhập thông tin xác thực để kết nối ONVIF:")
    username = input("👤 Username (mặc định 'admin'): ").strip() or "admin"
    password = input("🔑 Password: ").strip()
    port = input("🔌 Port (mặc định '80'): ").strip() or "80"
    port = int(port)
    
    print("\n=======================================================")
    print("🔌 ĐANG KẾT NỐI VÀ LẤY THÔNG TIN CHI TIẾT...")
    print("=======================================================")

    # Kết nối và lấy thông tin chi tiết
    for idx, cam in enumerate(camera_list, 1):
        print(f"\n📷 CAMERA #{idx}")
        print(f"   🌐 IP Address:   {cam['ip']}")
        print(f"   🏷️  Manufacturer: {cam['manufacturer']}")
        print(f"   🔗 XAddr URL:    {cam['url']}")
        
        # Kết nối và lấy thông tin chi tiết
        get_camera_details(cam['ip'], port, username, password)
        
        print("-------------------------------------------------------")
    
    # 5. Dừng quét
    wsd.stop()
    
    print(f"\n✅ Hoàn tất! Đã quét {len(camera_list)} camera và lấy thông tin chi tiết.")

if __name__ == "__main__":
    test_scan()