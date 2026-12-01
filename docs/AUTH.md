# 로그인과 세션

2026-12-01. [서버 암호화 프로필 설계](SERVER_PROFILE_DESIGN.md) 6절의 인증 단계 중 **카카오 로그인·세션·계정 삭제**를 구현했다.

**상태: 꺼져 있다.** `.env.auth`가 없고 `database/009_member_auth.sql`은 **운영 DB에 적용하지 않았다.** 이때 계정 화면은 브라우저 가족 관리만 보여 주고 로그인은 준비 중이라고 표시한다([검색 화면](SEARCH_SCREEN.md)). 실제 카카오와 연결해 본 적은 없다. 가족 정보·검색 조건은 로그인해도 서버에 저장하지 않는다.

## 흐름

1. `/account` → "카카오로 로그인" → `/auth/kakao/start`가 일회용 `state`를 쿠키에 두고 카카오로 보낸다.
2. `/auth/kakao/callback`은 `state`가 이 브라우저의 쿠키와 같을 때만 코드를 교환해 **회원번호만** 확인한다. 추가 동의 항목을 요청하지 않고 접근 토큰은 저장하지 않는다.
3. 처음이면 `pending` 회원을 만든다. 운영자가 승인해야 로그인된다(지인용 비공개). 승인 대기는 최대20명.
4. 로그아웃·계정 삭제는 같은 사이트의 POST와 CSRF 값이 필요하다. 삭제는 회원·로그인 수단·세션을 **실제로 지운다.**

## 저장하는 것 (`bene_fit_member` 스키마)

| 테이블 | 내용 |
|---|---|
| `member` | 번호, 상태(`pending`·`active`·`blocked`) |
| `member_credential` | 제공자, 회원번호의 비밀 키 해시(HMAC-SHA256). 원래 번호·이름·이메일 없음 |
| `member_session` | 세션 토큰의 해시, 만료, 마지막 사용 |

해시한 회원번호도 개인을 가리키는 정보다. 개인정보 테이블이므로 업무 테이블과 달리 소프트 삭제·삭제 거절 트리거를 붙이지 않는다.

## 보안 설정

- 세션 최대14일, 3일 미사용 시 만료. 만료 세션은 다음 로그인 때 지운다.
- 쿠키 `HttpOnly`·`SameSite=Lax`, 되돌아오는 주소가 https면 `Secure`.
- 계정 경로는 설정한 주소의 `Host`만 받는다. POST는 `Origin`·CSRF 값·요청 크기를 확인한다.
- 로그인 시작·콜백은 접속 주소당 1분10회. 서버 메모리에만 있어 재시작하면 초기화된다.
- 카카오 응답·코드·토큰을 로그나 화면에 남기지 않는다.

## 켜는 방법

카카오 개발자 앱 등록은 직접 해야 한다. 앱에서 카카오 로그인을 활성화하고 Redirect URI에 `http://127.0.0.1:8765/auth/kakao/callback`을 등록한 뒤 REST API 키(클라이언트 시크릿을 쓰면 함께)를 확인한다. 콘솔의 현재 화면과 필수 설정은 이 문서에서 확인하지 않았다.

```powershell
.venv-embedding\Scripts\python.exe scripts/auth.py init
```

생성된 `.env.auth`에 카카오 값을 채운다. `AUTH_SECRET_KEY`는 이미 들어 있다. **이 키를 잃거나 바꾸면 기존 회원을 알아볼 수 없다.** Git·DB 덤프에 넣지 않고 따로 보관한다. 009를 DB에 적용하고 웹 서버를 다시 시작한다. 적용 명령은 아직 만들지 않았다. 시험은 `AUTH_DATABASE`로 복원 DB를 지정한다.

```powershell
.venv-embedding\Scripts\python.exe scripts/auth.py list
```

```powershell
.venv-embedding\Scripts\python.exe scripts/auth.py approve <번호>
```

## 확인

```powershell
.venv-embedding\Scripts\python.exe scripts/test_auth.py --native bene_fit_restorecheck_20261201
```

통과: 설정 검사, 카카오 응답 검사(가짜 제공자), state 불일치 거절, 승인 대기·승인·차단, 쿠키 속성, CSRF·Origin·형식 거절, 로그아웃, 만료·미사용 세션, 계정 삭제 후0행, 대기 상한, 요청 제한. 복원 DB의 한 트랜잭션에서 실행해 롤백했다. 내장 브라우저에서 가짜 제공자와 롤백 DB로 로그인·로그아웃·계정 삭제 화면을 확인했다.

## 아직 없는 것

- 실제 카카오 연결 확인, 운영 DB 적용
- HTTPS와 외부 접속(서버는 127.0.0.1 전용), 웹 프레임워크(표준 라이브러리 서버를 유지)
- 앱 전용 DB 계정(지금은 DB 소유자 계정을 쓴다)
- 접근 기록, 동의, 암호화 프로필 저장, 백업30일 파기
