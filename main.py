from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import models
from database import engine

# Tabloları oluştur
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Üretim Planlama ve Takip Sistemi")

# Statik dosyaları bağla (opsiyonel)
import os
os.makedirs("static", exist_ok=True)
os.makedirs("templates", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Web ve API rotalarını dahil et
from routers import web_router, api_router
app.include_router(web_router.router)
app.include_router(api_router.router, prefix="/api")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
