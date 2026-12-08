from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Date, DateTime, Float
from sqlalchemy.orm import relationship
from database import Base
import datetime

class Personnel(Base):
    __tablename__ = "personnel"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    surname = Column(String)
    position = Column(String, default="Operatör")
    is_active = Column(Boolean, default=True)
    
    default_shift = Column(String, nullable=True) # e.g. 'A', 'B'
    default_machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True)
    
    daily_plans = relationship("DailyPlan", back_populates="personnel")
    default_machine = relationship("Machine", foreign_keys=[default_machine_id])

class Machine(Base):
    __tablename__ = "machines"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    code = Column(String, unique=True, index=True)
    is_active = Column(Boolean, default=True)
    
    daily_plans = relationship("DailyPlan", back_populates="machine")

class ProductionCode(Base):
    __tablename__ = "production_codes"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, index=True) # e.g., P-1001
    description = Column(String, nullable=True)
    required_quantity = Column(Integer, default=0)
    baz = Column(Integer, default=1)
    piece_count = Column(Integer, default=1)
    priority = Column(Integer, default=1) # 1: Normal, 2: High, 3: Urgent
    veri = Column(String, default="normal") # normal, sarkan
    status = Column(String, default="Pending") # Pending, Planned, In Progress, Completed
    is_ready = Column(Boolean, default=False)  # Ticked by foreman before planning
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    daily_plans = relationship("DailyPlan", back_populates="production_code")

class DailyPlan(Base):
    __tablename__ = "daily_plans"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, index=True)
    shift = Column(String) # '1', '2', '3', 'm'
    personnel_id = Column(Integer, ForeignKey("personnel.id"), nullable=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True)
    production_code_id = Column(Integer, ForeignKey("production_codes.id"))
    
    planned_quantity = Column(Integer, default=0)
    produced_quantity = Column(Integer, default=0)
    
    # Track machine stops, downtime
    downtime_minutes = Column(Integer, default=0)
    downtime_reason = Column(String, nullable=True)
    
    status = Column(String, default="Planned") # Planned, In Progress, Completed, Canceled
    week_number = Column(Integer, default=1)
    
    personnel = relationship("Personnel", back_populates="daily_plans")
    machine = relationship("Machine", back_populates="daily_plans")
    production_code = relationship("ProductionCode", back_populates="daily_plans")

class ProductMaster(Base):
    __tablename__ = "product_master"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, index=True)
    description = Column(String, nullable=True)
    baz = Column(Integer, default=1)
    piece_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
