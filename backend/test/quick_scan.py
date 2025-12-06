# backend/test/quick_scan.py
"""
Quick scan - Chạy nhanh không cần nhập input
"""

import socket
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import sys

ONVIF_PORTS = [80, 8000, 8080, 8081]
TIMEOUT = 1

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
    """Scan toàn bộ subnet để tìm camera"""
    print(f"\n🔍 BẮT ĐẦU SCAN MẠNG LAN: {subnet}")
    print("=" * 60)
    
    network = ipaddress.ip_network(subnet, strict=False)
    total_ips = network.num_addresses - 2  # Trừ network và broadcast
    
    print(f"📊 Tổng số IP cần quét: {total_ips}")
    print(f"🧵 Số threads: {max_workers}")
    print(f"🔌 Ports ONVIF: {ONVIF_PORTS}")
    print(f"⏱️  Timeout: {TIMEOUT}s/port")
    print("=" * 60)
    print("⏳ Đang quét...\n")
    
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
            
            # Hiển thị progress mỗi 20 IP
            if scanned % 20 == 0:
                progress = (scanned / total_ips) * 100
                print(f"⏳ Progress: {scanned}/{total_ips} ({progress:.1f}%)")
            
            try:
                results = future.result()
                if results:
                    found_devices.extend(results)
                    ports = [r['port'] for r in results]
                    print(f"✅ Tìm thấy: {ip:15s} - Ports: {ports}")
            except Exception as e:
                pass
    
    elapsed = time.time() - start_time
    
    print("\n" + "=" * 60)
    print(f"✅ HOÀN TẤT!")
    print(f"   🎯 Tìm thấy: {len(found_devices)} thiết bị")
    print(f"   ⏱️  Thời gian: {elapsed:.1f}s")
    print("=" * 60)
    
    return found_devices

def main():
    print("\n" + "=" * 60)
    print("🎥 IP CAMERA QUICK SCANNER")
    print("=" * 60)
    
    # Tự động detect subnet
    local_ip = get_local_ip()
    if local_ip:
        ip_parts = local_ip.split('.')
        subnet = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}.0/24"
        print(f"📍 IP máy bạn: {local_ip}")
        print(f"🌐 Subnet: {subnet}")
    else:
        subnet = "192.168.1.0/24"
        print(f"⚠️ Không detect được IP, dùng mặc định: {subnet}")
    
    # Cho phép override subnet qua command line
    if len(sys.argv) > 1:
        subnet = sys.argv[1]
        print(f"🔄 Override subnet: {subnet}")
    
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
        print("\n💡 Gợi ý:")
        print("   - Kiểm tra camera có bật ONVIF không")
        print("   - Thử subnet khác: python3 quick_scan.py 192.168.0.0/24")
        print("   - Kiểm tra firewall")
        return
    
    # Hiển thị tổng kết
    print("\n📋 DANH SÁCH THIẾT BỊ PHÁT HIỆN:")
    print("-" * 60)
    
    # Group by IP
    devices_by_ip = {}
    for device in devices:
        ip = device['ip']
        if ip not in devices_by_ip:
            devices_by_ip[ip] = []
        devices_by_ip[ip].append(device['port'])
    
    for idx, (ip, ports) in enumerate(devices_by_ip.items(), 1):
        print(f"📷 #{idx:2d} - IP: {ip:15s} | Ports: {ports}")
    
    print("-" * 60)
    print(f"\n✅ Hoàn tất! Tìm thấy {len(devices_by_ip)} thiết bị có port ONVIF mở.")
    print("\n💡 Để lấy thông tin chi tiết, chạy: python3 ip_scan_test.py")

if __name__ == "__main__":
    main()

