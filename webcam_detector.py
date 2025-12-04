import cv2
from ultralytics import YOLO

# 1. Khởi tạo mô hình
# Tải trọng số đã huấn luyện. Đảm bảo file 'best.pt' nằm trong cùng thư mục
model = YOLO('best.pt') 

# 2. Kết nối với Webcam
# (0) thường là camera mặc định của máy tính. Nếu bạn dùng camera ngoài, có thể là (1) hoặc (2)
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("Lỗi: Không thể truy cập webcam. Vui lòng kiểm tra camera.")
    exit()

cv2.namedWindow("YOLOv8 Nhan Dien Do Chin Chuoi", cv2.WINDOW_NORMAL)

while True:
    # Đọc từng khung hình (frame)
    ret, frame = cap.read()
    if not ret:
        print("Lỗi: Không nhận được khung hình.")
        break

    # 3. Chạy Suy luận (Inference)
    # conf=0.5: Chỉ hiển thị các hộp giới hạn có độ tin cậy từ 50% trở lên
    results = model(frame, conf=0.5, verbose=False)

    # 4. Hiển thị Kết quả
    # Lệnh .plot() của Ultralytics tự động vẽ bounding box và nhãn
    annotated_frame = results[0].plot()

    # Hiển thị khung hình kết quả
    cv2.imshow("YOLOv8 Nhan Dien Do Chin Chuoi", annotated_frame)

    # Nhấn phím 'q' để thoát khỏi chương trình
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# Dọn dẹp tài nguyên
cap.release()
cv2.destroyAllWindows()