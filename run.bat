@echo off
echo ==========================================
echo Uretim Planlama ve Takip Sistemi Baslatiliyor...
echo ==========================================

IF NOT EXIST venv (
    echo [1/3] Sanal ortam (venv) olusturuluyor...
    python -m venv venv
) ELSE (
    echo [1/3] Sanal ortam zaten mevcut.
)

echo [2/3] Bagimliliklar kontrol ediliyor...
call venv\Scripts\activate.bat
pip install -r requirements.txt

echo [3/3] FastAPI Sunucusu baslatiliyor...
echo Tarayicinizdan http://127.0.0.1:8000 adresine gidebilirsiniz.
echo ==========================================
python main.py
pause
