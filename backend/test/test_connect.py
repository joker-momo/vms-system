# backend/test/test_connect.py
from onvif import ONVIFCamera
import os
import sys

# Mẹo fix lỗi không tìm thấy file wsdl trên Mac/Linux
# Tìm đường dẫn thư viện onvif trong venv để trỏ wsdl directory
def get_wsdl_path():
    # Lấy đường dẫn nơi cài đặt thư viện onvif
    import onvif
    lib_path = os.path.dirname(onvif.__file__)
    wsdl_path = os.path.join(lib_path, 'wsdl')
    return wsdl_path

def test_onvif_connection(ip, port, user, password):
    print(f"🔌 Đang thử kết nối đến {ip}:{port}...")
    
    try:
        # Khởi tạo kết nối
        # wsdl_dir là tham số quan trọng để tránh lỗi "No such file or directory"
        mycam = ONVIFCamera(ip, port, user, password, wsdl_dir=get_wsdl_path())
        
        # Gọi hàm lấy thông tin thiết bị (Device Information)
        # Đây là bước Hello World của ONVIF
        resp = mycam.devicemgmt.GetDeviceInformation()
        
        print("\n✅ KẾT NỐI THÀNH CÔNG!")
        print("-------------------------------------")
        print(f"🔹 Hãng sản xuất: {resp.Manufacturer}")
        print(f"🔹 Model:         {resp.Model}")
        print(f"🔹 Firmware Ver:  {resp.FirmwareVersion}")
        print(f"🔹 Serial Number: {resp.SerialNumber}")
        print("-------------------------------------")
        
        # Thử lấy profiles (để ra link RTSP)
        media = mycam.create_media_service()
        profiles = media.GetProfiles()
        print(f"🔹 Số lượng Profiles (Luồng): {len(profiles)}")
        for p in profiles:
            print(f"   - Profile Name: {p.Name} (Token: {p.token})")

    except Exception as e:
        print(f"\n❌ KẾT NỐI THẤT BẠI TẠI PORT {port}")
        print(f"Lỗi: {e}")
        print("👉 Gợi ý: Thử đổi port khác (80, 8000, 8080, 8899, 5000)")

if __name__ == "__main__":
    # THÔNG TIN TỪ LINK RTSP CỦA BẠN
    IP = "192.168.1.74"
    USER = "admin"
    PASS = "WFMUZI"
    
    # Port ONVIF thường KHÁC Port RTSP (554). 
    # Hãy thử lần lượt các port phổ biến:
    ONVIF_PORT = 80 
    
    test_onvif_connection(IP, ONVIF_PORT, USER, PASS)