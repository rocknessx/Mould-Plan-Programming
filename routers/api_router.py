from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from pydantic import BaseModel
import pandas as pd
from io import BytesIO
import models
from database import get_db

router = APIRouter()

# --- Pydantic Schemas ---
class PersonnelBase(BaseModel):
    name: str
    surname: str
    position: str = "Operatör"
    is_active: bool = True
    default_shift: Optional[str] = None
    default_machine_id: Optional[int] = None

class PersonnelCreate(PersonnelBase):
    pass

class PersonnelResponse(PersonnelBase):
    id: int
    class Config:
        from_attributes = True

class MachineBase(BaseModel):
    name: str
    code: str
    is_active: bool = True

class MachineCreate(MachineBase):
    pass

class MachineResponse(MachineBase):
    id: int
    class Config:
        from_attributes = True

# --- Product Master (Part Library) Schemas ---
class ProductMasterBase(BaseModel):
    code: str
    description: Optional[str] = None
    baz: int = 1
    piece_count: int = 1

class ProductMasterCreate(ProductMasterBase):
    pass

class ProductMasterResponse(ProductMasterBase):
    id: int
    class Config:
        from_attributes = True

# --- API Endpoints ---

@router.get("/personnel", response_model=List[PersonnelResponse])
def get_personnel(db: Session = Depends(get_db)):
    return db.query(models.Personnel).all()

@router.post("/personnel", response_model=PersonnelResponse)
def create_personnel(personnel: PersonnelCreate, db: Session = Depends(get_db)):
    db_personnel = models.Personnel(**personnel.model_dump())
    db.add(db_personnel)
    db.commit()
    db.refresh(db_personnel)
    return db_personnel

@router.put("/personnel/{p_id}", response_model=PersonnelResponse)
def update_personnel(p_id: int, personnel: PersonnelCreate, db: Session = Depends(get_db)):
    db_personnel = db.query(models.Personnel).filter(models.Personnel.id == p_id).first()
    if not db_personnel:
        raise HTTPException(status_code=404, detail="Personnel not found")
    for key, value in personnel.model_dump().items():
        setattr(db_personnel, key, value)
    db.commit()
    db.refresh(db_personnel)
    return db_personnel

@router.delete("/personnel/{p_id}")
def delete_personnel(p_id: int, db: Session = Depends(get_db)):
    db_personnel = db.query(models.Personnel).filter(models.Personnel.id == p_id).first()
    if not db_personnel:
        raise HTTPException(status_code=404, detail="Personnel not found")
    db.delete(db_personnel)
    db.commit()
    return {"ok": True}

@router.get("/machines", response_model=List[MachineResponse])
def get_machines(db: Session = Depends(get_db)):
    return db.query(models.Machine).all()

@router.post("/machines", response_model=MachineResponse)
def create_machine(machine: MachineCreate, db: Session = Depends(get_db)):
    db_machine = models.Machine(**machine.model_dump())
    db.add(db_machine)
    db.commit()
    db.refresh(db_machine)
    return db_machine

@router.put("/machines/{m_id}", response_model=MachineResponse)
def update_machine(m_id: int, machine: MachineCreate, db: Session = Depends(get_db)):
    db_machine = db.query(models.Machine).filter(models.Machine.id == m_id).first()
    if not db_machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    for key, value in machine.model_dump().items():
        setattr(db_machine, key, value)
    db.commit()
    db.refresh(db_machine)
    return db_machine

@router.delete("/machines/{m_id}")
def delete_machine(m_id: int, db: Session = Depends(get_db)):
    db_machine = db.query(models.Machine).filter(models.Machine.id == m_id).first()
    if not db_machine:
        raise HTTPException(status_code=404, detail="Machine not found")
    db.delete(db_machine)
    db.commit()
    return {"ok": True}

# --- Product Master (Part Library) API Endpoints ---

@router.get("/product_master", response_model=List[ProductMasterResponse])
def get_product_master(db: Session = Depends(get_db)):
    return db.query(models.ProductMaster).all()

@router.post("/product_master", response_model=ProductMasterResponse)
def create_product_master(pm: ProductMasterCreate, db: Session = Depends(get_db)):
    db_pm = models.ProductMaster(**pm.model_dump())
    db.add(db_pm)
    db.commit()
    db.refresh(db_pm)
    return db_pm

@router.put("/product_master/{pm_id}", response_model=ProductMasterResponse)
def update_product_master(pm_id: int, pm: ProductMasterCreate, db: Session = Depends(get_db)):
    db_pm = db.query(models.ProductMaster).filter(models.ProductMaster.id == pm_id).first()
    if not db_pm:
        raise HTTPException(status_code=404, detail="Part not found")
    for key, value in pm.model_dump().items():
        setattr(db_pm, key, value)
    db.commit()
    db.refresh(db_pm)
    return db_pm

@router.delete("/product_master/{pm_id}")
def delete_product_master(pm_id: int, db: Session = Depends(get_db)):
    db_pm = db.query(models.ProductMaster).filter(models.ProductMaster.id == pm_id).first()
    if not db_pm:
        raise HTTPException(status_code=404, detail="Part not found")
    db.delete(db_pm)
    db.commit()
    return {"ok": True}

@router.get("/product_master/download_template")
def download_product_master_template():
    data = [{
        "Kod": "P-1001",
        "Açıklama": "Örnek Parça",
        "Baz": 25,
        "Parça Sayısı": 1
    }]
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Parca_Sablonu.xlsx"}
    )

@router.post("/product_master/upload_excel")
async def upload_product_master_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        content = await file.read()
        df = pd.read_excel(BytesIO(content), sheet_name=0)
        
        if df.empty:
            raise Exception("Excel dosyası boş.")

        # Sütun isimlerini normalize et (küçük harf ve boşluksuz)
        df.columns = [str(c).strip().lower() for c in df.columns]
        
        added_count = 0
        updated_count = 0
        
        # Beklenen sütunlar (alternatif isimlerle)
        col_map = {
            'code': ['kod', 'code', 'parça kodu', 'parca kodu'],
            'description': ['açıklama', 'aciklama', 'description'],
            'baz': ['baz', 'baz adedi', 'batch size'],
            'piece_count': ['parça sayısı', 'parca sayisi', 'piece count', 'adet/baz']
        }

        # Kod sütununu tespit et ve mükerrerleri temizle
        code_col = next((c for c in df.columns if c in col_map['code']), None)
        if code_col:
            df = df.drop_duplicates(subset=[code_col], keep='last')

        def get_val(row, feature, default=None):
            for col_name in col_map.get(feature, []):
                if col_name in df.columns:
                    val = row[col_name]
                    if pd.notna(val): return val
            return default

        for index, row in df.iterrows():
            c_code = get_val(row, 'code')
            if not c_code or str(c_code).lower() == 'nan':
                continue
            
            c_code = str(c_code).strip()
            c_desc = str(get_val(row, 'description', '')).strip()
            if c_desc.lower() == 'nan': c_desc = ''
            
            try:
                c_baz = int(get_val(row, 'baz', 1))
            except:
                c_baz = 1
                
            try:
                c_piece = int(get_val(row, 'piece_count', 1))
            except:
                c_piece = 1
            
            existing = db.query(models.ProductMaster).filter(models.ProductMaster.code == c_code).first()
            if existing:
                existing.description = c_desc
                existing.baz = c_baz
                existing.piece_count = c_piece
                updated_count += 1
            else:
                new_pm = models.ProductMaster(
                    code=c_code,
                    description=c_desc,
                    baz=c_baz,
                    piece_count=c_piece
                )
                db.add(new_pm)
                db.flush() # Hemen flush et ki bir sonraki satırda "existing" kontrolü çalışabilsin
                added_count += 1
                
        db.commit()
        return {"ok": True, "message": f"{added_count} yeni parça eklendi, {updated_count} parça güncellendi."}
    except Exception as e:
        import traceback
        print(f"Excel Upload Error: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(e))

# --- Production Codes API Endpoints ---
class ProductionCodeResponse(BaseModel):
    id: int
    code: str
    description: Optional[str] = None
    required_quantity: int
    baz: int
    piece_count: int
    priority: int
    veri: str
    status: str
    is_ready: bool
    class Config:
        from_attributes = True

@router.post("/upload_excel")
async def upload_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        content = await file.read()
        df = pd.read_excel(BytesIO(content), sheet_name=0)
        
        if df.empty:
            raise Exception("Excel dosyası boş.")
            
        # Sütun isimlerini normalize et
        df.columns = [str(c).strip().lower() for c in df.columns]
        
        added_count = 0
        
        col_map = {
            'code': ['kod', 'code', 'parça kodu', 'parca kodu', 'üretim kodu'],
            'description': ['açıklama', 'aciklama', 'description'],
            'qty': ['adet', 'miktar', 'quantity', 'qty'],
            'baz': ['baz', 'baz adedi', 'batch size'],
            'piece_count': ['parça sayısı', 'parca sayisi', 'piece count'],
            'priority': ['öncelik', 'oncelik', 'priority'],
            'veri': ['veri', 'tip', 'type']
        }

        # Kod sütununu tespit et ve mükerrerleri temizle
        code_col = next((c for c in df.columns if c in col_map['code']), None)
        if code_col:
            df = df.drop_duplicates(subset=[code_col], keep='last')

        def get_val(row, feature, default=None):
            for col_name in col_map.get(feature, []):
                if col_name in df.columns:
                    val = row[col_name]
                    if pd.notna(val): return val
            return default

        for index, row in df.iterrows():
            c_code = get_val(row, 'code')
            if not c_code or str(c_code).lower() == 'nan':
                continue
            
            c_code = str(c_code).strip()
            c_desc = str(get_val(row, 'description', '')).strip()
            if c_desc.lower() == 'nan': c_desc = ''
            
            try:
                c_qty = int(get_val(row, 'qty', 0))
            except:
                c_qty = 0
                
            try:
                c_baz = int(get_val(row, 'baz', 1))
            except:
                c_baz = 1
                
            try:
                c_piece = int(get_val(row, 'piece_count', 1))
            except:
                c_piece = 1
                
            try:
                c_priority = int(get_val(row, 'priority', 1))
            except:
                c_priority = 1
            
            c_veri = str(get_val(row, 'veri', 'normal')).strip().lower()
            if c_veri not in ['sarkan', 'normal']: c_veri = 'normal'
                
            existing = db.query(models.ProductionCode).filter(
                models.ProductionCode.code == c_code, 
                models.ProductionCode.status == 'Pending'
            ).first()
            
            if not existing:
                new_pc = models.ProductionCode(
                    code=c_code,
                    description=c_desc,
                    required_quantity=c_qty,
                    baz=c_baz,
                    piece_count=c_piece,
                    priority=c_priority,
                    veri=c_veri,
                    is_ready=False
                )
                db.add(new_pc)
                db.flush()
                added_count += 1
                
        db.commit()
        return {"ok": True, "message": f"{added_count} yeni üretim kodu eklendi."}
    except Exception as e:
        import traceback
        print(f"Excel Upload Error: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/download_template")
def download_template():
    data = [{
        "Kod": "ORNEK-001",
        "Adet": 100,
        "Baz": 25,
        "Parça Sayısı": 1,
        "Öncelik": 1,
        "Veri": "normal"
    }]
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Uretim_Sablonu.xlsx"}
    )

@router.get("/production_codes")
def get_production_codes(db: Session = Depends(get_db)):
    codes = db.query(models.ProductionCode).filter(models.ProductionCode.status.in_(['Pending', 'Planned'])).all()
    result = []
    
    for c in codes:
        total_planned = db.query(func.sum(models.DailyPlan.planned_quantity)).filter(
            models.DailyPlan.production_code_id == c.id
        ).scalar() or 0
        
        remaining = c.required_quantity - total_planned
        
        if remaining > 0:
            result.append({
                "id": c.id,
                "code": c.code,
                "description": c.description,
                "required_quantity": remaining,
                "baz": c.baz,
                "piece_count": c.piece_count,
                "priority": c.priority,
                "veri": c.veri,
                "status": c.status,
                "is_ready": c.is_ready
            })
            
    return result

@router.put("/production_codes/{pc_id}/toggle_ready")
def toggle_ready(pc_id: int, db: Session = Depends(get_db)):
    pc = db.query(models.ProductionCode).filter(models.ProductionCode.id == pc_id).first()
    if not pc: raise HTTPException(status_code=404, detail="Code not found")
    pc.is_ready = not pc.is_ready
    db.commit()
    return {"ok": True, "is_ready": pc.is_ready}

class BulkReadyToggle(BaseModel):
    is_ready: bool

@router.put("/production_codes/bulk_ready")
def toggle_all_ready(req: BulkReadyToggle, db: Session = Depends(get_db)):
    db.query(models.ProductionCode).filter(models.ProductionCode.status == 'Pending').update({"is_ready": req.is_ready})
    db.commit()
    return {"ok": True}

@router.delete("/production_codes/clear_all")
def clear_all_production_codes(db: Session = Depends(get_db)):
    db.query(models.ProductionCode).filter(models.ProductionCode.status.in_(['Pending', 'Planned'])).update({"status": "Archived"}, synchronize_session=False)
    db.commit()
    return {"ok": True}

# --- Daily Plans and Export ---
from datetime import date

class DailyPlanCreate(BaseModel):
    production_code_id: int
    personnel_id: int
    machine_id: int
    date: date
    shift: str
    planned_quantity: int = 0

class BulkPlanCreate(BaseModel):
    week_number: int
    plans: List[DailyPlanCreate]

@router.post("/daily_plans")
def create_daily_plan(plan: DailyPlanCreate, db: Session = Depends(get_db)):
    db_plan = models.DailyPlan(**plan.model_dump())
    pc = db.query(models.ProductionCode).filter(models.ProductionCode.id == plan.production_code_id).first()
    if pc: pc.status = "Planned"
    db.add(db_plan)
    db.commit()
    return {"ok": True}

@router.post("/daily_plans/bulk")
def create_daily_plans_bulk(bulk: BulkPlanCreate, db: Session = Depends(get_db)):
    db.query(models.DailyPlan).filter(models.DailyPlan.week_number == bulk.week_number, models.DailyPlan.status == "Planned").delete()
    
    count = 0
    for p in bulk.plans:
        if p.planned_quantity < 0: continue
        db_plan = models.DailyPlan(**p.model_dump(), week_number=bulk.week_number)
        pc = db.query(models.ProductionCode).filter(models.ProductionCode.id == p.production_code_id).first()
        if pc: pc.status = "Planned"
        db.add(db_plan)
        count += 1
        
    db.commit()
    return {"ok": True, "count": count}

@router.get("/weeks")
def get_weeks(db: Session = Depends(get_db)):
    weeks = db.query(models.DailyPlan.week_number).distinct().order_by(models.DailyPlan.week_number.desc()).all()
    return [w[0] for w in weeks if w[0] is not None]

@router.get("/daily_plans")
def get_daily_plans(week: int = 1, db: Session = Depends(get_db)):
    plans = db.query(models.DailyPlan).filter(models.DailyPlan.week_number == week).all()
    res = []
    for p in plans:
        res.append({
            "id": p.id,
            "date": p.date,
            "shift": p.shift,
            "status": p.status,
            "planned_qty": p.planned_quantity,
            "produced_qty": p.produced_quantity,
            "personnel": {"id": p.personnel.id, "name": f"{p.personnel.name} {p.personnel.surname}"} if p.personnel else None,
            "machine": {"id": p.machine.id, "name": p.machine.name} if p.machine else None,
            "production_code": {"id": p.production_code.id, "code": p.production_code.code} if p.production_code else None
        })
    return res

@router.delete("/daily_plans/{plan_id}")
def delete_daily_plan(plan_id: int, db: Session = Depends(get_db)):
    p = db.query(models.DailyPlan).filter(models.DailyPlan.id == plan_id).first()
    if p:
        pc = db.query(models.ProductionCode).filter(models.ProductionCode.id == p.production_code_id).first()
        if pc: pc.status = "Pending"
        db.delete(p)
        db.commit()
    return {"ok": True}

@router.delete("/daily_plans/week/{week_num}")
def delete_week(week_num: int, db: Session = Depends(get_db)):
    plans = db.query(models.DailyPlan).filter(models.DailyPlan.week_number == week_num).all()
    for p in plans:
        pc = db.query(models.ProductionCode).filter(models.ProductionCode.id == p.production_code_id).first()
        if pc: pc.status = "Pending"
        db.delete(p)
    db.commit()
    return {"ok": True}

@router.get("/export_plan")
def export_plan(week: int = 1, db: Session = Depends(get_db)):
    plans = db.query(models.DailyPlan).filter(models.DailyPlan.week_number == week).all()
    data = []
    for p in plans:
        data.append({
            "Tarih": p.date,
            "Vardiya": p.shift,
            "Personel": f"{p.personnel.name} {p.personnel.surname}" if p.personnel else "",
            "Tezgah": p.machine.name if p.machine else "",
            "Üretim Kodu": p.production_code.code if p.production_code else "",
            "Durum": p.status
        })
    df = pd.DataFrame(data)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Günlük Plan')
    output.seek(0)
    
    return StreamingResponse(
        output, 
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", 
        headers={"Content-Disposition": "attachment; filename=Uretim_Plani.xlsx"}
    )

@router.get("/dashboard_stats")
def get_dashboard_stats(
    date_str: Optional[str] = None, 
    week: Optional[int] = None, 
    code: Optional[str] = None, 
    machine_id: Optional[int] = None, 
    db: Session = Depends(get_db)
):
    q = db.query(models.DailyPlan)
    target_date = date.today()
    
    if week is not None:
        q = q.filter(models.DailyPlan.week_number == week)
    elif date_str:
        target_date = date.fromisoformat(date_str)
        q = q.filter(models.DailyPlan.date == target_date)
    else:
        q = q.filter(models.DailyPlan.date == target_date)

    if code:
        q = q.join(models.ProductionCode).filter(models.ProductionCode.code.ilike(f"%{code}%"))
    if machine_id:
        q = q.filter(models.DailyPlan.machine_id == machine_id)
        
    plans = q.all()
    
    total_planned = sum(p.planned_quantity for p in plans)
    total_produced = sum(p.produced_quantity for p in plans)
    total_remaining = max(0, total_planned - total_produced)
    total_downtime = sum(p.downtime_minutes for p in plans)
    active_machines = len(set(p.machine_id for p in plans if p.machine_id))
    
    return {
        "date": target_date,
        "total_planned": total_planned,
        "total_produced": total_produced,
        "total_remaining": total_remaining,
        "total_downtime": total_downtime,
        "active_machines": active_machines,
        "plans": [
            {
                "id": p.id,
                "shift": p.shift,
                "personnel": f"{p.personnel.name} {p.personnel.surname}" if p.personnel else "-",
                "machine": p.machine.name if p.machine else "-",
                "code": p.production_code.code if p.production_code else "-",
                "planned_qty": p.planned_quantity,
                "produced_qty": p.produced_quantity,
                "status": p.status,
                "downtime_minutes": p.downtime_minutes,
                "downtime_reason": p.downtime_reason
            } for p in plans
        ]
    }

class ProgressUpdate(BaseModel):
    produced_quantity: int
    downtime_minutes: int = 0
    downtime_reason: Optional[str] = None
    status: str

@router.put("/daily_plans/{plan_id}/progress")
def update_progress(plan_id: int, progress: ProgressUpdate, db: Session = Depends(get_db)):
    p = db.query(models.DailyPlan).filter(models.DailyPlan.id == plan_id).first()
    if not p: raise HTTPException(status_code=404)
    p.produced_quantity = progress.produced_quantity
    p.downtime_minutes = progress.downtime_minutes
    p.downtime_reason = progress.downtime_reason
    p.status = progress.status
    
    if progress.status == "Completed" and p.production_code:
        p.production_code.status = "Completed"
        
    db.commit()
    return {"ok": True}

@router.get("/reports/efficiency")
def get_efficiency_report(
    start_date: date, 
    end_date: date, 
    personnel_id: Optional[int] = None, 
    db: Session = Depends(get_db)
):
    # Base query for the date range
    q = db.query(models.DailyPlan).filter(
        models.DailyPlan.date >= start_date,
        models.DailyPlan.date <= end_date
    )
    
    if personnel_id:
        q = q.filter(models.DailyPlan.personnel_id == personnel_id)
    
    plans = q.all()
    
    # 1. Total Stats
    total_planned = sum(p.planned_quantity for p in plans if p.planned_quantity is not None)
    total_produced = sum(p.produced_quantity for p in plans if p.produced_quantity is not None)
    overall_efficiency = (total_produced / total_planned * 100) if total_planned > 0 else 0
    
    # 2. Daily efficiency for chart
    daily_stats = db.query(
        models.DailyPlan.date,
        func.sum(models.DailyPlan.planned_quantity).label("planned"),
        func.sum(models.DailyPlan.produced_quantity).label("produced")
    ).filter(
        models.DailyPlan.date >= start_date,
        models.DailyPlan.date <= end_date
    )
    if personnel_id:
        daily_stats = daily_stats.filter(models.DailyPlan.personnel_id == personnel_id)
    
    daily_results = daily_stats.group_by(models.DailyPlan.date).order_by(models.DailyPlan.date).all()
    
    chart_data = []
    for d in daily_results:
        eff = (d.produced / d.planned * 100) if d.planned > 0 else 0
        chart_data.append({"date": d.date.isoformat(), "efficiency": round(eff, 1)})
        
    # 3. Efficiency by Production Code (Moulds)
    code_stats = db.query(
        models.ProductionCode.code,
        func.sum(models.DailyPlan.planned_quantity).label("planned"),
        func.sum(models.DailyPlan.produced_quantity).label("produced")
    ).join(models.DailyPlan).filter(
        models.DailyPlan.date >= start_date,
        models.DailyPlan.date <= end_date
    )
    if personnel_id:
        code_stats = code_stats.filter(models.DailyPlan.personnel_id == personnel_id)
        
    code_results = code_stats.group_by(models.ProductionCode.code).all()
    
    codes_data = []
    for c in code_results:
        eff = (c.produced / c.planned * 100) if c.planned > 0 else 0
        codes_data.append({
            "code": c.code,
            "planned": c.planned,
            "produced": c.produced,
            "efficiency": round(eff, 1)
        })
    
    # 4. Personnel Efficiency (if not filtered by one)
    personnel_data = []
    if not personnel_id:
        p_stats = db.query(
            models.Personnel.name,
            models.Personnel.surname,
            func.sum(models.DailyPlan.planned_quantity).label("planned"),
            func.sum(models.DailyPlan.produced_quantity).label("produced")
        ).join(models.DailyPlan).filter(
            models.DailyPlan.date >= start_date,
            models.DailyPlan.date <= end_date
        ).group_by(models.Personnel.id).all()
        
        for p in p_stats:
            eff = (p.produced / p.planned * 100) if p.planned > 0 else 0
            personnel_data.append({
                "name": f"{p.name} {p.surname}",
                "efficiency": round(eff, 1)
            })

    # 5. Downtime Stats
    downtime_stats = db.query(
        models.DailyPlan.downtime_reason,
        func.sum(models.DailyPlan.downtime_minutes).label("total_minutes")
    ).filter(
        models.DailyPlan.date >= start_date,
        models.DailyPlan.date <= end_date,
        models.DailyPlan.downtime_reason.isnot(None),
        models.DailyPlan.downtime_reason != "",
        models.DailyPlan.downtime_minutes > 0
    )
    if personnel_id:
        downtime_stats = downtime_stats.filter(models.DailyPlan.personnel_id == personnel_id)
        
    downtime_results = downtime_stats.group_by(models.DailyPlan.downtime_reason).all()
    
    downtime_data = []
    total_downtime = 0
    for d in downtime_results:
        if d.total_minutes:
            downtime_data.append({
                "reason": d.downtime_reason,
                "minutes": d.total_minutes
            })
            total_downtime += d.total_minutes

    return {
        "summary": {
            "planned": total_planned,
            "produced": total_produced,
            "efficiency": round(overall_efficiency, 1),
            "downtime": total_downtime
        },
        "chart": chart_data,
        "codes": sorted(codes_data, key=lambda x: x['efficiency'], reverse=True),
        "personnel": sorted(personnel_data, key=lambda x: x['efficiency'], reverse=True),
        "downtime_chart": downtime_data
    }
