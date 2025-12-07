"""
ỨNG DỤNG NHẬN DIỆN ĐỘ CHÍN CHUỐI BẰNG YOLOv8

Mô tả:
- Ứng dụng web sử dụng Flask và YOLOv8 để nhận diện độ chín của chuối
- Cho phép người dùng đăng nhập, tải ảnh lên hoặc sử dụng webcam để nhận diện
- Lưu trữ lịch sử nhận diện và xuất báo cáo

Các tính năng chính:
1. Đăng nhập/Đăng ký người dùng
2. Nhận diện độ chín chuối từ ảnh tải lên hoặc webcam
3. Xem lịch sử nhận diện
4. Xuất báo cáo dạng Excel
5. Quản lý tài khoản

Các route chính:
- / : Trang chủ
- /login : Đăng nhập
- /register : Đăng ký
- /detect : API nhận diện ảnh
- /history : Lịch sử nhận diện
- /export : Xuất báo cáo
- /logout : Đăng xuất
"""

# ============================================================================
# IMPORT CÁC THƯ VIỆN CẦN THIẾT
# ============================================================================
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash, send_file, get_flashed_messages
import cv2  # OpenCV để xử lý ảnh
import numpy as np  # NumPy để xử lý mảng số học
import base64  # Chuyển đổi ảnh sang base64 để hiển thị trên web
import io  # Xử lý dữ liệu binary trong memory
import webbrowser  # Tự động mở trình duyệt
import threading  # Chạy đa luồng (mở browser song song)
import time  # Xử lý thời gian
import xlsxwriter  # Tạo file Excel
from functools import wraps  # Decorator để bọc hàm
from config import FLASK_CONFIG, MODEL_CONFIG  # Import cấu hình
from utils.detection import detection_handler  # Import handler xử lý detection
from utils.database import db  # Import database handler

# ============================================================================
# KHỞI TẠO ỨNG DỤNG FLASK
# ============================================================================
app = Flask(__name__)
# Secret key dùng để mã hóa session - QUAN TRỌNG: Thay đổi trong production!
app.secret_key = 'your-secret-key-change-this-in-production'

# Cấu hình thư mục upload và giới hạn kích thước file
app.config['UPLOAD_FOLDER'] = 'uploads'  # Thư mục lưu file upload
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # Giới hạn 16MB cho mỗi file

# ============================================================================
# DECORATOR KIỂM TRA ĐĂNG NHẬP
# ============================================================================
def login_required(f):
    """
    Decorator để bảo vệ các route yêu cầu đăng nhập
    
    Cách hoạt động:
    1. Kiểm tra xem session có 'user_id' không
    2. Nếu chưa đăng nhập: Hiển thị thông báo và redirect về /login
    3. Nếu đã đăng nhập: Cho phép truy cập route
    
    Sử dụng: @login_required ở trước mỗi route cần đăng nhập
    """
    @wraps(f)  # Giữ nguyên tên và docstring của hàm gốc
    def decorated_function(*args, **kwargs):
        # Kiểm tra session có user_id không (dấu hiệu đã đăng nhập)
        if 'user_id' not in session:
            flash('Vui lòng đăng nhập để tiếp tục', 'warning')
            # Redirect về login và lưu URL hiện tại để quay lại sau khi đăng nhập
            return redirect(url_for('login', next=request.url))
        # Nếu đã đăng nhập, cho phép truy cập route
        return f(*args, **kwargs)
    return decorated_function

# ============================================================================
# HÀM HỖ TRỢ
# ============================================================================
def image_to_base64(image):
    """
    Chuyển đổi ảnh OpenCV (numpy array) sang chuỗi base64
    
    Mục đích: Ảnh từ OpenCV là numpy array (BGR), cần chuyển sang base64
    để hiển thị trên HTML (thông qua thẻ <img src="data:image/jpeg;base64,...">)
    
    Args:
        image: Ảnh dạng numpy array (định dạng BGR của OpenCV)
        
    Returns:
        str: Chuỗi base64 của ảnh (có thể dùng trực tiếp trong HTML)
        
    Ví dụ sử dụng:
        base64_str = image_to_base64(cv2_image)
        html_img = f'<img src="data:image/jpeg;base64,{base64_str}">'
    """
    # cv2.imencode() mã hóa ảnh thành bytes (format JPEG)
    # Trả về: (success, buffer) - success là bool, buffer là bytes
    _, buffer = cv2.imencode('.jpg', image)
    # base64.b64encode() chuyển bytes sang base64
    # .decode('utf-8') chuyển bytes base64 sang string
    return base64.b64encode(buffer).decode('utf-8')

# ============================================================================
# ROUTES CHÍNH - CÁC TRANG WEB
# ============================================================================

@app.route('/')
@login_required  # Yêu cầu đăng nhập mới vào được
def index():
    """
    Route trang chủ - Hiển thị giao diện nhận diện độ chín chuối
    
    Chức năng:
    - Hiển thị giao diện upload ảnh hoặc sử dụng webcam
    - Cho phép người dùng nhận diện độ chín chuối
    
    Returns:
        render_template: Render file templates/index.html với thông tin user
    """
    # Tạo dict user từ session để truyền vào template
    # Nếu có user_id trong session thì tạo dict, không thì None
    user = {
        'username': session.get('username'),  # Lấy username từ session
        'id': session.get('user_id')  # Lấy user_id từ session
    } if session.get('user_id') else None
    
    # Render template và truyền biến user vào
    return render_template('index.html', user=user)

@app.route('/login', methods=['GET', 'POST'])
def login():
    """
    Route đăng nhập người dùng
    
    Luồng xử lý:
    1. GET: Hiển thị form đăng nhập
    2. POST: Nhận username/password từ form
    3. Xác thực thông tin với database
    4. Nếu đúng: Tạo session và redirect về trang chủ
    5. Nếu sai: Hiển thị thông báo lỗi
    
    Returns:
        - GET: Render trang login.html
        - POST (thành công): Redirect về trang chủ
        - POST (thất bại): Render trang login.html với thông báo lỗi
    """
    # Nếu đã đăng nhập rồi, không cần đăng nhập lại
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    # Xử lý khi submit form (POST request)
    if request.method == 'POST':
        # Lấy thông tin từ form
        username = request.form.get('username')  # Lấy username từ form
        password = request.form.get('password')  # Lấy password từ form
        
        # Xác thực với database (so sánh password hash)
        user = db.verify_user(username, password)
        
        if user:  # Nếu xác thực thành công
            # Lưu thông tin vào session (Flask session là cookie-based)
            session['user_id'] = user['id']  # Lưu user_id để kiểm tra đăng nhập
            session['username'] = user['username']  # Lưu username để hiển thị
            flash('Đăng nhập thành công!', 'success')  # Thông báo thành công
            return redirect(url_for('index'))  # Chuyển về trang chủ
        else:  # Nếu xác thực thất bại
            flash('Tên đăng nhập hoặc mật khẩu không đúng', 'error')
    
    # Lấy các flash messages (thông báo từ lần request trước)
    # Flash messages chỉ hiển thị 1 lần, sau đó tự xóa
    messages = []
    for category, message in get_flashed_messages(with_categories=True):
        if category == 'error':
            messages.append({'type': 'error', 'text': message})
        elif category == 'success':
            messages.append({'type': 'message', 'text': message})
    
    # Render trang login (GET request hoặc sau khi xử lý POST)
    return render_template('login.html', messages=messages)

@app.route('/register', methods=['GET', 'POST'])
def register():
    """
    Route đăng ký tài khoản mới
    
    Luồng xử lý:
    1. GET: Hiển thị form đăng ký
    2. POST: Nhận thông tin từ form
    3. Kiểm tra username/email đã tồn tại chưa
    4. Hash password và lưu vào database
    5. Nếu thành công: Redirect về trang login
    6. Nếu thất bại: Hiển thị thông báo lỗi
    
    Returns:
        - GET: Render trang register.html
        - POST (thành công): Redirect về trang login
        - POST (thất bại): Render trang register.html với thông báo lỗi
    """
    # Nếu đã đăng nhập rồi, không cần đăng ký
    if 'user_id' in session:
        return redirect(url_for('index'))
    
    # Xử lý khi submit form (POST request)
    if request.method == 'POST':
        # Lấy thông tin từ form
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email', '')  # Email là tùy chọn, mặc định rỗng
        
        try:
            # Tạo user mới trong database
            # Hàm này sẽ hash password và kiểm tra username/email trùng lặp
            if db.create_user(username, password, email):
                flash('Đăng ký thành công! Vui lòng đăng nhập.', 'success')
                return redirect(url_for('login'))  # Chuyển về trang đăng nhập
        except ValueError as e:
            # Nếu có lỗi (username/email đã tồn tại), hiển thị thông báo
            flash(str(e), 'error')
    
    # Lấy flash messages để hiển thị
    messages = []
    for category, message in get_flashed_messages(with_categories=True):
        if category == 'error':
            messages.append({'type': 'error', 'text': message})
        elif category == 'success':
            messages.append({'type': 'message', 'text': message})
    
    # Render trang đăng ký
    return render_template('register.html', messages=messages)

# ============================================================================
# API ROUTES - XỬ LÝ DỮ LIỆU
# ============================================================================

@app.route('/detect', methods=['POST'])
@login_required  # Yêu cầu đăng nhập
def detect():
    """
    API nhận diện độ chín chuối từ ảnh
    
    Đây là API chính của ứng dụng, xử lý nhận diện từ:
    - Upload ảnh từ máy tính
    - Webcam (gửi dưới dạng blob hoặc base64)
    
    Luồng xử lý:
    1. Nhận ảnh từ request (file hoặc base64)
    2. Decode ảnh thành numpy array (OpenCV format)
    3. Gọi YOLO model để nhận diện
    4. Vẽ bounding boxes lên ảnh
    5. Lưu kết quả vào database
    6. Trả về JSON với ảnh đã vẽ và thông tin detections
    
    Input (POST):
        - request.files['image'] hoặc request.files['file']: File ảnh
        - request.form['image_data']: Ảnh dạng base64 (tùy chọn)
    
    Output (JSON):
        {
            'success': bool,
            'image': str (base64),  # Ảnh đã vẽ bounding boxes
            'detections': list,     # Danh sách các detection
            'stats': dict           # Thống kê (tổng số, số lượng từng loại)
        }
    """
    try:
        image = None  # Biến lưu ảnh sau khi decode
        
        # ====================================================================
        # BƯỚC 1: ĐỌC ẢNH TỪ REQUEST
        # ====================================================================
        # Kiểm tra nếu có file được gửi lên (từ upload hoặc webcam)
        # Webcam thường gửi với key 'image', upload có thể gửi với 'file' hoặc 'image'
        
        if 'image' in request.files:
            file = request.files['image']
            # Kiểm tra file có dữ liệu không (có thể không có filename nếu là blob)
            if file.filename != '' or file.content_length > 0:
                file_data = file.read()  # Đọc dữ liệu file
                if len(file_data) > 0:
                    # cv2.imdecode() decode bytes thành numpy array (ảnh)
                    # np.frombuffer() chuyển bytes thành numpy array uint8
                    image = cv2.imdecode(
                        np.frombuffer(file_data, np.uint8), 
                        cv2.IMREAD_COLOR  # Đọc ảnh màu (BGR)
                    )
        elif 'file' in request.files:
            # Xử lý tương tự cho key 'file'
            file = request.files['file']
            if file.filename != '' or file.content_length > 0:
                file_data = file.read()
                if len(file_data) > 0:
                    image = cv2.imdecode(
                        np.frombuffer(file_data, np.uint8), 
                        cv2.IMREAD_COLOR
                    )
        
        # Kiểm tra nếu có dữ liệu base64 (từ webcam)
        if image is None and 'image_data' in request.form:
            image_data = request.form['image_data']
            # Base64 thường có format: "data:image/jpeg;base64,/9j/4AAQ..."
            # Cần bỏ phần header "data:image/jpeg;base64,"
            if ',' in image_data:
                image_data = image_data.split(',')[1]  # Lấy phần sau dấu phẩy
            
            # Decode base64 thành bytes, rồi decode thành numpy array
            nparr = np.frombuffer(base64.b64decode(image_data), np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        # Kiểm tra nếu không đọc được ảnh
        if image is None:
            return jsonify({
                'success': False,
                'error': 'Không có dữ liệu ảnh hoặc không thể đọc được ảnh'
            }), 400
        
        # ====================================================================
        # BƯỚC 2: THỰC HIỆN NHẬN DIỆN BẰNG YOLO
        # ====================================================================
        # Gọi detection_handler để nhận diện
        # Hàm này sẽ:
        # - Chuyển ảnh sang RGB (YOLO cần RGB)
        # - Gọi model YOLO
        # - Xử lý kết quả
        # - Vẽ bounding boxes lên ảnh
        result = detection_handler.detect(image)
        
        # ====================================================================
        # BƯỚC 3: LƯU KẾT QUẢ VÀO DATABASE
        # ====================================================================
        try:
            db.save_detection(
                detections=result['detections'],  # Danh sách các detection
                confidence_threshold=MODEL_CONFIG['confidence_threshold'],  # Ngưỡng tin cậy đã dùng
                image_path='',  # Có thể lưu đường dẫn ảnh nếu cần
                user_id=session['user_id']  # ID người dùng thực hiện detection
            )
        except Exception as e:
            # Nếu lưu database lỗi, chỉ in ra console, không dừng xử lý
            print(f"Lỗi khi lưu detection vào database: {e}")
        
        # ====================================================================
        # BƯỚC 4: TRẢ VỀ KẾT QUẢ
        # ====================================================================
        return jsonify({
            'success': True,
            'image': image_to_base64(result['annotated_image']),  # Ảnh đã vẽ boxes (base64)
            'detections': result['detections'],  # Danh sách detections với thông tin chi tiết
            'stats': result['stats']  # Thống kê: tổng số, số lượng từng loại
        })
        
    except Exception as e:
        # Xử lý lỗi: In ra console để debug và trả về lỗi cho client
        import traceback
        print(f"Lỗi trong route /detect: {str(e)}")
        print(traceback.format_exc())  # In full traceback để debug
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ============================================================================
# ROUTE XEM LỊCH SỬ
# ============================================================================
@app.route('/history')
@login_required  # Yêu cầu đăng nhập
def history():
    """
    Hiển thị lịch sử các lần nhận diện của người dùng
    
    Có thể lọc theo ngày bắt đầu và kết thúc
    
    Query Parameters:
        - start_date: Ngày bắt đầu (YYYY-MM-DD)
        - end_date: Ngày kết thúc (YYYY-MM-DD)
        
    Returns:
        render_template: Trang history.html với danh sách lịch sử
    """
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    detections = db.get_detections(
        user_id=session['user_id'],
        start_date=start_date,
        end_date=end_date
    )
    
    user = {
        'username': session.get('username'),
        'id': session.get('user_id')
    } if session.get('user_id') else None
    
    return render_template(
        'history.html',
        detections=detections,
        start_date=start_date,
        end_date=end_date,
        user=user
    )

# ============================================================================
# ROUTE XUẤT BÁO CÁO (CŨ - DÙNG XLSXWRITER)
# ============================================================================
@app.route('/export')
@login_required
def export():
    """
    Xuất báo cáo thống kê dưới dạng Excel
    
    Returns:
        file: File Excel chứa thống kê
    """
    try:
        # Tạo file Excel
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()
        
        # Định dạng
        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#4CAF50',
            'color': 'white',
            'border': 1
        })
        
        # Viết tiêu đề
        worksheet.write('A1', 'STT', header_format)
        worksheet.write('B1', 'Thời gian', header_format)
        worksheet.write('C1', 'Chuối xanh', header_format)
        worksheet.write('D1', 'Chuối chín', header_format)
        worksheet.write('E1', 'Chuối chín quá', header_format)
        worksheet.write('F1', 'Tổng số', header_format)
        worksheet.write('G1', 'Độ tin cậy TB', header_format)
        
        # Lấy dữ liệu từ database
        detections = db.get_detections(user_id=session['user_id'])
        
        # Ghi dữ liệu
        for i, detection in enumerate(detections, start=1):
            worksheet.write(i, 0, i)
            worksheet.write(i, 1, detection['timestamp'])
            worksheet.write(i, 2, detection['unripe_count'])
            worksheet.write(i, 3, detection['ripe_count'])
            worksheet.write(i, 4, detection['overripe_count'])
            worksheet.write(i, 5, detection['total_count'])
            worksheet.write(i, 6, f"{detection.get('confidence_threshold', 0) * 100:.2f}%")
        
        workbook.close()
        output.seek(0)
        
        # Trả về file để tải xuống
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='bao_cao_nhan_dien.xlsx'
        )
        
    except Exception as e:
        flash(f'Lỗi khi xuất báo cáo: {str(e)}', 'error')
        return redirect(url_for('history'))

# ============================================================================
# API ROUTES - TRẢ VỀ JSON
# ============================================================================

@app.route('/api/history')
@login_required
def api_history():
    """
    API trả về lịch sử detections dạng JSON
    
    Query Parameters:
        - start_date: Ngày bắt đầu (YYYY-MM-DD)
        - end_date: Ngày kết thúc (YYYY-MM-DD)
        - limit: Giới hạn số lượng kết quả
        
    Returns:
        JSON: Danh sách detections
    """
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    limit = int(request.args.get('limit', 100))
    
    detections = db.get_detections(
        user_id=session['user_id'],
        start_date=start_date,
        end_date=end_date,
        limit=limit
    )
    
    return jsonify(detections)

@app.route('/api/statistics')
@login_required
def api_statistics():
    """
    API trả về thống kê detections dạng JSON
    
    Query Parameters:
        - start_date: Ngày bắt đầu (YYYY-MM-DD)
        - end_date: Ngày kết thúc (YYYY-MM-DD)
        
    Returns:
        JSON: Thống kê detections
    """
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    stats = db.get_statistics(
        user_id=session['user_id'],
        start_date=start_date,
        end_date=end_date
    )
    
    return jsonify(stats)

@app.route('/api/detection/<int:detection_id>', methods=['DELETE'])
@login_required
def api_delete_detection(detection_id):
    """
    API xóa một detection
    
    Args:
        detection_id: ID của detection cần xóa
        
    Returns:
        JSON: Kết quả xóa
    """
    try:
        success = db.delete_detection(
            detection_id=detection_id,
            user_id=session['user_id']
        )
        
        if success:
            return jsonify({'success': True, 'message': 'Đã xóa thành công'})
        else:
            return jsonify({'success': False, 'error': 'Không tìm thấy bản ghi hoặc không có quyền xóa'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/export/excel')
@login_required
def api_export_excel():
    """
    API xuất báo cáo Excel
    
    Query Parameters:
        - start_date: Ngày bắt đầu (YYYY-MM-DD)
        - end_date: Ngày kết thúc (YYYY-MM-DD)
        
    Returns:
        file: File Excel để tải xuống
    """
    try:
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        # Tạo file Excel
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet()
        
        # Định dạng
        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#4CAF50',
            'color': 'white',
            'border': 1
        })
        
        # Viết tiêu đề
        worksheet.write('A1', 'STT', header_format)
        worksheet.write('B1', 'Thời gian', header_format)
        worksheet.write('C1', 'Chuối xanh', header_format)
        worksheet.write('D1', 'Chuối chín', header_format)
        worksheet.write('E1', 'Chuối chín quá', header_format)
        worksheet.write('F1', 'Tổng số', header_format)
        worksheet.write('G1', 'Độ tin cậy TB', header_format)
        
        # Lấy dữ liệu từ database
        detections = db.get_detections(
            user_id=session['user_id'],
            start_date=start_date,
            end_date=end_date,
            limit=10000
        )
        
        # Ghi dữ liệu
        for i, detection in enumerate(detections, start=1):
            worksheet.write(i, 0, i)
            worksheet.write(i, 1, detection['timestamp'])
            worksheet.write(i, 2, detection['unripe_count'])
            worksheet.write(i, 3, detection['ripe_count'])
            worksheet.write(i, 4, detection['overripe_count'])
            worksheet.write(i, 5, detection['total_count'])
            worksheet.write(i, 6, f"{detection.get('confidence_threshold', 0) * 100:.2f}%")
        
        workbook.close()
        output.seek(0)
        
        # Trả về file để tải xuống
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='bao_cao_nhan_dien.xlsx'
        )
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# ============================================================================
# ROUTE ĐĂNG XUẤT
# ============================================================================
@app.route('/logout')
@login_required
def logout():
    """
    Đăng xuất người dùng và xóa session
    
    Returns:
        redirect: Chuyển hướng về trang đăng nhập
    """
    session.clear()
    flash('Bạn đã đăng xuất thành công', 'success')
    return redirect(url_for('login'))

# ============================================================================
# HÀM HỖ TRỢ VÀ ĐIỂM VÀO CHÍNH
# ============================================================================

def open_browser():
    """
    Hàm mở trình duyệt tự động khi chạy ứng dụng
    
    Chạy trong thread riêng để không block server startup
    Đợi 1.25 giây để server kịp khởi động trước khi mở browser
    """
    time.sleep(1.25)  # Chờ server khởi động hoàn tất
    webbrowser.open('http://127.0.0.1:5000')  # Mở trình duyệt mặc định

# ============================================================================
# ĐIỂM VÀO CHÍNH CỦA ỨNG DỤNG
# ============================================================================
# Chỉ chạy khi file được execute trực tiếp (không phải import)
if __name__ == '__main__':
    # Chạy hàm open_browser trong thread riêng (không block)
    # Thread này sẽ đợi 1.25s rồi mở browser
    threading.Thread(target=open_browser).start()
    
    # Khởi động Flask server với cấu hình từ config.py
    app.run(
        host=FLASK_CONFIG['host'],      # Địa chỉ IP (127.0.0.1 = localhost)
        port=FLASK_CONFIG['port'],       # Port 5000
        debug=FLASK_CONFIG['debug'],     # Bật debug mode (tự reload khi code thay đổi)
        use_reloader=FLASK_CONFIG['use_reloader']  # Tắt reloader để tránh mở nhiều tab
    )