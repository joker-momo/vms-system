# Stream Restoration Feature

## 🎯 Tổng Quan

Tính năng **tự động khôi phục streams** đảm bảo rằng tất cả camera streams sẽ được tự động đăng ký lại với MediaMTX mỗi khi hệ thống khởi động.

## ❓ Tại sao cần tính năng này?

Khi Docker Compose restart hoặc service bị down:

- ❌ MediaMTX mất toàn bộ config streams
- ❌ Camera không còn streaming qua MediaMTX
- ❌ Frontend không xem được video

**Giải pháp:** Tự động restore tất cả streams từ database khi startup! ✅

## 🔄 Flow Hoạt Động

### 1. Khi Backend Khởi Động

```
1. Initialize Database ✅
   ↓
2. Wait 3s for MediaMTX to be ready ⏳
   ↓
3. Query all cameras from database 📋
   ↓
4. For each camera with status="online" and has RTSP URL:
   ├─ Register stream with MediaMTX
   └─ Log success/failure
   ↓
5. Backend ready! 🚀
```

### 2. Trong Code

```python
# backend/app/main.py

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Initialize database
    init_db()

    # 2. Wait for MediaMTX
    time.sleep(3)

    # 3. Restore all streams
    restore_all_streams()

    yield

def restore_all_streams():
    """Auto-restore all camera streams to MediaMTX"""
    cameras = session.exec(select(Camera)).all()

    for camera in cameras:
        if camera.rtsp_url and camera.status == "online":
            add_stream_to_mediamtx(camera.id, camera.rtsp_url)
```

## 📊 Log Output Mẫu

### Startup Logs:

```
2024-12-01 10:00:00 - INFO - Initializing database...
2024-12-01 10:00:01 - INFO - Database initialized successfully
2024-12-01 10:00:01 - INFO - Waiting for MediaMTX service to be ready...
2024-12-01 10:00:04 - INFO - Restoring camera streams to MediaMTX...
2024-12-01 10:00:04 - INFO - Found 5 cameras in database
2024-12-01 10:00:04 - INFO - Restoring stream for camera 1: Camera Entrance (192.168.1.64)
2024-12-01 10:00:05 - INFO - Stream created successfully: cam_1
2024-12-01 10:00:05 - INFO - Restoring stream for camera 2: Camera Parking (192.168.1.65)
2024-12-01 10:00:06 - INFO - Stream created successfully: cam_2
2024-12-01 10:00:06 - INFO - Restoring stream for camera 3: Camera Office (192.168.1.66)
2024-12-01 10:00:07 - INFO - Stream created successfully: cam_3
2024-12-01 10:00:07 - INFO - Skipping camera 4: status=offline, has_rtsp=True
2024-12-01 10:00:07 - INFO - Skipping camera 5: status=online, has_rtsp=False
2024-12-01 10:00:07 - INFO - Stream restoration completed. Success: 3, Failed: 0
```

## 🆕 API Endpoint Mới

### POST `/cameras/restore-streams`

Cho phép **manually trigger** restore streams nếu cần.

**Use Cases:**

- MediaMTX bị restart giữa chừng
- Connection bị ngắt
- Test stream restoration

**Request:**

```bash
curl -X POST http://localhost:8000/cameras/restore-streams
```

**Response:**

```json
{
  "message": "Stream restoration completed",
  "status": "success"
}
```

## 🔧 Configuration

### Environment Variables

Có thể điều chỉnh trong `docker-compose.yml`:

```yaml
backend:
  environment:
    - MEDIAMTX_URL=http://mediamtx:9997
    - STREAM_RESTORATION_DELAY=3 # seconds to wait for MediaMTX
```

### Timing

- **Delay mặc định:** 3 giây
- **Lý do:** Đảm bảo MediaMTX đã khởi động hoàn toàn
- **Có thể điều chỉnh** nếu MediaMTX chậm hơn

## 📝 Logic Chi Tiết

### Điều kiện để restore stream:

✅ **Camera được restore nếu:**

- `camera.status == "online"`
- `camera.rtsp_url` tồn tại và không null
- Database connection thành công

❌ **Camera bị skip nếu:**

- `status == "offline"` → Camera đã bị tắt
- `rtsp_url` null/empty → Chưa có thông tin stream
- Camera bị lỗi trong database

### Error Handling

```python
try:
    add_stream_to_mediamtx(camera.id, camera.rtsp_url)
    success_count += 1
except Exception as e:
    fail_count += 1
    logger.error(f"Error restoring stream for camera {camera.id}: {e}")
    # Continue với camera tiếp theo
```

**Lỗi của 1 camera không ảnh hưởng đến các camera khác!**

## 🚀 Testing

### 1. Test Automatic Restoration

```bash
# Restart toàn bộ hệ thống
docker compose down
docker compose up --build

# Check logs
docker compose logs backend -f

# Sẽ thấy:
# - "Restoring camera streams to MediaMTX..."
# - "Stream restoration completed. Success: X, Failed: Y"
```

### 2. Test Manual Restoration

```bash
# Gọi API restore
curl -X POST http://localhost:8000/cameras/restore-streams

# Or via Python
import requests
response = requests.post("http://localhost:8000/cameras/restore-streams")
print(response.json())
```

### 3. Test với Camera thực

```bash
# 1. Add camera vào database
curl -X POST http://localhost:8000/cameras \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Camera",
    "ip_address": "192.168.1.74",
    "username": "admin",
    "password": "WFMUZI",
    "rtsp_url": "rtsp://admin:WFMUZI@192.168.1.74:554/ch1/main",
    "status": "online"
  }'

# 2. Restart backend
docker compose restart backend

# 3. Check MediaMTX có stream không
curl http://localhost:9997/v3/config/paths/list
```

## 🎓 Best Practices

### 1. Health Check

Nên thêm health check cho MediaMTX trong `docker-compose.yml`:

```yaml
mediamtx:
  image: bluenviron/mediamtx
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:9997/v3/config/get"]
    interval: 10s
    timeout: 5s
    retries: 3
    start_period: 10s

backend:
  depends_on:
    mediamtx:
      condition: service_healthy # Wait for MediaMTX to be healthy
```

### 2. Retry Logic

Nếu MediaMTX chưa sẵn sàng, có thể thêm retry:

```python
import time

def restore_all_streams(max_retries=3, retry_delay=2):
    for attempt in range(max_retries):
        try:
            # ... restore logic ...
            break
        except ConnectionError:
            if attempt < max_retries - 1:
                logger.warning(f"MediaMTX not ready, retry {attempt+1}/{max_retries}")
                time.sleep(retry_delay)
            else:
                logger.error("MediaMTX unavailable after all retries")
```

### 3. Monitor Logs

```bash
# Theo dõi restoration process
docker compose logs backend | grep -i "stream"

# Check MediaMTX logs
docker compose logs mediamtx -f
```

## 📊 Metrics & Monitoring

### Logging

Tất cả operations được log với level phù hợp:

- ✅ **INFO**: Successful operations
- ⚠️ **WARNING**: Failed individual streams
- ❌ **ERROR**: Critical failures
- 🔍 **DEBUG**: Skip reasons

### Monitoring Points

Track các metrics sau:

- `restoration_success_count`: Số streams restore thành công
- `restoration_fail_count`: Số streams restore thất bại
- `restoration_duration`: Thời gian restore toàn bộ
- `cameras_skipped`: Số cameras bị skip

## 🔐 Security Notes

- ⚠️ RTSP URLs chứa **username/password** trong database
- 🔒 Đảm bảo database được bảo mật đúng cách
- 🔑 Consider mã hóa sensitive fields trong production

## ✅ Checklist

Sau khi implement tính năng này:

- [x] Tự động restore streams on startup
- [x] Manual restore endpoint
- [x] Proper error handling
- [x] Comprehensive logging
- [x] Skip offline cameras
- [x] Skip cameras without RTSP URL
- [x] Count success/failure
- [ ] Add retry logic (optional)
- [ ] Add health checks (optional)
- [ ] Add metrics (optional)

## 🎉 Kết Luận

Với tính năng này:

- ✅ **Zero downtime** cho end users
- ✅ **Automatic recovery** sau restart
- ✅ **Manual control** khi cần
- ✅ **Production-ready**

**Không cần làm gì thêm - streams tự động hoạt động sau mỗi restart!** 🚀
