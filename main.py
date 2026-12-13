import os, csv, io
from datetime import date, datetime, timedelta
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Date, DateTime, Float, ForeignKey, Text
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship
from jose import jwt, JWTError
from passlib.context import CryptContext

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./quan_ly.db")
SECRET_KEY = os.getenv("SECRET_KEY", "CHANGE_THIS_SECRET_BEFORE_DEPLOYMENT")
if SECRET_KEY == "CHANGE_THIS_SECRET_BEFORE_DEPLOYMENT":
    print("WARNING: Set a strong SECRET_KEY before exposing this service.")
ALGORITHM = "HS256"
TOKEN_HOURS = 8

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="viewer", nullable=False)

class Soldier(Base):
    __tablename__ = "soldiers"
    id = Column(Integer, primary_key=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    full_name = Column(String(160), nullable=False, index=True)
    unit = Column(String(120), nullable=False, default="")
    position = Column(String(120), default="")
    rank = Column(String(80), default="")
    status = Column(String(40), default="Đang công tác")
    note = Column(Text, default="")

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True)
    soldier_id = Column(Integer, ForeignKey("soldiers.id"), nullable=False)
    work_date = Column(Date, nullable=False, index=True)
    state = Column(String(40), nullable=False)
    note = Column(Text, default="")
    soldier = relationship("Soldier")

class Training(Base):
    __tablename__ = "training"
    id = Column(Integer, primary_key=True)
    title = Column(String(180), nullable=False)
    subject = Column(String(120), default="")
    training_date = Column(Date, nullable=False)
    unit = Column(String(120), default="")
    note = Column(Text, default="")

class Score(Base):
    __tablename__ = "scores"
    id = Column(Integer, primary_key=True)
    soldier_id = Column(Integer, ForeignKey("soldiers.id"), nullable=False)
    training_id = Column(Integer, ForeignKey("training.id"), nullable=False)
    score = Column(Float, nullable=False)
    classification = Column(String(40), default="")
    note = Column(Text, default="")
    soldier = relationship("Soldier")
    training = relationship("Training")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    username = Column(String(80), nullable=False)
    action = Column(String(120), nullable=False)
    detail = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username: raise ValueError()
    except (JWTError, ValueError):
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    user = db.query(User).filter(User.username == username).first()
    if not user: raise HTTPException(status_code=401, detail="Tài khoản không tồn tại")
    return user

def require_editor(user=Depends(get_current_user)):
    if user.role not in ("admin", "editor"):
        raise HTTPException(status_code=403, detail="Tài khoản chỉ có quyền xem")
    return user

def log(db, user, action, detail=""):
    db.add(AuditLog(username=user.username, action=action, detail=detail[:1000]))
    db.commit()

class LoginIn(BaseModel):
    username: str
    password: str

class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=12, max_length=200)
    role: str = "viewer"

class SoldierIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    full_name: str = Field(min_length=1, max_length=160)
    unit: str = ""
    position: str = ""
    rank: str = ""
    status: str = "Đang công tác"
    note: str = ""

class AttendanceIn(BaseModel):
    soldier_id: int
    work_date: date
    state: str
    note: str = ""

class TrainingIn(BaseModel):
    title: str
    subject: str = ""
    training_date: date
    unit: str = ""
    note: str = ""

class ScoreIn(BaseModel):
    soldier_id: int
    training_id: int
    score: float = Field(ge=0, le=10)
    classification: str = ""
    note: str = ""

app = FastAPI(title="Quản lý quân số và huấn luyện", version="1.0.0")

@app.on_event("startup")
def ensure_admin():
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.username == "admin").first():
            initial_password = os.getenv("INITIAL_ADMIN_PASSWORD")
            if initial_password:
                db.add(User(username="admin", password_hash=pwd_context.hash(initial_password), role="admin"))
                db.commit()
            else:
                print("No admin account created. Set INITIAL_ADMIN_PASSWORD and restart.")
    finally: db.close()

@app.post("/api/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == data.username).first()
    if not user or not pwd_context.verify(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu")
    token = jwt.encode({"sub": user.username, "exp": datetime.utcnow() + timedelta(hours=TOKEN_HOURS)}, SECRET_KEY, algorithm=ALGORITHM)
    return {"access_token": token, "token_type": "bearer", "username": user.username, "role": user.role}

@app.get("/api/me")
def me(user=Depends(get_current_user)):
    return {"username": user.username, "role": user.role}


@app.get("/api/users")
def list_users(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403, "Chỉ quản trị viên được quản lý tài khoản")
    return [{"id":u.id,"username":u.username,"role":u.role} for u in db.query(User).order_by(User.username).all()]

@app.post("/api/users")
def create_user(data: UserIn, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403, "Chỉ quản trị viên được quản lý tài khoản")
    if data.role not in ("admin", "editor", "viewer"): raise HTTPException(400, "Vai trò không hợp lệ")
    if db.query(User).filter(User.username == data.username).first(): raise HTTPException(409, "Tên đăng nhập đã tồn tại")
    obj=User(username=data.username, password_hash=pwd_context.hash(data.password), role=data.role)
    db.add(obj); db.commit(); log(db,user,"Tạo tài khoản",f"{data.username} ({data.role})")
    return {"ok":True}

@app.delete("/api/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403, "Chỉ quản trị viên được quản lý tài khoản")
    obj=db.get(User,user_id)
    if not obj: raise HTTPException(404,"Không tìm thấy tài khoản")
    if obj.id == user.id: raise HTTPException(400,"Không thể tự xóa tài khoản đang đăng nhập")
    db.delete(obj); db.commit(); log(db,user,"Xóa tài khoản",obj.username)
    return {"ok":True}


def classify_score(value: float) -> str:
    if value >= 9: return "Giỏi"
    if value >= 7: return "Khá"
    if value >= 5: return "Đạt"
    return "Chưa đạt"

@app.get("/api/reports/personnel")
def personnel_report(start: date, end: date, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if end < start: raise HTTPException(400, "Ngày kết thúc phải sau ngày bắt đầu")
    records = db.query(Attendance).filter(Attendance.work_date >= start, Attendance.work_date <= end).all()
    states = ["Có mặt", "Nghỉ phép", "Công tác", "Đi viện", "Vắng không phép", "Khác"]
    totals = {state: sum(1 for r in records if r.state == state) for state in states}
    by_unit = {}
    for r in records:
        unit = r.soldier.unit or "Chưa phân đơn vị"
        by_unit.setdefault(unit, {state: 0 for state in states})
        by_unit[unit][r.state] = by_unit[unit].get(r.state, 0) + 1
    return {"start": start, "end": end, "attendance_records": len(records), "states": totals,
            "by_unit": [{"unit": k, **v} for k,v in sorted(by_unit.items())]}

@app.get("/api/reports/training")
def training_report(db: Session = Depends(get_db), user=Depends(get_current_user)):
    rows = db.query(Score).all()
    grouped = {}
    people = {}
    for r in rows:
        key = r.training.title
        grouped.setdefault(key, []).append(r.score)
        people.setdefault(r.soldier_id, []).append(r.score)
    subjects = []
    for title, vals in sorted(grouped.items()):
        avg = round(sum(vals)/len(vals), 2)
        subjects.append({"training": title, "count": len(vals), "average": avg,
                         "excellent": sum(v >= 9 for v in vals), "good": sum(7 <= v < 9 for v in vals),
                         "pass": sum(5 <= v < 7 for v in vals), "below": sum(v < 5 for v in vals)})
    individuals = []
    for sid, vals in people.items():
        soldier = db.get(Soldier, sid)
        if soldier:
            avg = round(sum(vals)/len(vals), 2)
            individuals.append({"code": soldier.code, "full_name": soldier.full_name, "unit": soldier.unit,
                                "count": len(vals), "average": avg, "classification": classify_score(avg)})
    individuals.sort(key=lambda x: (x["unit"], x["full_name"]))
    return {"subjects": subjects, "individuals": individuals}

@app.get("/api/reports/personnel.csv")
def personnel_csv(start: date, end: date, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if end < start: raise HTTPException(400, "Khoảng ngày không hợp lệ")
    output=io.StringIO(); w=csv.writer(output)
    w.writerow(["Ngày","Mã quân nhân","Họ và tên","Đơn vị","Tình trạng","Ghi chú"])
    for r in db.query(Attendance).filter(Attendance.work_date >= start, Attendance.work_date <= end).order_by(Attendance.work_date, Attendance.soldier_id):
        w.writerow([r.work_date,r.soldier.code,r.soldier.full_name,r.soldier.unit,r.state,r.note])
    data=("\ufeff"+output.getvalue()).encode("utf-8")
    return StreamingResponse(io.BytesIO(data),media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":"attachment; filename=bao_cao_quan_so.csv"})

@app.get("/api/reports/training.csv")
def training_csv(db: Session = Depends(get_db), user=Depends(get_current_user)):
    output=io.StringIO(); w=csv.writer(output)
    w.writerow(["Mã quân nhân","Họ và tên","Đơn vị","Số nội dung","Điểm trung bình","Xếp loại"])
    rows=db.query(Score).all(); grouped={}
    for r in rows: grouped.setdefault(r.soldier_id,[]).append(r.score)
    for sid, vals in grouped.items():
        soldier=db.get(Soldier,sid)
        if soldier:
            avg=round(sum(vals)/len(vals),2)
            w.writerow([soldier.code,soldier.full_name,soldier.unit,len(vals),avg,classify_score(avg)])
    data=("\ufeff"+output.getvalue()).encode("utf-8")
    return StreamingResponse(io.BytesIO(data),media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition":"attachment; filename=bao_cao_huan_luyen.csv"})

@app.get("/api/users")
def list_users(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403, "Chỉ quản trị viên được quản lý tài khoản")
    return [{"id":u.id,"username":u.username,"role":u.role} for u in db.query(User).order_by(User.username).all()]

@app.post("/api/users")
def create_user(data: UserIn, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403, "Chỉ quản trị viên được quản lý tài khoản")
    if data.role not in ("admin", "editor", "viewer"): raise HTTPException(400, "Vai trò không hợp lệ")
    if db.query(User).filter(User.username == data.username).first(): raise HTTPException(409, "Tên đăng nhập đã tồn tại")
    obj=User(username=data.username, password_hash=pwd_context.hash(data.password), role=data.role)
    db.add(obj); db.commit(); log(db,user,"Tạo tài khoản",f"{data.username} ({data.role})")
    return {"ok":True}


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db), user=Depends(get_current_user)):
    today = date.today()
    return {
        "total_soldiers": db.query(Soldier).count(),
        "active_soldiers": db.query(Soldier).filter(Soldier.status == "Đang công tác").count(),
        "today_attendance": db.query(Attendance).filter(Attendance.work_date == today).count(),
        "training_count": db.query(Training).count()
    }

@app.get("/api/soldiers")
def soldiers(q: str = "", unit: str = "", db: Session = Depends(get_db), user=Depends(get_current_user)):
    query = db.query(Soldier)
    if q: query = query.filter((Soldier.full_name.ilike(f"%{q}%")) | (Soldier.code.ilike(f"%{q}%")))
    if unit: query = query.filter(Soldier.unit == unit)
    return query.order_by(Soldier.unit, Soldier.full_name).all()

@app.post("/api/soldiers")
def add_soldier(data: SoldierIn, db: Session = Depends(get_db), user=Depends(require_editor)):
    if db.query(Soldier).filter(Soldier.code == data.code).first():
        raise HTTPException(409, "Mã quân nhân đã tồn tại")
    obj = Soldier(**data.model_dump()); db.add(obj); db.commit(); db.refresh(obj)
    log(db, user, "Thêm quân nhân", data.code)
    return obj

@app.put("/api/soldiers/{item_id}")
def update_soldier(item_id: int, data: SoldierIn, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = db.get(Soldier, item_id)
    if not obj: raise HTTPException(404, "Không tìm thấy quân nhân")
    if db.query(Soldier).filter(Soldier.code == data.code, Soldier.id != item_id).first():
        raise HTTPException(409, "Mã quân nhân đã tồn tại")
    for k,v in data.model_dump().items(): setattr(obj,k,v)
    db.commit(); log(db,user,"Sửa quân nhân",data.code); return obj

@app.delete("/api/soldiers/{item_id}")
def delete_soldier(item_id: int, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj = db.get(Soldier,item_id)
    if not obj: raise HTTPException(404,"Không tìm thấy quân nhân")
    db.delete(obj); db.commit(); log(db,user,"Xóa quân nhân",str(item_id)); return {"ok":True}

@app.get("/api/attendance")
def attendance(day: Optional[date] = None, db: Session = Depends(get_db), user=Depends(get_current_user)):
    q = db.query(Attendance)
    if day: q = q.filter(Attendance.work_date == day)
    return [{"id":a.id,"soldier_id":a.soldier_id,"code":a.soldier.code,"full_name":a.soldier.full_name,"unit":a.soldier.unit,"work_date":a.work_date,"state":a.state,"note":a.note} for a in q.order_by(Attendance.work_date.desc()).all()]

@app.post("/api/attendance")
def add_attendance(data: AttendanceIn, db: Session = Depends(get_db), user=Depends(require_editor)):
    if not db.get(Soldier,data.soldier_id): raise HTTPException(404,"Không tìm thấy quân nhân")
    obj = db.query(Attendance).filter_by(soldier_id=data.soldier_id,work_date=data.work_date).first()
    if obj:
        obj.state=data.state; obj.note=data.note
    else:
        obj=Attendance(**data.model_dump()); db.add(obj)
    db.commit(); log(db,user,"Cập nhật điểm danh",f"{data.soldier_id} - {data.work_date} - {data.state}")
    return {"ok":True}

@app.get("/api/training")
def trainings(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(Training).order_by(Training.training_date.desc()).all()

@app.post("/api/training")
def add_training(data: TrainingIn, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj=Training(**data.model_dump()); db.add(obj); db.commit(); db.refresh(obj)
    log(db,user,"Thêm nội dung huấn luyện",data.title); return obj

@app.delete("/api/training/{item_id}")
def delete_training(item_id: int, db: Session = Depends(get_db), user=Depends(require_editor)):
    obj=db.get(Training,item_id)
    if not obj: raise HTTPException(404,"Không tìm thấy nội dung")
    db.delete(obj); db.commit(); log(db,user,"Xóa nội dung huấn luyện",str(item_id)); return {"ok":True}

@app.get("/api/scores")
def scores(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return [{"id":s.id,"soldier_id":s.soldier_id,"full_name":s.soldier.full_name,"code":s.soldier.code,"training_id":s.training_id,"training_title":s.training.title,"score":s.score,"classification":s.classification,"note":s.note} for s in db.query(Score).order_by(Score.id.desc()).all()]

@app.post("/api/scores")
def add_score(data: ScoreIn, db: Session = Depends(get_db), user=Depends(require_editor)):
    if not db.get(Soldier,data.soldier_id) or not db.get(Training,data.training_id):
        raise HTTPException(404,"Không tìm thấy quân nhân hoặc nội dung huấn luyện")
    obj=db.query(Score).filter_by(soldier_id=data.soldier_id,training_id=data.training_id).first()
    if obj:
        for k,v in data.model_dump().items(): setattr(obj,k,v)
    else:
        obj=Score(**data.model_dump()); db.add(obj)
    db.commit(); log(db,user,"Cập nhật điểm huấn luyện",f"{data.soldier_id}/{data.training_id}")
    return {"ok":True}

@app.get("/api/export/soldiers.csv")
def export_soldiers(db: Session = Depends(get_db), user=Depends(get_current_user)):
    output=io.StringIO(); w=csv.writer(output)
    w.writerow(["Mã quân nhân","Họ và tên","Đơn vị","Chức vụ","Cấp bậc","Trạng thái","Ghi chú"])
    for s in db.query(Soldier).order_by(Soldier.unit,Soldier.full_name):
        w.writerow([s.code,s.full_name,s.unit,s.position,s.rank,s.status,s.note])
    data=("\ufeff"+output.getvalue()).encode("utf-8")
    return StreamingResponse(io.BytesIO(data),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=quan_so.csv"})

@app.get("/api/export/scores.csv")
def export_scores(db: Session = Depends(get_db), user=Depends(get_current_user)):
    output=io.StringIO(); w=csv.writer(output)
    w.writerow(["Mã quân nhân","Họ và tên","Nội dung","Điểm","Xếp loại","Ghi chú"])
    for s in db.query(Score).order_by(Score.id):
        w.writerow([s.soldier.code,s.soldier.full_name,s.training.title,s.score,s.classification,s.note])
    data=("\ufeff"+output.getvalue()).encode("utf-8")
    return StreamingResponse(io.BytesIO(data),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=ket_qua_huan_luyen.csv"})

@app.get("/api/audit")
def audit(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if user.role != "admin": raise HTTPException(403,"Chỉ quản trị viên được xem nhật ký")
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200).all()

app.mount("/", StaticFiles(directory="static", html=True), name="static")
