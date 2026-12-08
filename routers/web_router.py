from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database import get_db

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/")
async def dashboard(request: Request, db: Session = Depends(get_db)):
    """Ana dashboard ekranı"""
    return templates.TemplateResponse("dashboard.html", {"request": request})

@router.get("/personnel")
async def personnel_page(request: Request, db: Session = Depends(get_db)):
    """Personel yönetimi sayfası"""
    return templates.TemplateResponse("personnel.html", {"request": request})

@router.get("/machines")
async def machines_page(request: Request, db: Session = Depends(get_db)):
    """Tezgah yönetimi sayfası"""
    return templates.TemplateResponse("machines.html", {"request": request})

@router.get("/planning")
async def planning_page(request: Request, db: Session = Depends(get_db)):
    """Üretim programlama ve Excel entegrasyonu sayfası"""
    return templates.TemplateResponse("planning.html", {"request": request})

@router.get("/reports")
async def reports_page(request: Request, db: Session = Depends(get_db)):
    """Verimlilik raporları sayfası"""
    return templates.TemplateResponse("reports.html", {"request": request})

@router.get("/entry")
async def entry_page(request: Request, db: Session = Depends(get_db)):
    """Üretim giriş sayfası"""
    return templates.TemplateResponse("entry.html", {"request": request})

@router.get("/product_master")
async def product_master_page(request: Request, db: Session = Depends(get_db)):
    """Parça tanımları kütüphanesi sayfası"""
    return templates.TemplateResponse("product_master.html", {"request": request})
