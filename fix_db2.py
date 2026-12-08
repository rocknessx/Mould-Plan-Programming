import sqlite3
import os

if os.path.exists("production_system.db"):
    conn = sqlite3.connect("production_system.db")
    c = conn.cursor()
    try:
        c.execute("ALTER TABLE daily_plans ADD COLUMN week_number INTEGER DEFAULT 1")
    except Exception as e:
        print(e)
    conn.commit()
    conn.close()
    print("Added week_number")
