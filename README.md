# Bene_Fit

내 삶에 딱 맞는 혜택. AI 기반 개인 맞춤형 생활 혜택 플랫폼.

전국 공통 주거·복지 제도부터 시작하고, 이후 지역별 혜택으로 확장합니다. 초기 사용성 검증은 대전 지인 중심으로 진행합니다.

제도 상세에서 조건 검토 상태를 확인할 수 있습니다. 사실·선택 질문 연결과 브라우저 조건 계산기를 구현했으며, 현재 실제 규칙은 미승인이라 자격을 계산하지 않습니다. [구현 범위와 검증](docs/RULE_ENGINE.md).

현재는 로컬 개발용 프로토타입입니다. 공공데이터를 PostgreSQL 17로 이전하고 웹 목록·상세 조회를 연결했습니다. 선택형 가족 탐색과 원문 근거를 제공하며 개인정보는 선택 시 브라우저에 암호화 저장합니다. KURE-v3 의미 검색을 PostgreSQL pgvector에 연결했습니다. 수집된 설명 조각77,683개를 고유 벡터77,681개로 검색하며 원문 근거와 위치를 제공합니다. 자동 자격 판정은 미구현입니다. 로컬 모델이 검증된 원문 인용을 선별하는 요약을 제공하며 자유서술형 생성 답변과 구분합니다.

선택 임베딩 모델은 KURE-v3 1024차원/GPU float16입니다. 실제 비교 결과와 정리 상태는 [GPU 실측 보고서](docs/EMBEDDING_GPU_COMPARISON.md)를 참고하세요. 대량 생성은 GPU float16/배치8, 온라인 검색어는 CPU float32로 처리합니다. 실행·재개 방법은 [PostgreSQL 임베딩](docs/POSTGRES_EMBEDDINGS.md)을 참고하세요.

집 데스크탑의 DB 저장 경로는 `D:\Bene_Fit\postgres`입니다. 시작할 때 `docker compose -f compose.postgres.yaml -f compose.postgres.d-drive.yaml up -d`를 사용합니다. 회사 노트북 백업 대신 API로 새 수집·적재했고 원본 대조 및 웹 조회를 확인했습니다. 중앙부처 복지 상세99/461건과 지자체 상세30/4,837건을 확보했습니다. 중앙부처는 HTTP429 이후 중단했고, 상세 전량 확보는 미완료입니다. 최신 실행 기록은 [데스크탑 인수인계](docs/DESKTOP_HANDOFF.md)를 확인하세요.

## 설계 문서

- **[다음 작업 인수인계 · 시작 방법과 남은 작업](docs/NEXT_SESSION_HANDOFF.md)**

- **[데스크탑 인수인계 · 현재 상태와 실행 순서](docs/DESKTOP_HANDOFF.md)**
- [현재 설계 및 MVP 요구사항](docs/DESIGN.md)
- [공식 데이터 소스 조사와 검증 계획](docs/DATA_SOURCES.md)
- [RAG 및 기술 후보](docs/ARCHITECTURE.md)
- [RTX 4070 Ti 임베딩 모델 실측 비교](docs/EMBEDDING_GPU_COMPARISON.md)
- [전체 코퍼스 검색 평가 기준선](docs/SEARCH_EVALUATION.md)
- [추가 근거·요약·증분 갱신 진행 기록](docs/SEQUENTIAL_DEVELOPMENT.md)
- [행복주택 규칙 검토 자료](docs/RULE_REVIEW_PACKET.md)
- [사실·질문 연결과 브라우저 조건 계산](docs/RULE_ENGINE.md)
- [행복주택 공고·일정·기준일 검토 연결](docs/NOTICE_REVIEW.md)
- [행복주택 첨부 PDF 기준일·완화 범위 검토](docs/NOTICE_ATTACHMENT_REVIEW.md)
- [대전 지인 사용성 테스트 준비](docs/USER_TEST_PLAN.md)
- [PostgreSQL DB 설계·ERD·이전 계획](docs/DATABASE.md)
- **[DB 구성도 · 실제 테이블·PK·FK ERD](docs/DB_ERD.md)**
- [오로르 기준 코드·DB 컨벤션](docs/CONVENTIONS.md)
- [PostgreSQL 실행·적재·백업·데스크탑 복원](docs/POSTGRES_OPERATIONS.md)
- [주요 결정](docs/DECISIONS.md)
- [진행 계획](docs/ROADMAP.md)
- [인수인계](docs/HANDOFF.md)

공식 근거를 바탕으로 혜택을 탐색하고 조건을 비교하는 서비스입니다. 최종 자격 결정은 해당 기관의 심사에 따릅니다.

## DB 구성도

```mermaid
flowchart LR
    S[원천·수집] --> R[src_record / src_snapshot]
    R --> B[benefit / benefit_ver]
    B --> A[aply_round · 모집 회차]
    B --> D[doc / doc_chunk]
    D --> E[rule_evidence]
    B --> N[rule_set / rule_node]
    E --> N
    N --> Q[rule_question / question]
    D --> I[emb_input · 입력 문자열]
```

현재 PostgreSQL 기본20개와 벡터 테이블1개, 총21개입니다. [전체 PK·FK 구성도](docs/DB_ERD.md)에서 확인할 수 있습니다.

## API 연결 확인

로컬 인증키 입력과 실행 방법: [API 연결 확인](docs/API_CHECK.md). 7개 API 실호출과 목록 수집을 확인했습니다. [수집 검증 결과](docs/COLLECTION_RESULTS.md)를 참고하세요.

## 로컬 검색 목록

[정규화 데이터 및 검색 사용법](docs/CATALOG.md): 전체 16,196건, 중앙부처 검토 후보 1,509건. 전국 적용 여부는 미검증입니다.

## 브라우저에서 검색

`.venv-embedding\Scripts\python.exe scripts/serve_catalog.py` 실행 후 http://127.0.0.1:8765 접속. [로컬 화면 안내](docs/LOCAL_WEB.md). 임베딩 진행률은 `/progress`에서 확인합니다.

## 마이페이지·맞춤 후보

/my에서 상세 프로필을 암호화 저장하고 /recommended에서 관련 혜택을 탐색합니다. [개인정보 보관 및 추천 범위](docs/PROFILE.md).

## 선택형 가족 탐색 후속 (2026-11-27)

저장 없이 가족·목적 선택 후 필요한 질문만 받는 흐름으로 교체했다. 개인정보 질문은 모두 건너뛸 수 있고 저장을 원할 때만 암호화한다. 자격 규칙 연결은 아직 전이며 결과는 확인 필요로 표시한다. [실행·설계 상세](docs/GUIDED_SEARCH.md).

## 원본·검색 조각·조건 저장 (2026-11-27)

회사 노트북에서 원천 스냅샷과 내용 버전을 보관하고 88,458개 검색 조각, 101,080개 미승인 조건 초안을 생성해 PostgreSQL로 이전했다. 원문 위치·앞뒤 조각·관계 표현을 연결했다. 당시 시험 임베딩은 중단·삭제했다. 집 데스크탑에서는 새 데이터로 KURE-v3 전체 벡터 생성·활성화를 완료했다. 데스크탑 새 수집 결과의 건수는 별도 기록한다. 현재 원문 인용 선별 요약을 제공하며, 자유서술형 생성 답변과 자격 필터는 아직 미구현이다. [파이프라인 안내](docs/KNOWLEDGE_PIPELINE.md), [임베딩 검색·갱신](docs/EMBEDDING_SEARCH.md).

## 이전 시험 임베딩 모델

과거 BGE-M3 시험 후 데스크탑 실측으로 KURE-v3 1,024차원을 확정했다. config/embedding.json은 현재 KURE 설정이며 PostgreSQL 의미 검색이 활성화돼 있다. API 키 .env는 일반 텍스트이며 개인정보 프로필의 브라우저 암호화와 별개다.

## 수집 이후 검색 데이터 갱신

수집 후에는 원문 백업 → 정규화·문서 버전 생성 → PG 증분 적재 → 벡터 재사용·추가 생성 순서로 갱신합니다. [백업·단계별 검증과 실행](docs/SEQUENTIAL_DEVELOPMENT.md)을 먼저 확인하세요. 기존 SQLite 임베딩 처리기 refresh_search.py는 현재 PG 갱신 경로가 아닙니다.

```powershell
.venv-embedding\Scripts\python.exe scripts/sync_postgres.py
.venv-embedding\Scripts\python.exe scripts/sync_postgres.py --apply
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py build
```

현재 전체 생성이 실행 중이면 갱신을 차단합니다. 이 명령은 API를 새로 호출하거나 정기 수집을 예약하지 않습니다.
