"""
[LAB 2] 회원가입 · 로그인 · 로그아웃 (비밀번호 해시 + 세션)
=====================================================================
목표
  - 비밀번호를 그대로 저장하지 않고 bcrypt '해시'로 저장한다.
  - 로그인에 성공하면 서버가 세션에 username 을 기록하고,
    브라우저는 세션 쿠키를 받아 다음 요청부터 자동으로 함께 보낸다.
  - HTTPException 으로 401(인증 실패) 같은 상태 코드를 돌려준다.

새로 쓰는 것
  passlib(bcrypt)            : 비밀번호 해시/검증
  SessionMiddleware          : 서명된 쿠키에 세션 데이터를 저장 (itsdangerous 필요)
  request.session["key"]     : 세션 읽기/쓰기 (dict 처럼 사용)

실행
  uvicorn main:app --reload  →  /docs 에서 signup → login → me → logout 순서로 호출
  (Swagger UI 는 같은 브라우저라 쿠키가 자동으로 유지됩니다)
점검
  python check_lab.py
=====================================================================
"""
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI(title="마이 메모 앱")
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------
# [STEP 1] 세션 미들웨어 등록
#   app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)
#   secret_key 는 쿠키 위조를 막는 서명 키입니다. 실제 서비스에서는 코드에 적지 말고
#   환경 변수로 관리합니다.
# ---------------------------------------------------------------
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
# ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
# TODO: app.add_middleware(...) 로 SessionMiddleware 를 등록하세요
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# ---------------------------------------------------------------
# [STEP 2] 비밀번호 해시 도우미
#   pwd_context.hash("1234")          → "$2b$12$...." (매번 다른 값, 되돌릴 수 없음)
#   pwd_context.verify("1234", 해시)  → True / False
# ---------------------------------------------------------------
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    return pwd_context.verify(plain_password, hashed_password)


# DB 연결 (LAB 1 과 동일)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./memo.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ---------------------------------------------------------------
# [STEP 3] User 모델과 스키마
#   users 테이블: id(PK), username(String 100, unique=True, index=True),
#                 email(String 200), hashed_password(String 512)
#   UserCreate : username, email, password   (회원가입 요청)
#   UserLogin  : username, password          (로그인 요청)
#   ★ DB 에는 password 가 아니라 hashed_password 만 저장합니다.
# ---------------------------------------------------------------
class User(Base):
    __tablename__ = "users"
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True)
    email=Column(String(200))
    hashed_password=Column(String(512))
    # TODO: username, email, hashed_password 컬럼


class UserCreate(BaseModel):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    username: str
    email: str
    password: str
      # TODO: username: str, email: str, password: str


class UserLogin(BaseModel):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    username: str
    password: str
    # TODO: username: str, password: str


# 메모 모델과 스키마 (LAB 1 과 동일)
class Memo(Base):
    __tablename__ = "memo"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100))
    content = Column(String(1000))


class MemoCreate(BaseModel):
    title: str
    content: str


class MemoUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class MemoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    content: str


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------
# [STEP 4] 회원가입   POST /signup   body: {"username", "email", "password"}
#   hashed = get_password_hash(signup_data.password)
#   User(username=..., email=..., hashed_password=hashed) 저장
#   return {"message": "Account created successfully", "user_id": new_user.id}
# ---------------------------------------------------------------
@app.post("/signup")
def signup(signup_data: UserCreate, db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    hashed = get_password_hash(signup_data.password)
    new_user = User(username=signup_data.username, email=signup_data.email, hashed_password=hashed)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "Account created successfully", "user_id": new_user.id}


# ---------------------------------------------------------------
# [STEP 5] 로그인   POST /login   body: {"username", "password"}
#   user = username 으로 User 조회
#   user 가 있고 verify_password() 가 True 이면
#       request.session["username"] = user.username
#       return {"message": "Logged in successfully"}
#   아니면 raise HTTPException(status_code=401, detail="Invalid credentials")
#   ★ '아이디가 없음'과 '비밀번호 틀림'을 구분해서 알려 주지 않습니다. (보안)
# ---------------------------------------------------------------
@app.post("/login")
def login(request: Request, signin_data: UserLogin, db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    user = db.query(User).filter(User.username == signin_data.username).first() # DB에서 사용자를 찾기

    if user and verify_password(signin_data.password, user.hashed_password):
        request.session["username"] = user.username
        return {"message": "Logged in successfully"}
    raise HTTPException(status_code=401, detail="Invalid credentials")


# ---------------------------------------------------------------
# [STEP 6] 로그아웃   POST /logout
#   request.session.pop("username", None)   (없어도 오류 나지 않게 None)
#   return {"message": "Logged out successfully"}
# ---------------------------------------------------------------
@app.post("/logout")
async def logout(request: Request):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    request.session.pop("username", None)
    return {"message": "Logged out successfully"}


# ---------------------------------------------------------------
# [STEP 7] 내 정보   GET /me   (로그인 상태 확인용)
#   username = request.session.get("username")
#   None 이면 401 "Not authorized",  있으면 {"username": username}
# ---------------------------------------------------------------
@app.get("/me")
async def me(request: Request):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    username = request.session.get("username")
    if username is None:
        raise HTTPException(status_code=401, detail="Not authorized")
    return {"username": username}


# ---------------------------------------------------------------
# 메모 CRUD (LAB 1 과 동일 · 아직 로그인과 연결되지 않음 → LAB 3)
# ---------------------------------------------------------------
@app.post("/memos/", response_model=MemoOut)
def create_memo(memo: MemoCreate, db: Session = Depends(get_db)):
    new_memo = Memo(title=memo.title, content=memo.content)
    db.add(new_memo)
    db.commit()
    db.refresh(new_memo)
    return new_memo


@app.get("/memos/", response_model=list[MemoOut])
def list_memos(db: Session = Depends(get_db)):
    return db.query(Memo).all()


@app.put("/memos/{memo_id}", response_model=MemoOut)
def update_memo(memo_id: int, memo: MemoUpdate, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    if memo.title is not None:
        db_memo.title = memo.title
    if memo.content is not None:
        db_memo.content = memo.content
    db.commit()
    db.refresh(db_memo)
    return db_memo


@app.delete("/memos/{memo_id}")
def delete_memo(memo_id: int, db: Session = Depends(get_db)):
    db_memo = db.query(Memo).filter(Memo.id == memo_id).first()
    if db_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    db.delete(db_memo)
    db.commit()
    return {"message": "메모가 삭제되었습니다"}


@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse(request, "home.html", {"app_name": "마이 메모 앱"})


@app.get("/about")
async def about():
    return {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}
