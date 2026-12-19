
from sqlalchemy import text
from app.database import engine

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT DATABASE()"))
        print("Database berhasil terhubung:", result.scalar())
except Exception as error:
    print("Koneksi database gagal:", error)
