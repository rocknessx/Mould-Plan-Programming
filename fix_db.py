import sqlite3
import os

if os.path.exists("production_system.db"):
    conn = sqlite3.connect("production_system.db")
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE production_codes ADD COLUMN baz INTEGER DEFAULT 1")
    except Exception as e:
        print(f"baz column error (maybe exists): {e}")

    try:
        cursor.execute("ALTER TABLE production_codes ADD COLUMN piece_count INTEGER DEFAULT 1")
    except Exception as e:
        print(f"piece_count column error (maybe exists): {e}")

    try:
        cursor.execute("ALTER TABLE production_codes ADD COLUMN veri VARCHAR DEFAULT 'normal'")
    except Exception as e:
        print(f"veri column error (maybe exists): {e}")
    
    conn.commit()
    conn.close()
    print("Database updated successfully.")
else:
    print("Database not found.")
