"""
[LAB 3] 내 메모만 보기 — 사용자와 메모 연결 (외래 키 · 세션 인증)
=====================================================================
목표
  - memo 테이블에 user_id 외래 키(ForeignKey)를 추가해 '누구의 메모인지' 저장한다.
  - 로그인한 사용자를 찾는 get_current_user() 를 의존성으로 만들어 모든 메모 API 에 적용한다.
  - 조회·수정·삭제는 '내 메모' 안에서만 하도록 필터를 건다. (남의 메모는 404)
  - 메모 목록을 JSON 대신 HTML 페이지(memos.html)로 보여 준다.

★ 테이블 구조가 바뀌었습니다
  SQLite: 이 LAB 폴더의 memo.db 는 새로 만들어지므로 그대로 실행하면 됩니다.
  MySQL : 기존 memo 테이블에 user_id 가 없어서 오류가 납니다. 실습용이므로
          DROP TABLE memo; 후 다시 실행하세요. (create_all 은 기존 테이블을 바꾸지 않습니다)

실행
  uvicorn main:app --reload
  /docs 에서 signup → login → POST /memos/ 몇 개 → 브라우저로 http://127.0.0.1:8000/memos/
점검
  python check_lab.py
=====================================================================
"""
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.templating import Jinja2Templates
from passlib.context import CryptContext
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Column, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI(title="마이 메모 앱")
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)
templates = Jinja2Templates(directory="templates")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./memo.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True)
    email = Column(String(200))
    hashed_password = Column(String(512))


class UserCreate(BaseModel):
    username: str
    email: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


# ---------------------------------------------------------------
# [STEP 1] Memo 모델에 사용자 연결
#   user_id = Column(Integer, ForeignKey("users.id"))   ← users 테이블의 id 를 가리킴
#   title / content 는 nullable=False (빈 값 저장 방지)
#   user = relationship("User")                         ← memo.user 로 작성자 객체 접근
# ---------------------------------------------------------------
class Memo(Base):
    __tablename__ = "memo"
    id = Column(Integer, primary_key=True, index=True)
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    title = Column(String(100),nullable=False)
    content = Column(String(1000),nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"),nullable=False)
    user = relationship("User") # Memo객체에서 그 메모를 쓴 User객체로 바로 접근하게 해주는 설정
    # TODO: user_id 외래 키, nullable=False, relationship 추가


class MemoCreate(BaseModel):
    title: str
    content: str


class MemoUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class MemoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None = None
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
# [STEP 2] 로그인한 사용자 찾기 (의존성)
#   username = request.session.get("username")
#   None 이면           raise HTTPException(401, "Not authorized")
#   DB 에서 User 조회 → 없으면 raise HTTPException(404, "User not found")
#   return user
#   ※ 원본 코드는 이 5줄을 메모 API 네 곳에 복사해 두었습니다. 함수로 빼서
#     Depends(get_current_user) 로 받으면 한 곳만 고치면 됩니다.
# ---------------------------------------------------------------
def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    username = request.session.get("username")
    if username is None:
        raise HTTPException(401, "Not authorized")
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

# 회원가입 · 로그인 · 로그아웃 (LAB 2 와 동일)
@app.post("/signup")
def signup(signup_data: UserCreate, db: Session = Depends(get_db)):
    hashed_password = get_password_hash(signup_data.password)
    new_user = User(username=signup_data.username, email=signup_data.email,
                    hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "Account created successfully", "user_id": new_user.id}


@app.post("/login")
def login(request: Request, signin_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == signin_data.username).first()
    if user and verify_password(signin_data.password, user.hashed_password):
        request.session["username"] = user.username
        return {"message": "Logged in successfully"}
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.post("/logout")
async def logout(request: Request):
    request.session.pop("username", None)
    return {"message": "Logged out successfully"}


# ---------------------------------------------------------------
# [STEP 3] 메모 생성: 작성자 기록
#   user: User = Depends(get_current_user) 로 로그인 사용자를 받고
#   Memo(user_id=user.id, title=..., content=...) 로 저장
# ---------------------------------------------------------------
@app.post("/memos/", response_model=MemoOut)
def create_memo(memo: MemoCreate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    new_memo = Memo(user_id = user.id, title = memo.title, content= memo.content)
    db.add(new_memo)
    db.commit()
    db.refresh(new_memo)
    return new_memo



# ---------------------------------------------------------------
# [STEP 4] 내 메모 목록 → HTML 페이지
#   memos = db.query(Memo).filter(Memo.user_id == user.id).all()
#   return templates.TemplateResponse(request, "memos.html", {"memos": memos})
#   (templates/memos.html 의 TODO 도 함께 완성하세요)
# ---------------------------------------------------------------
@app.get("/memos/")
def list_memos(request: Request, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    memos = db.query(Memo).filter(Memo.user_id == user.id).all()
    return templates.TemplateResponse(request, "memos.html", {"memos": memos})


# ---------------------------------------------------------------
# [STEP 5] 수정 · 삭제: '내 메모'에서만 찾기
#   db.query(Memo).filter(Memo.id == memo_id, Memo.user_id == user.id).first()
#   → 남의 메모 id 를 넣어도 None → 404  (존재 여부조차 알려 주지 않음)
# ---------------------------------------------------------------
@app.put("/memos/{memo_id}", response_model=MemoOut)
def update_memo(memo_id: int, memo: MemoUpdate, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    my_memo = db.query(Memo).filter(Memo.id == memo_id, Memo.user_id == user.id).first()
    if my_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    if memo.title is not None:
        my_memo.title = memo.title
    if memo.content is not None:
        my_memo.content = memo.content
    db.commit()
    db.refresh(my_memo)
    return my_memo

@app.delete("/memos/{memo_id}")
def delete_memo(memo_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    # ===== TODO: 이 부분을 완성하세요 (위 설명의 순서를 따라가세요) =====
    my_memo = db.query(Memo).filter(Memo.id == memo_id, Memo.user_id == user.id).first()
    if my_memo is None:
        raise HTTPException(status_code=404, detail="메모를 찾을 수 없습니다")
    db.delete(my_memo)
    db.commit()
    return {"message": "Memo deleted"}


@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse(request, "home.html", {"app_name": "마이 메모 앱"})


@app.get("/about")
async def about():
    return {"message": "이것은 마이 메모 앱의 소개 페이지입니다."}
