"""
MODULE XỬ LÝ DETECTION VỚI YOLOV8

Module này chịu trách nhiệm:
- Load model YOLOv8 từ file
- Xử lý ảnh đầu vào
- Gọi model để nhận diện
- Xử lý kết quả từ model
- Vẽ bounding boxes lên ảnh
- Trả về kết quả dạng dictionary
"""
import cv2  # OpenCV để xử lý ảnh
import numpy as np  # NumPy để xử lý mảng
import torch  # PyTorch (YOLO sử dụng)
from pathlib import Path
from typing import Union, List, Dict, Any, Optional
from ultralytics import YOLO  # Thư viện YOLOv8
from ultralytics.engine.results import Results  # Type hint cho kết quả YOLO
from config import MODEL_PATH, MODEL_CONFIG, CLASS_NAMES


class DetectionHandler:
    """
    Class xử lý tất cả logic liên quan đến detection bằng YOLOv8
    
    Class này được khởi tạo một lần khi import module và load model vào memory.
    Model sẽ được giữ trong memory để tái sử dụng, không cần load lại mỗi lần detect.
    """
    
    def __init__(self):
        """
        Khởi tạo DetectionHandler
        
        Quá trình khởi tạo:
        1. Xác định device (GPU/CPU)
        2. Load model YOLOv8 từ file
        3. Chuyển model sang device (GPU nếu có)
        4. Lưu class names để mapping
        """
        self.device = MODEL_CONFIG['device']  # 'cuda:0' hoặc 'cpu'
        self.model = self._load_model()  # Load model YOLOv8
        self.class_names = CLASS_NAMES  # Lưu mapping tên class
        
    def _load_model(self) -> YOLO:
        """
        Tải mô hình YOLOv8 từ file .pt
        
        Quá trình:
        1. Kiểm tra file model có tồn tại không
        2. Load model bằng YOLO()
        3. Kiểm tra model có thông tin classes không
        4. Chuyển model sang device (GPU/CPU)
        
        Returns:
            YOLO: Model đã được load và chuyển sang device
            
        Raises:
            FileNotFoundError: Nếu không tìm thấy file model
            ValueError: Nếu model không hợp lệ
        """
        print(f"🚀 Đang tải mô hình YOLO từ: {MODEL_PATH}")
        print(f"🖥️  Sử dụng thiết bị: {self.device}")
        
        # Kiểm tra file model có tồn tại không
        if not Path(MODEL_PATH).exists():
            raise FileNotFoundError(f"❌ Không tìm thấy file mô hình tại: {MODEL_PATH}")
            
        try:
            # Load model từ file .pt (PyTorch format)
            # File này chứa weights và architecture của model đã được train
            model = YOLO(MODEL_PATH)
            
            # Kiểm tra model có thông tin classes không
            # model.names là dict mapping class_id -> class_name
            if not hasattr(model, 'names') or not model.names:
                raise ValueError("Mô hình không có thông tin classes")
                
            print(f"✅ Đã tải mô hình thành công. Số lớp: {len(model.names)}")
            
            # Chuyển model sang device (GPU nếu có, không thì CPU)
            # .to(device) sẽ di chuyển model weights sang GPU để tăng tốc
            return model.to(self.device)
            
        except Exception as e:
            print(f"❌ Lỗi khi tải mô hình: {str(e)}")
            raise
    
    def preprocess_image(self, image: Union[str, np.ndarray]) -> np.ndarray:
        """Tiền xử lý ảnh trước khi đưa vào mô hình"""
        if isinstance(image, str):
            if not Path(image).exists():
                raise FileNotFoundError(f"Không tìm thấy file ảnh: {image}")
            image = cv2.imread(image)
            if image is None:
                raise ValueError(f"Không thể đọc file ảnh: {image}")
        
        # Chuyển đổi màu từ BGR sang RGB
        if len(image.shape) == 3 and image.shape[2] == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
        return image
    
    def detect(self, image: Union[str, np.ndarray], confidence: Optional[float] = None, **kwargs) -> Dict[str, Any]:
        """
        Thực hiện detection trên ảnh sử dụng YOLOv8
        
        Args:
            image: Đường dẫn đến ảnh hoặc numpy array
            confidence: Ngưỡng tin cậy (nếu None thì dùng mặc định từ config)
            **kwargs: Các tham số bổ sung cho mô hình YOLO
            
        Returns:
            dict: Kết quả detection gồm:
                - image: Ảnh gốc
                - annotated_image: Ảnh đã vẽ bounding boxes
                - detections: Danh sách các detection
                - stats: Thống kê detection
        """
        # Xử lý tham số
        conf = confidence if confidence is not None else MODEL_CONFIG['confidence_threshold']
        
        # Lưu trữ ảnh gốc (giữ nguyên định dạng BGR)
        if isinstance(image, str):
            if not Path(image).exists():
                raise FileNotFoundError(f"Không tìm thấy file ảnh: {image}")
            original_image = cv2.imread(image)
            if original_image is None:
                raise ValueError(f"Không thể đọc file ảnh: {image}")
        else:
            # Nếu là numpy array, tạo bản sao để tránh thay đổi ảnh gốc
            original_image = image.copy()
        
        # Chuyển đổi sang RGB để xử lý với YOLO
        rgb_image = cv2.cvtColor(original_image, cv2.COLOR_BGR2RGB)
        
        # ====================================================================
        # THỰC HIỆN DETECTION BẰNG YOLO MODEL
        # ====================================================================
        # torch.no_grad() tắt gradient computation để tăng tốc và tiết kiệm memory
        # (Không cần gradient vì đang inference, không phải training)
        with torch.no_grad():
            # Gọi model YOLO để nhận diện
            # Model sẽ trả về Results object chứa:
            # - boxes: Bounding boxes (tọa độ, confidence, class)
            # - masks: Segmentation masks (nếu có)
            # - probs: Class probabilities (nếu có)
            results = self.model(
                rgb_image,  # Ảnh RGB (YOLO cần RGB, không phải BGR)
                conf=conf,  # Confidence threshold
                iou=MODEL_CONFIG['iou_threshold'],  # IoU threshold cho NMS
                max_det=MODEL_CONFIG['max_det'],  # Số detection tối đa
                agnostic_nms=MODEL_CONFIG['agnostic_nms'],  # NMS agnostic
                augment=MODEL_CONFIG['augment'],  # Data augmentation
                half=MODEL_CONFIG['half'],  # Half precision
                device=self.device,  # Device để chạy (GPU/CPU)
                classes=MODEL_CONFIG['classes'],  # Lọc classes
                retina_masks=MODEL_CONFIG['retina_masks'],  # Retina masks
                verbose=MODEL_CONFIG['verbose'],  # Verbose output
                **kwargs  # Các tham số bổ sung
            )
        
        # Xử lý kết quả với ảnh gốc (BGR)
        processed_results = self._process_results(original_image, results)
        
        # Vẽ detection lên ảnh gốc (BGR)
        annotated_image = self._draw_detections(original_image.copy(), processed_results['detections'])
        
        return {
            'image': original_image,  # Trả về ảnh gốc (BGR)
            'annotated_image': annotated_image,  # Ảnh đã vẽ (BGR)
            'detections': processed_results['detections'],
            'stats': processed_results['stats']
        }
    
    def _process_results(self, image: np.ndarray, results: Results) -> Dict[str, Any]:
        """Xử lý kết quả từ mô hình YOLO
        
        Args:
            image: Ảnh gốc
            results: Kết quả từ mô hình YOLO
            
        Returns:
            dict: Kết quả đã xử lý gồm detections và thống kê
        """
        detections = []
        stats = {
            'total': 0,
            'by_class': {class_name: 0 for class_name in self.class_names.values()}
        }
        
        # Lấy thông tin detections
        if results[0].boxes is not None:
            boxes = results[0].boxes
            stats['total'] = len(boxes)
            
            for i in range(len(boxes)):
                cls = int(boxes.cls[i])
                conf = float(boxes.conf[i])
                class_name = self.model.names.get(cls, f'class_{cls}')
                
                # Lấy tọa độ bounding box
                x1, y1, x2, y2 = boxes.xyxy[i].cpu().numpy() if hasattr(boxes.xyxy[i], 'cpu') else boxes.xyxy[i]
                
                # Thêm vào danh sách detections
                detections.append({
                    'class_id': cls,
                    'class': class_name,
                    'confidence': round(conf * 100, 2),
                    'bbox': [float(x1), float(y1), float(x2), float(y2)],
                    'center_x': float((x1 + x2) / 2),
                    'center_y': float((y1 + y2) / 2),
                    'width': float(x2 - x1),
                    'height': float(y2 - y1),
                    'area': float((x2 - x1) * (y2 - y1))
                })
                
                # Cập nhật thống kê
                if class_name in stats['by_class']:
                    stats['by_class'][class_name] += 1
                else:
                    stats['by_class'][class_name] = 1
        
        return {
            'detections': detections,
            'stats': stats
        }
    
    def _draw_detections(self, image: np.ndarray, detections: List[Dict[str, Any]]) -> np.ndarray:
        """Vẽ các detection lên ảnh
        
        Args:
            image: Ảnh gốc (numpy array ở định dạng BGR)
            detections: Danh sách các detection
            
        Returns:
            np.ndarray: Ảnh đã vẽ bounding boxes (BGR)
        """
        # Tạo bản sao của ảnh để tránh thay đổi ảnh gốc
        image = image.copy()
        
        # Màu sắc cho từng class (định dạng BGR)
        colors = {
            'unripe': (0, 255, 0),    # Xanh lá cây cho chưa chín (BGR)
            'ripe': (0, 165, 255),    # Cam cho chín (BGR)
            'overripe': (0, 0, 255)   # Đỏ cho chín quá (BGR)
        }
        
        for det in detections:
            x1, y1, x2, y2 = map(int, det['bbox'])
            class_name = det['class']
            confidence = det['confidence']
            
            # Lấy màu tương ứng với class, mặc định là màu trắng
            color = colors.get(class_name.lower(), (255, 255, 255))
            
            # Vẽ bounding box
            cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
            
            # Vẽ nhãn
            label = f"{class_name} {confidence:.1f}%"
            (w, h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
            cv2.rectangle(image, (x1, y1 - 20), (x1 + w, y1), color, -1)
            cv2.putText(image, label, (x1, y1 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
        
        return image
    
    def detect_from_bytes(self, image_bytes):
        """
        Thực hiện detection từ bytes ảnh
        
        Args:
            image_bytes: Bytes của ảnh
        
        Returns:
            dict: Kết quả detection
        """
        # Decode ảnh từ bytes
        img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        
        if img is None:
            raise ValueError('Không thể đọc ảnh từ bytes')
        
        return self.detect(img)
    
    def set_confidence_threshold(self, confidence):
        """Thiết lập ngưỡng tin cậy"""
        if 0 <= confidence <= 1:
            self.confidence_threshold = confidence
        else:
            raise ValueError('Confidence threshold phải nằm trong khoảng [0, 1]')


# Khởi tạo instance global
detection_handler = DetectionHandler()

