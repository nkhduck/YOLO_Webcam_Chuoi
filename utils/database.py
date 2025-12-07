"""
MODULE QUẢN LÝ DATABASE SQLITE

Module này chịu trách nhiệm:
- Tạo và quản lý database SQLite
- Tạo các bảng: users, detections, detections_trash
- CRUD operations cho users và detections
- Hash và verify passwords
- Thống kê và query dữ liệu
"""
import sqlite3  # SQLite database
import hashlib  # Hash password (SHA256)
from datetime import datetime
from pathlib import Path
from config import DATABASE_PATH
from typing import List, Dict, Optional, Any, Union, Tuple


class Database:
    """
    Class quản lý tất cả thao tác với SQLite database
    
    Class này sử dụng SQLite - một database file-based, không cần server riêng.
    Database được lưu trong file .db, tự động tạo khi chạy lần đầu.
    """
    
    def __init__(self):
        """
        Khởi tạo Database handler
        
        Quá trình:
        1. Lưu đường dẫn database
        2. Tự động tạo các bảng nếu chưa có (init_database)
        """
        self.db_path = DATABASE_PATH  # Đường dẫn file database
        self.init_database()  # Tạo bảng nếu chưa có
    
    def get_connection(self) -> sqlite3.Connection:
        """Lấy connection đến database"""
        return sqlite3.connect(self.db_path)
    
    def init_database(self) -> None:
        """
        Khởi tạo database và tạo các bảng cần thiết
        
        Hàm này được gọi tự động khi khởi tạo Database class.
        Sử dụng CREATE TABLE IF NOT EXISTS để tránh lỗi nếu bảng đã tồn tại.
        
        Các bảng được tạo:
        1. users: Lưu thông tin người dùng
        2. detections: Lưu kết quả nhận diện
        3. detections_trash: Thùng rác (soft delete)
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # ====================================================================
        # BẢNG USERS - Lưu thông tin người dùng
        # ====================================================================
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,  -- ID tự động tăng
                username TEXT UNIQUE NOT NULL,         -- Tên đăng nhập (duy nhất, bắt buộc)
                email TEXT UNIQUE,                     -- Email (duy nhất, tùy chọn)
                password_hash TEXT NOT NULL,           -- Mật khẩu đã hash (SHA256)
                created_at DATETIME NOT NULL,         -- Thời gian tạo tài khoản
                last_login DATETIME,                   -- Lần đăng nhập cuối
                is_active INTEGER DEFAULT 1            -- Trạng thái (1=active, 0=inactive)
            )
        ''')
        
        # ====================================================================
        # BẢNG DETECTIONS - Lưu kết quả nhận diện
        # ====================================================================
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS detections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,  -- ID tự động tăng
                timestamp DATETIME NOT NULL,           -- Thời gian nhận diện
                unripe_count INTEGER DEFAULT 0,         -- Số chuối chưa chín
                ripe_count INTEGER DEFAULT 0,          -- Số chuối chín
                overripe_count INTEGER DEFAULT 0,       -- Số chuối chín quá
                total_count INTEGER DEFAULT 0,         -- Tổng số chuối
                confidence_threshold REAL DEFAULT 0.5,  -- Ngưỡng tin cậy đã dùng
                image_path TEXT,                        -- Đường dẫn ảnh (nếu lưu)
                notes TEXT,                             -- Ghi chú
                user_id INTEGER,                        -- ID người dùng thực hiện
                FOREIGN KEY (user_id) REFERENCES users(id)  -- Liên kết với bảng users
            )
        ''')
        
        # ====================================================================
        # INDEX CHO TIMESTAMP - Tăng tốc độ query theo thời gian
        # ====================================================================
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_timestamp 
            ON detections(timestamp)
        ''')
        
        # ====================================================================
        # BẢNG DETECTIONS_TRASH - Thùng rác (soft delete)
        # ====================================================================
        # Khi xóa detection, không xóa vĩnh viễn mà chuyển vào thùng rác
        # Có thể khôi phục sau này nếu cần
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS detections_trash (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                detection_id INTEGER NOT NULL,          -- ID của bản ghi gốc
                timestamp DATETIME NOT NULL,            -- Thời gian detection gốc
                unripe_count INTEGER DEFAULT 0,
                ripe_count INTEGER DEFAULT 0,
                overripe_count INTEGER DEFAULT 0,
                total_count INTEGER DEFAULT 0,
                confidence_threshold REAL DEFAULT 0.5,
                image_path TEXT,
                notes TEXT,
                deleted_at DATETIME DEFAULT CURRENT_TIMESTAMP,  -- Thời gian xóa
                deleted_by INTEGER,                     -- ID người xóa
                FOREIGN KEY (deleted_by) REFERENCES users(id)
            )
        ''')
        
        # Commit các thay đổi vào database
        conn.commit()
        conn.close()
    
    def save_detection(
        self, 
        detections: List[Dict[str, Any]], 
        confidence_threshold: float,
        image_path: Optional[str] = None,
        notes: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> int:
        """
        Lưu kết quả detection vào database
        
        Args:
            detections: Danh sách các detection
            confidence_threshold: Ngưỡng tin cậy
            image_path: Đường dẫn ảnh (nếu có)
            notes: Ghi chú (nếu có)
            user_id: ID của user thực hiện detection (nếu có)
            
        Returns:
            int: ID của bản ghi vừa tạo
        """
        # Đếm số lượng từng loại
        counts = {'unripe': 0, 'ripe': 0, 'overripe': 0}
        for det in detections:
            class_name = det.get('class', '')
            if class_name in counts:
                counts[class_name] += 1
        
        total = sum(counts.values())
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO detections (
                    timestamp, unripe_count, ripe_count, overripe_count, 
                    total_count, confidence_threshold, image_path, notes, user_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                datetime.now(),
                counts['unripe'],
                counts['ripe'],
                counts['overripe'],
                total,
                confidence_threshold,
                image_path,
                notes,
                user_id
            ))
            
            detection_id = cursor.lastrowid
            conn.commit()
            return detection_id
            
        except sqlite3.Error as e:
            print(f"Lỗi khi lưu detection: {e}")
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def get_detections(
        self, 
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100,
        user_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Lấy danh sách detections
        
        Args:
            start_date: Ngày bắt đầu (format: YYYY-MM-DD)
            end_date: Ngày kết thúc (format: YYYY-MM-DD)
            limit: Giới hạn số lượng kết quả
            user_id: Lọc theo user_id (nếu có)
            
        Returns:
            List[Dict]: Danh sách các detections
        """
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = 'SELECT * FROM detections WHERE 1=1'
        params = []
        
        if user_id is not None:
            query += ' AND user_id = ?'
            params.append(user_id)
        
        if start_date:
            query += ' AND DATE(timestamp) >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND DATE(timestamp) <= ?'
            params.append(end_date)
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        result = []
        for row in rows:
            result.append(dict(row))
        
        conn.close()
        return result
    
    def get_statistics(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Lấy thống kê về detections
        
        Args:
            start_date: Ngày bắt đầu (format: YYYY-MM-DD)
            end_date: Ngày kết thúc (format: YYYY-MM-DD)
            user_id: Lọc theo user_id (nếu có)
            
        Returns:
            Dict: Các thống kê
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        query = '''
            SELECT 
                COUNT(*) as total_detections,
                COALESCE(SUM(unripe_count), 0) as total_unripe,
                COALESCE(SUM(ripe_count), 0) as total_ripe,
                COALESCE(SUM(overripe_count), 0) as total_overripe,
                COALESCE(SUM(total_count), 0) as total_bananas
            FROM detections
            WHERE 1=1
        '''
        params = []
        
        if user_id is not None:
            query += ' AND user_id = ?'
            params.append(user_id)
        
        if start_date:
            query += ' AND DATE(timestamp) >= ?'
            params.append(start_date)
        
        if end_date:
            query += ' AND DATE(timestamp) <= ?'
            params.append(end_date)
        
        cursor.execute(query, params)
        row = cursor.fetchone()
        
        conn.close()
        
        return {
            'total_detections': row[0],
            'total_unripe': row[1],
            'total_ripe': row[2],
            'total_overripe': row[3],
            'total_bananas': row[4]
        }
    
    def delete_detection(
        self, 
        detection_id: int, 
        user_id: Optional[int] = None
    ) -> bool:
        """
        Xóa một bản ghi detection và chuyển vào thùng rác
        
        Args:
            detection_id: ID của bản ghi cần xóa
            user_id: ID của người dùng thực hiện xóa (nếu có)
            
        Returns:
            bool: True nếu xóa thành công, False nếu thất bại
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Bắt đầu transaction
            cursor.execute('BEGIN TRANSACTION')
            
            # Lấy dữ liệu trước khi xóa
            cursor.execute('''
                SELECT * FROM detections 
                WHERE id = ?
            ''', (detection_id,))
            
            detection = cursor.fetchone()
            
            if not detection:
                return False
                
            # Chuyển vào thùng rác
            cursor.execute('''
                INSERT INTO detections_trash (
                    detection_id, timestamp, unripe_count, ripe_count, 
                    overripe_count, total_count, confidence_threshold, 
                    image_path, notes, deleted_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                detection[0],  # detection_id
                detection[1],  # timestamp
                detection[2],  # unripe_count
                detection[3],  # ripe_count
                detection[4],  # overripe_count
                detection[5],  # total_count
                detection[6],  # confidence_threshold
                detection[7],  # image_path
                detection[8],  # notes
                user_id        # deleted_by
            ))
            
            # Xóa bản ghi gốc
            cursor.execute('''
                DELETE FROM detections 
                WHERE id = ?
            ''', (detection_id,))
            
            conn.commit()
            return True
            
        except sqlite3.Error as e:
            print(f"Lỗi khi xóa detection: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def bulk_delete_detections(
        self, 
        detection_ids: List[int], 
        user_id: Optional[int] = None
    ) -> int:
        """
        Xóa nhiều bản ghi detections cùng lúc
        
        Args:
            detection_ids: Danh sách ID các bản ghi cần xóa
            user_id: ID của người dùng thực hiện xóa (nếu có)
            
        Returns:
            int: Số lượng bản ghi đã xóa thành công
        """
        if not detection_ids:
            return 0
            
        conn = self.get_connection()
        cursor = conn.cursor()
        success_count = 0
        
        try:
            cursor.execute('BEGIN TRANSACTION')
            
            # Tạo placeholders cho câu lệnh SQL
            placeholders = ','.join('?' * len(detection_ids))
            
            # Lấy tất cả các bản ghi cần xóa
            cursor.execute(f'''
                SELECT * FROM detections 
                WHERE id IN ({placeholders})
            ''', detection_ids)
            
            detections = cursor.fetchall()
            
            # Chuyển từng bản ghi vào thùng rác
            for detection in detections:
                cursor.execute('''
                    INSERT INTO detections_trash (
                        detection_id, timestamp, unripe_count, ripe_count, 
                        overripe_count, total_count, confidence_threshold, 
                        image_path, notes, deleted_by
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    detection[0],  # detection_id
                    detection[1],  # timestamp
                    detection[2],  # unripe_count
                    detection[3],  # ripe_count
                    detection[4],  # overripe_count
                    detection[5],  # total_count
                    detection[6],  # confidence_threshold
                    detection[7],  # image_path
                    detection[8],  # notes
                    user_id        # deleted_by
                ))
                
                success_count += 1
            
            # Xóa các bản ghi gốc
            cursor.execute(f'''
                DELETE FROM detections 
                WHERE id IN ({placeholders})
            ''', detection_ids)
            
            conn.commit()
            return success_count
            
        except sqlite3.Error as e:
            print(f"Lỗi khi xóa hàng loạt detections: {e}")
            conn.rollback()
            return 0
        finally:
            conn.close()
    
    def empty_trash(self, days_old: int = 30) -> int:
        """
        Xóa vĩnh viễn các bản ghi trong thùng rác cũ hơn số ngày chỉ định
        
        Args:
            days_old: Số ngày kể từ khi xóa
            
        Returns:
            int: Số lượng bản ghi đã xóa
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                DELETE FROM detections_trash 
                WHERE deleted_at < datetime('now', ?)
            ''', (f'-{days_old} days',))
            
            count = cursor.rowcount
            conn.commit()
            return count
            
        except sqlite3.Error as e:
            print(f"Lỗi khi dọn dẹp thùng rác: {e}")
            conn.rollback()
            return 0
        finally:
            conn.close()
    
    def create_user(
        self,
        username: str,
        password: str,
        email: Optional[str] = None
    ) -> int:
        """
        Tạo người dùng mới
        
        Args:
            username: Tên đăng nhập
            password: Mật khẩu (sẽ được hash)
            email: Email (nếu có)
            
        Returns:
            int: ID của người dùng vừa tạo
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Kiểm tra username đã tồn tại chưa
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        if cursor.fetchone():
            conn.close()
            raise ValueError('Tên đăng nhập đã tồn tại')
        
        # Hash mật khẩu
        password_hash = self._hash_password(password)
        
        try:
            cursor.execute('''
                INSERT INTO users (
                    username, email, password_hash, created_at, is_active
                )
                VALUES (?, ?, ?, ?, 1)
            ''', (
                username,
                email,
                password_hash,
                datetime.now()
            ))
            
            user_id = cursor.lastrowid
            conn.commit()
            return user_id
            
        except sqlite3.Error as e:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def verify_user(
        self,
        username: str,
        password: str
    ) -> Optional[Dict[str, Any]]:
        """
        Xác thực người dùng
        
        Args:
            username: Tên đăng nhập
            password: Mật khẩu
            
        Returns:
            Optional[Dict]: Thông tin người dùng nếu đúng, None nếu sai
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, username, email, password_hash 
            FROM users 
            WHERE username = ? AND is_active = 1
        ''', (username,))
        
        user = cursor.fetchone()
        conn.close()
        
        if user and self._verify_password(password, user[3]):  # user[3] là password_hash
            return {
                'id': user[0],
                'username': user[1],
                'email': user[2]
            }
        return None
    
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Lấy thông tin user theo username
        
        Args:
            username: Tên đăng nhập
            
        Returns:
            Optional[Dict]: Thông tin người dùng nếu tìm thấy, None nếu không
        """
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, username, email, created_at, last_login 
            FROM users 
            WHERE username = ? AND is_active = 1
        ''', (username,))
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return dict(user)
        return None
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Lấy thông tin user theo ID
        
        Args:
            user_id: ID của người dùng
            
        Returns:
            Optional[Dict]: Thông tin người dùng nếu tìm thấy, None nếu không
        """
        conn = self.get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, username, email, created_at, last_login 
            FROM users 
            WHERE id = ? AND is_active = 1
        ''', (user_id,))
        
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return dict(user)
        return None
    
    def _hash_password(self, password: str) -> str:
        """
        Hash mật khẩu bằng SHA256
        
        LƯU Ý: SHA256 không phải là cách tốt nhất để hash password.
        Nên sử dụng bcrypt hoặc argon2 trong production.
        SHA256 được dùng ở đây vì đơn giản, nhưng không an toàn bằng.
        
        Args:
            password: Mật khẩu gốc (plain text)
            
        Returns:
            str: Mật khẩu đã được hash (hex string)
            
        Ví dụ:
            hash = _hash_password("mypassword")
            # Trả về: "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8"
        """
        # hashlib.sha256() tạo hash object
        # .encode() chuyển string sang bytes
        # .hexdigest() chuyển hash object sang hex string
        return hashlib.sha256(password.encode()).hexdigest()
    
    def _verify_password(self, password: str, hashed: str) -> bool:
        """
        Xác minh mật khẩu bằng cách hash lại và so sánh
        
        Args:
            password: Mật khẩu cần kiểm tra (plain text)
            hashed: Mật khẩu đã hash (từ database)
            
        Returns:
            bool: True nếu khớp, False nếu không
            
        Logic:
            1. Hash password mới bằng SHA256
            2. So sánh với hash từ database
            3. Nếu giống nhau = mật khẩu đúng
        """
        return self._hash_password(password) == hashed


# Khởi tạo instance global
db = Database()
