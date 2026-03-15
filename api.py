from datetime import date, datetime
from typing import Optional

from config import Config
from database import DatabaseSQL

from fastapi import FastAPI, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session


c = Config()
db = DatabaseSQL()

engine = db.get_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

app = FastAPI(title='PLC API', version='1.0.0')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['dominio/ip'],
    allow_credentials=True,
    allow_methods=['dominio/ip'],
    allow_headers=['dominio/ip'],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        
        
class ReadingOut(BaseModel):
    id: int
    tipo: Optional[str] = None
    tempo_total_segundps: Optional[float] = None
    timestamp: Optional[datetime] = None
    data_coleta: Optional[str] = None
    
    class ConfigApi:
        from_attributes = True
    
@app.get('/')
def root():
    return {'message':'PLC API online'}
@app.get('/readings')
def readings(
    selected_date: Optional[date] = Query(default=None),
    limit: int = Query(default=1000, le=10000),
    db: Session = Depends(get_db),
):
    pass