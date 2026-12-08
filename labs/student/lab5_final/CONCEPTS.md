# LAB 5 개념 정리 · 예외 처리와 마무리

> 이 LAB 에서 **처음 나오는** 개념만 모았습니다. fetch 기본형은 `lab4_ui/CONCEPTS.md` 를 보세요.

## 한눈에 보기

```
실패도 정해진 모양으로:   상태 코드 + {"detail": "사람이 읽을 메시지"}

서버                                 화면 (fetch)
 중복 가입        → 400 + detail       status === 200 ? 성공 처리 : alert(detail)
 commit 실패      → rollback → 500
 로그인 실패      → 401 + 친절한 메시지
 비로그인 /memos/ → 303 → 홈 이동      (브라우저가 자동으로 따라감)
```

---

## 1. 상태 코드 고르기

| 코드 | 이름 | 의미 | 이 프로젝트 |
|---|---|---|---|
| 200 | OK | 성공 | 정상 응답 |
| 303 | See Other | 다른 곳으로 GET 다시 요청 | 비로그인 `/memos/` → `/` |
| 400 | Bad Request | 요청 내용이 잘못됨 (클라이언트 탓) | 중복 username |
| 401 | Unauthorized | 인증 필요·실패 | 로그인 실패, 비로그인 API |
| 404 | Not Found | 없음 | 없는/남의 메모 |
| 422 | Unprocessable Entity | 형식 검증 실패 (FastAPI 자동) | 필드 누락·타입 오류 |
| 500 | Internal Server Error | 서버 쪽 실패 | 저장 실패 후 rollback |

- **4xx = 요청한 쪽 문제**, **5xx = 서버 쪽 문제**.

## 2. 중복 검사 → 400 (STEP 1)

```python
existing_user = db.query(User).filter(User.username == signup_data.username).first()
if existing_user:
    raise HTTPException(status_code=400, detail="이미 동일 사용자 이름이 가입되어 있습니다.")
```
- unique 제약 위반(500)이 나기 **전에** 미리 조회해서 의미 있는 400 으로 알립니다.
- `raise` 하면 함수가 즉시 끝나므로 그 아래 `return` 은 실행되지 않습니다.

## 3. try / except 와 rollback (STEP 2)

**개념**: `commit()` 은 실제로 DB 에 쓰는 순간이라 실패가 가장 많이 나는 곳입니다. 실패하면 **되돌리고(rollback)** 정해진 오류로 알립니다.

```python
db.add(new_user)
try:
    db.commit()
    db.refresh(new_user)
except Exception:
    db.rollback()
    raise HTTPException(status_code=500, detail="회원가입이 실패했습니다. 기입한 내용을 확인해보세요")
return {"message": "회원가입을 성공했습니다"}
```

| 요소 | 의미 |
|---|---|
| `try:` | 실패할 수 있는 코드 |
| `except Exception:` | 예외가 나면 실행 |
| `db.rollback()` | 반쯤 진행된 트랜잭션 취소. 안 하면 세션이 실패 상태로 남아 다음 작업도 실패 |
| `raise HTTPException(...)` | 사용자에게 500 + 메시지 |

`commit` 이 실패하는 예: DB 연결 끊김, 동시에 같은 이름 가입(unique 위반), 길이 초과.

## 4. 트랜잭션 · rollback

**트랜잭션**: 전부 성공하거나 전부 취소돼야 하는 작업 묶음.

```
add(A) → add(B) → commit ✔   → A, B 둘 다 저장
add(A) → add(B) → commit ✗   → rollback → A, B 둘 다 없음 (반만 저장되는 일 없음)
```

## 5. 사용자 친화적 메시지 (STEP 3)

```python
raise HTTPException(status_code=401, detail="로그인을 실패했습니다.")
```
- `detail` 은 화면 alert 에 그대로 나오므로 **사용자가 읽을 문장**으로 씁니다.
- 아이디 없음 / 비밀번호 틀림은 여전히 같은 메시지 (보안).

## 6. 리디렉션 RedirectResponse (STEP 4)

**개념**: "이 주소 말고 저 주소로 가라" 고 응답합니다. 브라우저가 자동으로 그 주소로 다시 요청합니다.

```python
from fastapi.responses import RedirectResponse

@app.get("/memos/")
def list_memos(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("username")
    user = None
    if username:
        user = db.query(User).filter(User.username == username).first()
    if user is None:
        return RedirectResponse(url="/", status_code=303)
    ...
```

- **사람이 보는 페이지**는 401 JSON 대신 로그인 화면으로 보내는 게 자연스럽습니다.
- 그래서 이 경로는 401 을 던지는 `Depends(get_current_user)` 를 쓰지 않고 직접 조회합니다.
- JSON API(POST/PUT/DELETE)는 그대로 401 — 프로그램이 읽기 때문.
- `RedirectResponse` 기본값은 **307** (메서드 유지). **303** 은 "GET 으로 다시 요청" 이라 페이지 이동에 맞음.
- `raise` 가 아니라 **`return`** 입니다 (예외가 아니라 정상 응답).

| 코드 | 다음 요청 메서드 |
|---|---|
| 303 | 항상 GET |
| 307 | 원래 메서드 유지 (POST 면 POST) |

## 7. fetch 에서 상태 코드로 분기 (STEP 5~6)

**핵심**: `fetch` 는 401·500 같은 **오류 응답에도 `catch` 로 가지 않습니다.** 네트워크가 끊겼을 때만 `catch`. 그래서 `status` 를 직접 확인해야 합니다.

```javascript
fetch('/login', { method: 'POST', headers: {...}, body: JSON.stringify(data) })
    .then(response => response.json().then(body => ({ status: response.status, body: body })))
    .then(result => {
        if (result.status === 200) {
            alert(result.body.message);
            window.location.href = '/memos/';
        } else {
            throw new Error(result.body.detail || '로그인을 실패했습니다.');
        }
    })
    .catch(error => alert(error.message));
```

| 단계 | 하는 일 |
|---|---|
| 1번째 `.then` | `response.json()` 은 본문만 주고 상태 코드를 잃어버림 → `{status, body}` 로 묶어 넘김 |
| 2번째 `.then` | 200 이면 성공 처리, 아니면 `throw` 로 `catch` 로 보냄 |
| `.catch` | 실패 메시지(서버 detail 또는 네트워크 오류) 표시 |

| 응답 모양 | 접근 |
|---|---|
| 성공 `{"message": "..."}` | `result.body.message` |
| 실패 `{"detail": "..."}` | `result.body.detail` |

- `A || B` : A 가 없으면(`undefined`) B 를 씀 → 기본 메시지.
- `response.ok` (200~299 전부) 로 바꿔도 됩니다.

## 8. 화살표 함수

```javascript
response => response.json()           // = function (response) { return response.json(); }
result => { ... }                     // 여러 줄이면 { } 와 return 필요
() => ({ status: 1 })                 // 객체를 바로 돌려줄 땐 ( ) 로 감쌈
```

## 9. throw / catch (JavaScript)

```javascript
throw new Error('메시지');   // 실패를 발생시켜 가장 가까운 .catch 로 보냄
.catch(error => alert(error.message));
```
파이썬의 `raise` / `except` 와 같은 역할입니다.

---

## 용어 정리

| 용어 | 뜻 |
|---|---|
| **예외(Exception)** | 실행 중 발생한 오류 |
| **예외 처리** | 오류가 나도 정해진 방식으로 대응하는 것 (`try/except`) |
| **raise / throw** | 예외를 일부러 발생시킴 (Python / JS) |
| **트랜잭션** | 전부 성공 또는 전부 취소되는 작업 묶음 |
| **rollback** | 트랜잭션을 취소하고 이전 상태로 되돌림 |
| **IntegrityError** | unique·외래 키 같은 제약 위반 오류 |
| **리디렉션(Redirect)** | 다른 주소로 이동하라는 응답 (3xx) |
| **Location 헤더** | 리디렉션할 주소가 담긴 응답 헤더 |
| **4xx / 5xx** | 클라이언트 오류 / 서버 오류 |
| **화살표 함수** | `x => ...` 형태의 짧은 JS 함수 |
| **`\|\|` (OR 기본값)** | 왼쪽이 비어 있으면 오른쪽 값 사용 |

## 확인 방법

- 같은 이름으로 두 번 가입 → "이미 동일 사용자 이름이…" alert
- 틀린 비밀번호 → "로그인을 실패했습니다." alert
- 로그인 성공 → 자동으로 `/memos/`
- 로그아웃 후 주소창에 `/memos/` → 홈으로 이동
- F12 Network 에서 303 응답과 `Location: /` 헤더 확인

---

## 전체 과정 요약 (LAB 0 → 5)

| LAB | 새로 배운 것 |
|---|---|
| 0 | 라우팅, JSON 응답, Jinja2 템플릿, 경로·쿼리 매개변수, 422 |
| 1 | SQLAlchemy 모델, Pydantic 스키마, `Depends(get_db)`, CRUD, 404 |
| 2 | bcrypt 해시, 세션·쿠키, SessionMiddleware, 401 |
| 3 | 외래 키, relationship, 인증 의존성, 소유자 필터, 템플릿 for 문 |
| 4 | fetch, Promise `.then`, DOM, 서버 렌더링 + API 호출 |
| 5 | 400/500/303, try/except/rollback, RedirectResponse, status 분기 |
