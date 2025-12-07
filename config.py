"""
CẤU HÌNH CHO ỨNG DỤNG NHẬN DIỆN ĐỘ CHÍN CHUỐI

File này chứa tất cả các cấu hình của ứng dụng:
- Đường dẫn các file và thư mục
- Cấu hình model YOLOv8
- Cấu hình Flask server
- Cấu hình upload file
- Tên các class nhận diện
"""
import os
import torch  # PyTorch để kiểm tra GPU
from pathlib import Path  # Xử lý đường dẫn cross-platform

# ============================================================================
# ĐƯỜNG DẪN CÁC FILE VÀ THƯ MỤC
# ============================================================================

# Đường dẫn gốc của dự án (thư mục chứa file config.py này)
BASE_DIR = Path(__file__).parent

# Đường dẫn file model YOLOv8 đã huấn luyện
# File này chứa weights của model, được load khi khởi động ứng dụng
MODEL_PATH = BASE_DIR / 'models' / 'best.pt'

# Đường dẫn file cấu hình dataset YOLO (chứa thông tin về classes)
# File này định nghĩa các class: unripe, ripe, overripe
DATA_YAML_PATH = BASE_DIR / 'config' / 'data.yaml'

# Đường dẫn thư mục database
DATABASE_DIR = BASE_DIR / 'database'
DATABASE_DIR.mkdir(exist_ok=True)  # Tự động tạo thư mục nếu chưa có
# Đường dẫn file SQLite database (tự động tạo khi chạy lần đầu)
DATABASE_PATH = DATABASE_DIR / 'detections.db'

# Đường dẫn thư mục lưu ảnh upload từ người dùng
UPLOADS_DIR = BASE_DIR / 'uploads'
UPLOADS_DIR.mkdir(exist_ok=True)  # Tự động tạo thư mục

# Đường dẫn thư mục lưu file export (Excel, CSV)
EXPORTS_DIR = BASE_DIR / 'exports'
EXPORTS_DIR.mkdir(exist_ok=True)  # Tự động tạo thư mục

# ============================================================================
# CẤU HÌNH MODEL YOLOV8
# ============================================================================
MODEL_CONFIG = {
    # Ngưỡng tin cậy: Chỉ giữ lại detections có confidence >= threshold
    # Giá trị thấp hơn (0.25) sẽ phát hiện nhiều hơn nhưng có thể có false positive
    # Giá trị cao hơn (0.5) sẽ chính xác hơn nhưng có thể bỏ sót
    'confidence_threshold': 0.25,
    
    # Ngưỡng IoU (Intersection over Union) cho Non-Maximum Suppression (NMS)
    # NMS loại bỏ các bounding box trùng lặp
    # Giá trị cao hơn = giữ nhiều box hơn, thấp hơn = loại bỏ nhiều hơn
    'iou_threshold': 0.45,
    
    # Số lượng detection tối đa trong một ảnh
    # Giới hạn này giúp tăng tốc độ xử lý
    'max_det': 300,
    
    # NMS agnostic: Nếu True, áp dụng NMS cho tất cả classes cùng lúc
    # Nếu False, áp dụng NMS riêng cho từng class
    'agnostic_nms': False,
    
    # Augment: Tăng cường dữ liệu khi inference (flip, rotate, etc.)
    # Tăng độ chính xác nhưng chậm hơn
    'augment': False,
    
    # Half precision (FP16): Sử dụng 16-bit thay vì 32-bit
    # Tăng tốc độ trên GPU nhưng có thể giảm độ chính xác nhẹ
    'half': False,
    
    # Device: Tự động phát hiện GPU (CUDA) hoặc dùng CPU
    # Nếu có GPU sẽ nhanh hơn rất nhiều
    'device': 'cuda:0' if torch.cuda.is_available() else 'cpu',
    
    # Classes: Lọc theo class cụ thể (None = phát hiện tất cả)
    # Ví dụ: [0, 1] chỉ phát hiện class 0 và 1
    'classes': None,
    
    # Retina masks: Sử dụng retina mask nếu model hỗ trợ segmentation
    'retina_masks': False,
    
    # Verbose: In thông tin chi tiết khi inference (tắt để giảm log)
    'verbose': False
}

# ============================================================================
# CẤU HÌNH FLASK SERVER
# ============================================================================
FLASK_CONFIG = {
    'host': '127.0.0.1',  # Địa chỉ IP (127.0.0.1 = localhost, chỉ truy cập từ máy local)
    'port': 5000,         # Port của server
    'debug': True,         # Bật debug mode (tự reload khi code thay đổi, hiển thị lỗi chi tiết)
    'use_reloader': False,  # Tắt reloader để tránh mở nhiều tab trình duyệt khi debug
}

# ============================================================================
# CẤU HÌNH UPLOAD FILE
# ============================================================================
UPLOAD_CONFIG = {
    'max_file_size': 10 * 1024 * 1024,  # Kích thước file tối đa: 10MB
    # Các định dạng ảnh được phép upload
    'allowed_extensions': {'.jpg', '.jpeg', '.png', '.bmp'},
}

# ============================================================================
# TÊN CÁC CLASS NHẬN DIỆN
# ============================================================================
# Mapping từ tên class (key trong model) sang tên tiếng Việt (để hiển thị)
CLASS_NAMES = {
    'unripe': 'Chưa chín',      # Chuối còn xanh, chưa chín
    'ripe': 'Chín',              # Chuối vàng, đã chín
    'overripe': 'Chín quá'       # Chuối đã chín quá, có đốm nâu
}

# Tên các class tiếng Anh (để hiển thị hoặc export)
CLASS_NAMES_EN = {
    'unripe': 'Unripe',
    'ripe': 'Ripe',
    'overripe': 'Overripe'
}

