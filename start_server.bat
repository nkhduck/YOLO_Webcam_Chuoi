@echo off
echo ========================================
echo    HE THONG NHAN DIEN DO CHIN CHUOI
echo ========================================
echo.
echo Dang kiem tra Python...
python --version
if errorlevel 1 (
    echo LOI: Python chua duoc cai dat hoac chua co trong PATH!
    echo Vui long cai dat Python 3.8 tro len.
    pause
    exit /b 1
)
echo.
echo Dang kiem tra thu vien...
pip show flask >nul 2>&1
if errorlevel 1 (
    echo Chua cai dat thu vien. Dang cai dat...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo LOI: Khong the cai dat thu vien!
        pause
        exit /b 1
    )
)
echo.
echo Dang khoi dong server...
echo.
echo ========================================
echo    Server se chay tai: http://127.0.0.1:5000
echo    Nhan Ctrl+C de dung server
echo ========================================
echo.
python app.py
pause

