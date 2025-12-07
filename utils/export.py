"""
Module export kết quả ra các định dạng khác nhau
"""
import pandas as pd
from datetime import datetime
from pathlib import Path
from config import EXPORTS_DIR
from utils.database import db
from typing import Optional


class ExportHandler:
    """Class xử lý export"""
    
    def __init__(self):
        """Khởi tạo"""
        self.exports_dir = EXPORTS_DIR
    
    def export_to_excel(self, start_date: Optional[str] = None, 
                       end_date: Optional[str] = None, 
                       filename: Optional[str] = None,
                       user_id: Optional[int] = None) -> str:
        """
        Export kết quả ra file Excel
        
        Args:
            start_date: Ngày bắt đầu
            end_date: Ngày kết thúc
            filename: Tên file (nếu None thì tự động tạo)
            user_id: ID của user (nếu None thì export tất cả)
        
        Returns:
            str: Đường dẫn file đã export
        """
        # Lấy dữ liệu từ database
        detections = db.get_detections(start_date, end_date, limit=10000, user_id=user_id)
        
        if not detections:
            raise ValueError('Không có dữ liệu để export')
        
        # Tạo DataFrame
        df = pd.DataFrame(detections)
        
        # Tạo tên file nếu chưa có
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'detections_{timestamp}.xlsx'
        
        # Đảm bảo có extension .xlsx
        if not filename.endswith('.xlsx'):
            filename += '.xlsx'
        
        filepath = self.exports_dir / filename
        
        # Export ra Excel
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            # Sheet 1: Chi tiết detections
            df.to_excel(writer, sheet_name='Chi tiết', index=False)
            
            # Sheet 2: Thống kê
            stats = db.get_statistics(start_date, end_date, user_id=user_id)
            stats_df = pd.DataFrame([stats])
            stats_df.to_excel(writer, sheet_name='Thống kê', index=False)
        
        return str(filepath)
    
    def export_to_csv(self, start_date: Optional[str] = None, 
                     end_date: Optional[str] = None, 
                     filename: Optional[str] = None) -> str:
        """
        Export kết quả ra file CSV
        
        Args:
            start_date: Ngày bắt đầu
            end_date: Ngày kết thúc
            filename: Tên file
        
        Returns:
            str: Đường dẫn file đã export
        """
        # Lấy dữ liệu từ database
        detections = db.get_detections(start_date, end_date, limit=10000)
        
        if not detections:
            raise ValueError('Không có dữ liệu để export')
        
        # Tạo DataFrame
        df = pd.DataFrame(detections)
        
        # Tạo tên file nếu chưa có
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'detections_{timestamp}.csv'
        
        # Đảm bảo có extension .csv
        if not filename.endswith('.csv'):
            filename += '.csv'
        
        filepath = self.exports_dir / filename
        
        # Export ra CSV
        df.to_csv(filepath, index=False, encoding='utf-8-sig')
        
        return str(filepath)


# Khởi tạo instance global
export_handler = ExportHandler()

