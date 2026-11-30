# PostgreSQL KURE 생성·재개·검색

2026-11-30 최신: 고유 입력/완성 벡터77,681개, 설명 조각77,683개다. 증분480벡터 생성 후 활성화를 확인했다. 제도당1~4근거를 반환하며 대표 검색 순서는 유지한다. D 드라이브 Compose는 shared_buffers=1GB를 사용하고007_search_cache.sql의 pg_prewarm으로 벡터를 예열한다. 서버는 CPU 질의 모델을 미리 준비하고 embedding-status의 runtime.query_ready로 준비 상태를 알린다. 캐시는 퇴출될 수 있다. [실행 기록](SEQUENTIAL_DEVELOPMENT.md) 이후 아래77,201개 수치는 이전 기준선이다.

2026-11-28. KURE-v3 / revision 5b0494e801cd5cc21234012df1b83cfdb42b2065 / 1024차원 / L2 정규화.

## 실행 환경

- D:\Bene_Fit\postgres의 기존 PostgreSQL17.12/Alpine/로케일을 유지한다. 같은 이미지 digest에 pgvector0.8.7만 추가했다. extension 소스 commit도 Dockerfile에 고정했다.
- 기본 Compose와 D 드라이브 override를 함께 사용한다. DB 접속·비밀번호는 기존 Git 제외 .env.postgres를 유지한다.
- 이전 백업: D:\Bene_Fit\backups\bene_fit-pre-vector.dump. 실제 기존 제도16,196건을 유지한 채 이미지만 교체했다.
- 최초 빈 DB는 기존 코어 DDL/이전 절차부터 수행한다. 이미 적재된 DB에 importer를 다시 실행하지 않는다.

```powershell
docker compose -f compose.postgres.yaml -f compose.postgres.d-drive.yaml up -d --build
.venv-embedding\Scripts\python.exe scripts/prepare_embedding_model.py
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py init
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py build --limit 32
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py status
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py build
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py activate
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py search "행복주택 복학 예정"
.venv-embedding\Scripts\python.exe scripts/serve_catalog.py
```

## 데이터와 중단·재개

- 모델은 config_hash로 등록한다. 이름·revision·차원·정규화·접두사·최대길이·문서 정밀도가 달라지면 다른 모델이다. 배치/기기 경로/질의 기기는 식별에서 분리한다.
- 원문·조각·입력 문자열·벡터를 분리한다. emb_vector는 모델ID+input_hash에 대해 한 행이다. 같은 문장이 여러 조각·버전에 있어도 재인코딩하지 않는다.
- 대상은 current_doc_chunk에 연결된 활성 emb_input뿐이다. 원천 조건 코드는 입력 해시가 없어 인코딩하지 않는다. 개인 프로필을 읽거나 모델 입력에 포함하지 않는다.
- 전체 기준: 77,201개 고유 입력이 77,203개 설명 조각을 커버한다. 조건 코드 조각까지 포함한 전체 88,101개와 구분한다.
- PostgreSQL advisory lock으로 동시 작성자를 거절한다. 32개 입력 단위의 트랜잭션으로 저장하며 오류/중단 시 미완료 블록만 다시 계산한다. 완료한 벡터 내용은 덮어쓰지 않는다.
- 입력 SHA256·차원·유한값·양의 norm을 확인한다. 입력이 컨텍스트를 넘으면 묵시적 잘림 없이 중단한다.
- 미완료 모델의 활성화는 거절한다. 전체 커버리지 확인 후 활성 모델 전환은 한 트랜잭션으로 수행한다. 활성화 전 웹은 키워드 폴백을 표시한다.
- 진행 기록은 data/knowledge/pg-embedding-progress.json. 파일의 running=true만으로 실제 프로세스 생존을 단정하지 않는다. 실제 DB status와 프로세스를 함께 확인한다.

## 기기·정밀도

대량 생성은 CUDA float16, 온라인 검색어는 CPU float32다. query:/passage: 접두사와 동일한 모델/출력 차원/정규화를 사용한다. AURORE가 GPU 대부분을 사용하므로 온라인 검색은 CPU로 공존한다. CPU 검색은 GPU 오류 후의 묵시적 폴백이 아니라 config의 명시적 query_device 설정이다.

초기 배치2로 실제32개 저장을 확인한 후, GPU 여유를 확인해 배치8로 변경했다. 최초8개 입력의 배치2/8 최소 cosine=0.9999976을 확인했다. GPU 파일럿과 CPU 질의8개 최소 cosine=0.9999989, CPU warm 질의3회 약267/291/273ms였다. 이것은 검색어 인코딩 시간이며 DB·HTTP 시간을 포함하지 않는다. 설정은 초기 비교 실험과 분리해 기록한다.

GPU 생성 중에는 기존에 허용된 방식으로 AURORE supervisor/상주 모델을 잠시 내리고, 생성 종료 후 복구한다. 복구용 기록은 data/knowledge/ollama-before-build.json. AURORE 코드·DB·모델 파일은 변경하지 않는다.

## 검색·웹

정확 코사인 검색을 먼저 사용한다. 벡터 컬럼은 STORAGE PLAIN으로 인라인 저장하여 TOAST 추가 접근을 줄인다. 기존 데이터는 백업 후 VACUUM FULL로 저장 배치만 재작성했다. 활성 벡터 키에 partial index를 두고 VACUUM하여 진행률 집계가 벡터 본문을 읽지 않게 한다. 거리·현재 조각을 materialized CTE로 계산하고 로컬 서버의 검색은 잠금으로 순차 처리한다. 쿼리는 20초 제한을 두며 실패 시 화면이 키워드 폴백을 표시한다. 현재 문서와 활성 입력·벡터만 조회하고, 한 제도에서 가장 유사한 근거 하나씩 반환한다. 큰 원문·메타데이터는 상위 결과를 정한 후 결합한다. ANN은 실제 지연과 근거 recall을 측정한 후 도입한다.

POST나 가족 프로필 전송 없이 /api/semantic에는 공개 검색어 q, 넓은 purpose, 주거·생활비의 지원 종류 intent만 허용한다. intent는 분야별8개 열거값을 검사하고 고정된 공개 검색 문구로 바꾼다. 개인 답변은 허용하지 않는다. 결과는 제도ID·조각ID·본문·원문 위치·출처·cosine·확인 필요 상태를 포함한다. cosine은 자격 확률이 아니다. /progress 및 /api/embedding-status에서 실제 모델과 커버리지를 표시한다.

## 검증

- test_postgres_schema.cjs: PGlite 코어·규칙 제약 검사. pgvector 검사를 대신하지 않는다.
- test_pg_embeddings.py: 네이티브 PG vector 차원/0벡터/불변/소프트삭제/작성자 잠금 검사. 합성 변경은 롤백한다.
- migrate_postgres.py --verify: 원문·메타데이터·해시·전체 조각 위치·조건 payload·근거·주거 원본 대조.
- test_pg_catalog.py: 실제 데이터와 HTTP 목록·상세·민감 경로·활성 상태별 의미 검색 확인.

실제 완성 상태와 최신 검증 결과는 HANDOFF.md / DESKTOP_HANDOFF.md에 기록한다. 문서의 실행 명령이 실행 완료를 의미하지 않는다.

2026-11-28 실제 HTTP 3개 공개 질의 검사: 첫 모델 로딩 포함18.709초, 이후8.504/8.659초, 각20개 근거·위치 반환. 아직 빠른 응답 수준은 아니며 전국 전체 제도 검색 품질 검증이나 자격 정확도를 뜻하지 않는다. 지연/근거 회수율을 함께 측정해 후속 최적화한다. 원시 기록은 Git 제외 data/knowledge/pg-http-validation.json.

## 2026-11-28 접속 세션 메모리 최적화

coverage()에서 work_mem=32MB를 해당 연결에 설정한다. 정렬·해시 연산별 한도이며 전체 프로세스 메모리 한도가 아니다. 서버 전역 설정·AURORE 설정·벡터 값은 바꾸지 않았다. current_doc_chunk가 이미 활성 입력을 검사하므로 중복 emb_input 결합을 제거하고, 입력 해시가 없는 조건 코드 조각은 명시적으로 제외한다.

읽기 전용 EXPLAIN ANALYZE에서 기존 집계는 임시 쓰기1,981블록, 검색은3,894블록이었다. 32MB 실험에서는 둘 다0블록이었다. 집계 실행4,412ms→599ms, 검색6,552ms→4,851ms였으나 캐시 영향이 있으므로 단일 측정으로 일반화하지 않는다.

동일한 합성 기준 벡터로4MB/32MB를 번갈아 측정한 SQL 시간은6.257/4.619/6.120/4.737초였다. 반환20건의 제도ID·조각ID·거리 전부 일치했고 설명 조각77,203개/고유 입력77,201개 커버리지를 유지했다. 검색 품질 평가는 아니며 모델 인코딩·HTTP 시간도 포함하지 않는다. 원시 기록: data/knowledge/search-profile-before.json, search-profile-32mb.json, search-memory-parity.json (Git 제외).

최적화 코드로 test_pg_catalog.py 통과 후 실행 중 웹 서버를 갱신했다. 동일 공개 질의의 실제 HTTP 시간17.319초(첫 모델 로딩 포함), 이후6.065/6.358초. 각20개 근거와 위치 및 확인 필요 상태 반환을 검사했다. 최초 로딩 지연은 여전히 남아 있다. 원시 기록 data/knowledge/pg-http-memory-optimized.json.
