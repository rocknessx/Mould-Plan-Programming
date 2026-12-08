import os
from database import engine, SessionLocal
import models

# 1. Eski veritabanını temizle (Tabloları düşür)
models.Base.metadata.drop_all(bind=engine)
print("Mevcut veritabanı tabloları silindi.")

# 2. Tabloları oluştur
models.Base.metadata.create_all(bind=engine)
print("Tablolar oluşturuldu.")

# 3. Verileri ekle
db = SessionLocal()

try:
    # --- İSTASYONLARI (TEZGAHLARI) EKLE ---
    machines = {}
    for i in range(1, 10):
        machine = models.Machine(name=f"İstasyon {i}", code=f"IST-{i}", is_active=True)
        db.add(machine)
        db.flush() # ID'leri alabilmek için
        machines[i] = machine.id
    
    # --- PERSONELLERİ EKLE ---
    personnel_data = [
        ("İBRAHİM", "KARABULUT", "B", 1),
        ("AHMET", "YAĞCI", "B", 2),
        ("AHMET", "ARIKAN", "B", 3),
        ("MEVLÜT", "SEVDİLER", "B", 4),
        ("ABDÜLKADİR", "AKTAŞ", "B", 5),
        ("SONER", "ÇINAR", "B", 6),
        ("FİKRET", "YARDIMCI", "B", 7),
        ("MEHMET", "AYRILMAZ", "B", 8),
        ("ENVER", "BAHRİNOV", "B", 9),
        ("MEHMET", "KAÇANBÜRE", "A", 8),
        ("SEDAT", "AVDAN", "A", 2),
        ("MAHSUN", "HOŞAFLI", "A", 1),
        ("MİRJALOV", "ABDULLAHEV", "A", 3),
        ("BAHADIR", "BALABAN", "A", 4),
        ("AHMET", "GÜNAY", "A", 5),
        ("MEHDİ", "TESKİ", "A", 6),
        ("SUKROB", "MURADOV", "A", 7),
        ("M.KEMAL", "YEŞİLÇAY", "A", 9),
    ]

    for data in personnel_data:
        p = models.Personnel(
            name=data[0],
            surname=data[1],
            position="Operatör",
            is_active=True,
            default_shift=data[2],
            default_machine_id=machines[data[3]]
        )
        db.add(p)

    db.commit()
    print("Tüm istasyonlar ve personeller başarıyla eklendi!")

except Exception as e:
    db.rollback()
    print(f"Hata oluştu: {e}")
finally:
    db.close()
