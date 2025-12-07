# 🍌 Hệ thống nhận diện độ chín chuối

Ứng dụng web sử dụng YOLO để nhận diện độ chín của chuối trong nông nghiệp.

## ✨ Tính năng

- 📤 **Upload ảnh**: Tải ảnh lên và nhận diện độ chín
- 📷 **Webcam trực tiếp**: Sử dụng webcam để chụp và nhận diện real-time
- 🎯 **Nhận diện 3 mức độ chín**: 
  - 🟢 Chưa chín (Unripe)
  - 🟡 Chín (Ripe)
  - 🟤 Chín quá (Overripe)
- 📊 **Thống kê kết quả**: Hiển thị số lượng từng loại được phát hiện

## 🚀 Cài đặt

1. Cài đặt các thư viện cần thiết:
```bash
pip install -r requirements.txt
```

2. Đảm bảo file `best.pt` (model YOLO đã huấn luyện) có trong thư mục dự án

## 💻 Chạy ứng dụng

```bash
python app.py
```

Sau đó mở trình duyệt và truy cập: `http://127.0.0.1:5000`


```

## 🎯 Sử dụng

### Upload ảnh
1. Chọn tab "📤 Upload Ảnh"
2. Nhấp vào vùng upload hoặc kéo thả ảnh
3. Nhấn nút "🔍 Nhận diện"
4. Xem kết quả và thống kê

### Webcam
1. Chọn tab "📷 Webcam"
2. Nhấn "🎥 Bật Webcam" (cho phép trình duyệt truy cập camera)
3. Đặt chuối trước camera
4. Nhấn "📸 Chụp & Nhận diện"
5. Xem kết quả

## 📝 Lưu ý

- Ứng dụng chạy local, không cần hosting công khai
- Yêu cầu webcam nếu sử dụng tính năng webcam
- Model sử dụng confidence threshold 0.5 (có thể điều chỉnh trong `app.py`)

## 🔧 Công nghệ sử dụng

- **Flask**: Web framework
- **YOLO (Ultralytics)**: Object detection model
- **OpenCV**: Xử lý ảnh
- **HTML/CSS/JavaScript**: Frontend