@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Không tìm thấy môi trường .venv. Tạo môi trường và cài các gói theo hướng dẫn của dự án.
  pause
  exit /b 1
)
if not exist "models\vgg_transformer.yml" (
  echo Thiếu mô hình OCR. Chạy scripts\download_models.py khi có kết nối mạng rồi thử lại.
  pause
  exit /b 1
)
if not exist "models\vgg_transformer.pth" (
  echo Thiếu mô hình OCR. Chạy scripts\download_models.py khi có kết nối mạng rồi thử lại.
  pause
  exit /b 1
)
echo Trình duyệt sẽ mở http://127.0.0.1:8000/ sau vài giây. Nhấn Ctrl+C để dừng.
start "" /min cmd /c "timeout /t 5 /nobreak >nul & start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
