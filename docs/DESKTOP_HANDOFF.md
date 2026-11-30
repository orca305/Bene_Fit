# 데스크탑 인수인계 · 최신 시작점

다음 작업자는 [다음 작업 인수인계](NEXT_SESSION_HANDOFF.md)를 먼저 읽는다. 현재 상태·시작 명령·별도 이전 자료·검증과 다음 작업을 한곳에 정리했다. 아래는 단계별 실행 이력이다.

## 첨부 PDF 기준일·완화 항목 검토 — 2026-11-30

- [NOTICE_ATTACHMENT_REVIEW.md](NOTICE_ATTACHMENT_REVIEW.md). 수원당수 공식 첨부69617331(PDF25쪽,583,314bytes)을 확보하고1·2·7·8·10쪽을 렌더링해 확인했다. 첨부의 판단 기준일2026-11-18과 범위가 다른 완화 항목 등8개를 정확한 쪽/추출문 위치에 연결했다. 전체 조건 검토는 아니다.
- 소득·총자산과 자동차, 대학생/청년, 최초 모집/재계약을 분리해 표시한다. HTML 접수 일정 충돌은 보존한다. 관측 기준일을 실제 규칙 적용일로 승인하지 않았다. DB·벡터·오로르 변경 없음.
- config/notice_attachment_pilot.json 및 review_notice_attachment.py. 고정 PDF/HTML/추출문 해시와 현재 후보가 맞아야 API에 부분 검토를 표시한다. 원본·페이지 JSON·검토 보고서는 Git 제외 data/review/ 아래다. 새 PC에서는 이 자료도 옮겨야 첨부 검토가 나타난다.
- 다음은 정정 전 원문과의 변경 범위 및 청년 경로의 전체 논리/예외 확인 후 명시적 제도-회차 연결이다. 규칙 승인0·회차0·사실1·질문 연결1 유지. 새 화면 시각 검증은 아직 미완료다.

## 공고별 일정·검토 자료 연결 — 2026-11-30

- [NOTICE_REVIEW.md](NOTICE_REVIEW.md). 행복주택 제도 상세/API에 LH·마이홈 공고 후보40건을 연결했다. 실제 제도/회차 승인 매핑은 하지 않았으며 aply_round0·승인0·사실1·질문 연결1 상태를 유지했다. DB 구조/벡터/원문/오로르 변경은 없다.
- 날짜를 공고일·목록 게시일·접수 시작/종료일로 구분하고 스냅샷/필드/행 위치를 보존한다. 공식 식별자가 같은 공고만 묶는다. 자격 기준일은 항상 미확정이며 정정·자격 완화는 차단 항목이다.
- 수원당수 정정 공고의 실제 공식 페이지에서11/30~12/2와8/18~19의 서로 다른 접수 안내를 검출했다. 기존 목록 날짜나 일반 조건으로 확정하지 않는다. 다음은 첨부 공고문과 정정 범위 확인이다.
- 검토 보고서는 data/review/housing-notices/ 아래 Git 제외. 원천 관측이 달라지면 과거 보고서 진단을 재사용하지 않는다. 실제 HTTP 및 원천/날짜/식별자/충돌/이력 검사 통과. 새 화면 시각 검증은 미완료다.

## 조건 계산·질문 연결 후속 — 2026-11-30

- [RULE_ENGINE.md](RULE_ENGINE.md) 우선 확인. 모집공고일 기준 신청자 나이 사실1개·질문1개를 기존 초안39세 상한 노드에 연결했다. 사실1개/질문164개/규칙 질문 연결1개/승인0개. 규칙은 draft/partial 및 unresolved 루트 그대로이며 자격을 계산하지 않는다.
- `/api/rules?id=...`와 상세 화면의 검토 상태 확인, 브라우저의 세 상태 조건 계산기를 구현했다. 개인 답변은 계산 중에도 서버에 보내지 않는다. 검토·효력일·현재 근거·질문·부분 범위 검사를 통과해야 계산한다. 합성 승인 fixture 검사와 실제 HTTP/롤백 검사가 통과했다.
- LH 안내와 수집 원문 일부 자산 기준이 달라 금액 조건 승인을 보류했다. 모집공고 적용일·예외·대상 검토부터 이어간다. 계산기는 전체 자격 판정이나 공고 접수 여부를 보장하지 않는다.
- `bene_fit-evidence-20261130.dump`를 별도 DB `bene_fit_restorecheck_20261130`에 복원했다. 정규화 자료 전량 및 벡터77,681개 내용 해시·생성시각 일치를 확인했다. 복원 DB는 연결 전 시점이므로 fact_def0, 운영 DB는1이다. 검증용 DB는 보존했다.
- 연결 후 새 백업은 `D:/Bene_Fit/backups/bene_fit-rule-pilot-20261130.dump`(446,858,689 bytes)다. 실제 복원을 검증한 것은 이전 evidence 덤프다. 원시 검사 기록은 Git 제외 data/knowledge/restore-validation-20261130.json과 rule-packet-http-validation.json이다.
- 새 화면의 실제 시각 확인은 CUA 연결 만료 후 Edge 접근이 허용되지 않아 미완료다. HTTP/JS 검증과 구분한다. 실제 지인 테스트·중앙429로 남은362건·지역4,807건 수집은 여전히 남아 있다. AURORE에는 이번에 변경을 하지 않았다.

## 순차 개발 최신 상태 — 2026-11-30

- 최신 실행과 남은 범위는 [진행 기록](SEQUENTIAL_DEVELOPMENT.md)을 먼저 읽는다. 아래 기존 기준선은 이전 단계 기록이다.
- 현재 제도16,196개, 문서 버전16,315개, 현재 조각88,581개, 설명 조각77,683개, 완성 벡터77,681개다. 중앙 상세99건/지자체30건을 반영해 새 버전119개·벡터480개를 추가했다. 중앙429 이후 재시도하지 않았다.
- 제도당 대표 근거와 추가 근거를 합쳐1~4개 반환한다. 기존24질문은 묶음 근거 Hit@5=24/24, 새8질문은8/8이다. 새 질문도 합성 개발 자료이며 사람의 독립 평가는 아니다. 무관 질문도 검색 후보는 반환한다.
- 원문 인용 요약은 기존 AURORE 로컬 모델이 고른 문장을 현재 원문과 대조한다. 실제 무관3·모호1질문에서 인용을 보류했다. 자유서술 답변·자격 판정은 구현하지 않았다. 승인 규칙·사실 정의·규칙 질문 연결은0개다.
- D 드라이브 Compose에 shared_buffers=1GB, pg_prewarm 예열과 CPU 질의 모델 준비를 추가했다. 최종 실제 검색3건은4.201~4.324초였다. 동시 부하 지표는 아니다.
- Edge에서 행복주택 추가 근거·인용과 집수리 선택 흐름을 확인했다. 지인 참여 검증은 아직이다. AURORE supervisor와12B/BGE 모델 상주를 복구했고 세 서비스 HTTP200을 확인했다.
- 갱신에는 sync_postgres.py를 사용한다. 현재 ID 집합·전체 자료 대조와 실패 시 트랜잭션 롤백 검사를 통과했다. 최종 덤프는 D:/Bene_Fit/backups/bene_fit-evidence-20261130.dump이며 별도 복원 시험은 남았다.


## 전체 코퍼스 검색 평가 기준선 — 2026-11-30

- 운영 pg_embeddings.search를 사용하는 읽기 전용 평가 CLI evaluate_pg_search.py와 지표·재개 검사 test_pg_search_evaluation.py 추가. 고정 합성24질문/지정제도20개를 설명 조각77,203개·고유 입력77,201개 전체에서 검색했다.
- 지정 제도 Hit@1=23/24, Hit@5=24/24, MRR@20=0.9792. 지정 근거 조각 Hit@1=19/24, Hit@5=20/24, MRR@20=0.8125. 미발견4문항 중3개는 다른 항목에 같은 문구가 있었고, 행복주택 예비신혼부부1문항은 필요한 문구가 표시되지 않았다.
- 이 질문은 모델 비교에 이미 사용한 합성 개발셋이며 독립/실사용 품질·자격 정확도 지표가 아니다. 현재 API의 제도별 근거1개 반환, 불완전 정답 표시, UI 재정렬·purpose/intent 변환 미평가 한계를 기록했다. 검색 모델·순위를 이24문항에 맞춰 변경하지 않았다.
- 최초2문항 실행 후22문항 재개, 최초2개 결과·시간 동일 보존 확인. 전체 완료 후 search 호출을 금지한 재실행도 통과하여 재검색·모델 로딩이 없음을 확인했다. 코퍼스/모델/질문 변경 시 재개를 거절한다.
- 보고서 docs/SEARCH_EVALUATION.md. 원시 근거·위치·시간은 Git 제외 data/knowledge/full-corpus-search-evaluation.json. 실제 실행 전후 코퍼스 해시 동일. DB/벡터/웹 검색 동작·AURORE 설정은 변경하지 않았다.
- 다음: 제도별 추가 근거 제공을 검토하고, 새 독립 질문·부정 사례에서 효과를 평가한다. 이전 Edge 최소화로 인한 화면 검증 제한은 이번 CLI 평가로 해결됐다고 간주하지 않는다.

## 주거·생활비 지원 종류 검색 연결 — 2026-11-29

- 기존에는 housingNeed/livingNeed가 브라우저 내 상위20건 재정렬에만 반영됐다. 이제 월세·보증금·공공임대·집수리, 일상 생활비·에너지 비용·긴급 지원·요금 감면의8개 지원 종류를 API intent 열거값으로 전달하여 전체 코퍼스 검색 단계에 반영한다. 구체적 종류가 있으면 넓은 분야 문구를 대체한다. 기타·미응답은 기존 분야 검색을 유지한다.
- 나이·지역·가족관계·거주 형태·소득 등 개인 답변은 여전히 브라우저 안에서만 사용한다. 서버는 q/purpose/intent만 허용하고 분야에 맞지 않는 종류·중복 값·개인 답변 필드를400으로 거절한다. 외부 AI 호출과 DB/벡터 변경은 없다.
- 실제 HTTP 비교: 집수리 선택 전 상위5건은 임대보증금 안내였고 선택 후 집수리/주거환경 개선 안내5건으로 바뀌었다. 에너지 선택 후 긴급복지 연료비·전기요금, 에너지복지요금, 에너지바우처 등이 상위에 나왔다. 고정 단어의 이름/근거 언급 수는 집수리0→5, 에너지1→5였다. 단2개 사례의 동작 확인이며 정답률·전체 품질·자격 정확도 지표가 아니다.
- 통과: test_guided.cjs(개인 답변 제외·잘못된/기타 종류·가족 암호화 회귀), test_web.py(허용/거절·실제 전달 문구), test_pg_catalog.py(원본 대조·HTTP 목록/상세·활성 검색·개인정보 차단). 실행 중 서버에 반영했다. 원시 비교는 Git 제외 data/knowledge/support-intent-baseline.json, support-intent-comparison.json.
- 브라우저 자동 검증은 Edge 창이 최소화돼 현재 CUA getApp이 상태를 읽지 못했다. launch_app 후에도 같아 이번 변경의 실제 화면 선택 흐름은 미검증으로 남긴다. API/JS 검사 통과와 구분한다.

## 검색 지연 1차 개선 — 2026-11-28

- scripts/pg_embeddings.py에서 해당 DB 연결의 work_mem을32MB로 설정하고 집계의 중복 emb_input 결합을 제거했다. 입력 해시가 없는 조건 코드 조각은 명시적으로 제외한다. DB 전역 설정·벡터 값·AURORE 설정은 변경하지 않았다.
- 4MB/32MB 교차 실험 SQL6.257/4.619/6.120/4.737초, 결과20건의 제도ID·조각ID·거리 일치. 고유 입력77,201개/설명 조각77,203개 유지. 실제 원본 목록·상세·민감 경로 차단·활성 검색 API test_pg_catalog.py 통과.
- 실행 중 웹 서버에도 반영했다. 동일 공개 질의3개 실제 HTTP17.319초(첫 모델 로딩 포함), 이후6.065/6.358초. 이전18.709/8.504/8.659초보다 감소했으나 캐시·실행 환경 영향이 있으며 첫 요청 지연과 검색 품질 평가는 후속 과제다. 원시 기록 data/knowledge/pg-http-memory-optimized.json 및 search-memory-parity.json (Git 제외).
- 오로르 상태 재확인: 화면3000/백엔드3001/AI8001 HTTP200, supervisor PID31152 실행, aurore-local:12b 및 bge-m3 GPU 상주. 현재 생성 모델은12B이며 이번 작업에서 교체하지 않았다.

## PostgreSQL KURE 검색 활성화 — 2026-11-28

이 항목이 최신 상태다. 아래 모델 미정·벡터0개·PG 어댑터 미구현 문구는 이전 기록이다.

- KURE-v3 revision 5b0494e801cd5cc21234012df1b83cfdb42b2065 / 1024차원 / L2 정규화. 고유 입력77,201개 저장, 설명 조각77,203개 전부 커버, 대기0개, 활성 모델1개. 제도16,196개와 조건 초안 데이터는 유지했다.
- D:/Bene_Fit/postgres의 PG17.12 Alpine/로케일을 유지하고 pgvector0.8.7을 추가했다. 기본20개+emb_vector=21개 테이블. 기본 Compose와 D 드라이브 override를 반드시 함께 사용한다.
- GPU float16/배치8로 생성, CPU float32로 온라인 질의. 배치2/8 입력8개 최소cosine0.9999976, GPU/CPU 질의8개 최소cosine0.9999989. 기존 배치2 비교 실험 수치와 구분한다.
- 실제 중단·재개 후 최초32개 생성시각 보존, 벡터 차원/정규화/완전 커버리지 검사 통과. 완료 후 재실행은 새 입력0개로 모델 로딩 없이 종료한다. 동시 작성자 거절·미완료 활성화 거절·네이티브 vector 제약/불변/소프트삭제/롤백 검사 통과.
- 웹 /api/semantic이 활성 PG 모델을 조회한다. 근거 본문·조각ID·출처·위치·확인 필요 상태를 반환한다. /progress는 실제 DB 커버리지를 보여준다. 개인정보 프로필은 서버로 보내지 않는다.
- 원본 전체 대조 migrate_postgres.py --verify 통과. 승인 자격 규칙0개이며 자동 자격 판정·생성형 답변은 미구현이다. 중앙부처 상세HTTP429 미확보는 그대로다.
- AURORE supervisor PID31152 복구, aurore-local:12b와 bge-m3 상주 및 화면3000/백엔드3001/AI8001 HTTP200 확인. 오로르 코드·DB·모델 파일은 변경하지 않았다.
- 최종 벡터 포함 백업: D:/Bene_Fit/backups/bene_fit-kure-20261128-final.dump (443,674,854 bytes). pg_dump 성공 및 archive에 emb_vector/제약/트리거 포함 확인. 별도 DB 복원 검사는 하지 않았다.
- 최종 test_pg_catalog.py 통과: 전체 원본 목록 대조, 실제 HTTP 목록·상세·민감 경로 차단, 활성 의미 검색200 및 근거/위치/확인 필요 상태 검사. 초기 전체 검색 지연은 거리 CTE·인라인 저장·현재 버전 중복 조회 제거로 수정했다.
- 외부 Edge에서 대상 질문 건너뛰기→주거 분야→후보 조회→KURE 의미 검색20건→원문 근거 펼치기 확인. /progress 100% 및 활성 표시 확인. 실제 HTTP 첫18.709초, 이후8.504/8.659초로 속도 개선과 전체 검색 품질 평가는 후속 과제다.
- 상세 실행법: [POSTGRES_EMBEDDINGS.md](POSTGRES_EMBEDDINGS.md). 로컬 결과는 data/knowledge/pg-build-validation.json 및 pg-query-parity.json. Git 제외 파일·키·DB는 push로 전달되지 않는다.

최신 모델 결정: 사용자가 KURE-v3 1024차원/CUDA float16을 확정했다. config/embedding.json은 이제 과거 BGE CPU 설정이 아니다. 아래 모델 미정/과거 설정 문구는 이전 기록이다. PG 생성·검색 어댑터는 미구현이며 전체 운영 벡터는0개다. 다른 비교 벡터는 삭제했지만 BGE/Qwen 가중치 폴더 삭제는 도구 정책으로 미완료다. 자세한 상태는 EMBEDDING_GPU_COMPARISON.md 및 HANDOFF.md의 첫 항목을 따른다.

## 집 데스크탑 후속 — 2026-11-27

아래 회사 노트북의 이전 패키지는 이 PC에 가져오지 않았다. 사용자가 API 키를 로컬에 입력하여 데이터를 새로 수집했다. 회사 표본과 과거 임베딩 평가 파일은 이 PC에 없다.

- 코드: main의 14c8b86까지 fast-forward pull.
- 실제 GPU: RTX 4070 Ti 12GB / 드라이버 610.88. 과거 RTX 4070 표기를 정정한다.
- Python 3.13.15, Node 24.21.0, 프로젝트 가상환경에 psycopg 3.3.9 및 NumPy 설치. 이후 GPU 비교용 Torch 2.11.0+cu128 / sentence-transformers 6.3.0 설치·CUDA 인식 확인. GPU 비교 진행 상태는 EMBEDDING_GPU_COMPARISON.md를 따른다.
- 사용자 확정 DB 저장 경로: `D:\Bene_Fit\postgres`. 기본 Compose와 `compose.postgres.d-drive.yaml`을 함께 사용한다. 실제 mount와 PostgreSQL 17.12 접속·healthy 확인.
- 이전 named volume은 빈 초기 DB 상태로 보존한다. 기본 Compose만 실행하면 그 빈 DB로 돌아가므로 반드시 D 드라이브 override를 사용한다.
- API 검사 성공. 목록 수집: 정부24 10,898건(목록/상세/지원조건 각각), 중앙부처 복지 461건, 지자체 복지 4,837건, 마이홈 355행, LH 182행.
- 중앙부처 상세는 첫 호출 HTTP429로 중단. 지자체 상세는 10건 표본 확보. 회사의 상세 88건은 이 PC에 없으며 복원됐다고 간주하지 않는다.
- 새 가공: 제도 16,196건 / 문서 조각 88,101개 / 조건 초안 100,804개. 임베딩과 승인 규칙은 0개.
- D 드라이브 실제 DB 적재와 원본 전량 대조 통과: 제도/문서 16,196개씩, 조각 88,101개, 입력 문자열 77,201개(벡터 아님), 규칙 노드 117,000개, 근거 100,831개, 공개 질문 163개. 기본 테이블 20개, 공통코드/이력 각각 61개.
- test_pg_catalog.py의 전체 목록 대조·실제 HTTP 목록/상세·민감 파일 차단·벡터 대기 검사 통과. 웹 서버 주소 http://127.0.0.1:8765. 프로세스는 다음 세션에서 재확인한다.
- 외부 Edge에서 대상 질문 건너뛰기→주거 지원→지금 정보로 후보 보기 확인. 키워드 대체 및 미확인 조건 표시를 확인했다. 현재 관련성 추천이 넓어 주거와 직접 관련 없는 후보도 섞일 수 있다. 자격 판정·추천 품질 검증 완료를 뜻하지 않는다.
- D 드라이브 백업: `D:\Bene_Fit\backups\bene_fit-desktop-20261127.dump` (67,777,027 bytes). pg_dump 성공. 이번 덤프의 별도 DB 복원 검사는 아직 하지 않았다.
- 통과: 가족 질문·암호화/맞춤 정렬, 수집·조건 초안·검색 재개 합성 검사, 합성 HTTP, 실제 지식 원문/위치/근거 대조. 과거 모델 성능 평가는 data/model-comparison/evaluation.json 부재로 실행하지 못했다. 실제 임베딩은 생성하지 않았다.
- test_knowledge_data.py는 과거 고정 건수 대신 수집 카탈로그 ID 집합과 현재 문서를 대조하도록 수정했다. 회사의 과거 건수를 새 PC 검증 기준으로 고정하지 않는다.

실행:

```powershell
docker compose -f compose.postgres.yaml -f compose.postgres.d-drive.yaml up -d
.venv-embedding\Scripts\python.exe scripts/serve_catalog.py
```

다음 모델 선택 전 `embedding_search.py` / `refresh_search.py` 전체 실행 금지는 유지한다. 현재 수집 결과가 일부 지역·장기 분야 정보를 포함해도 전국 적용이나 전체 지원 범위 확정을 뜻하지 않는다.

기준일: **2026-11-27 / Asia/Seoul**. 이 문서를 먼저 읽는다. HANDOFF.md는 시간순 기록이므로 과거의 ‘SQLite 사용 중’, ‘BGE 확정’, ‘임베딩 실행 중’ 문구를 현재 상태로 해석하지 않는다.

## 현재 상태와 사용자 결정

- 저장소 `https://github.com/orca305/Bene_Fit.git`, 브랜치 main, 권장 경로 `C:\dev\Bene_Fit`.
- 실제 웹 조회 DB는 **PostgreSQL 17.12**다. Docker/psycopg를 사용한다. 기존 SQLite/JSONL은 검증·재현용으로 보존했다.
- 웹은 Python 표준 HTTP 서버 + 정적 HTML/CSS/JavaScript 프로토타입이다. Next.js/FastAPI/Prisma로 구현됐다고 가정하지 않는다.
- 오로르의 실제 문서/Prisma 스키마를 확인해 DB 명명·공통코드·감사·소프트 삭제 규칙을 적용했다. 현재 기본 테이블은 20개다.
- 첫 화면에 제도 목록을 나열하지 않는다. 본인/자녀/부모님/가구와 지원 분야를 고르고 필요한 질문을 하나씩 받는다. 개인정보 질문은 전부 선택이며 건너뛰기·저장 없이 탐색 가능하다.
- 가족 답변은 브라우저에서 처리한다. 사용자가 저장을 선택할 때만 AES-GCM/PBKDF2로 암호화한다. 서버 회원/가족 프로필/기기 간 동기화는 미구현이다.
- 상세에 원문·출처·확인 시각을 표시한다. 틸 그린 임시 디자인이며 본격 디자인 개편은 보류했다.
- **노트북 임베딩은 중단했고 생성 벡터를 삭제했다.** 모델 등록/벡터/승인 자격 규칙은 0개다. 웹은 키워드/관련성 방식으로 동작한다. 의미 검색은 새 모델 연결 대기를 반환하고 UI가 폴백을 명시한다.
- 운영 PC는 **RTX 4070 12GB / RAM 32GB**다. 새 모델은 데스크탑에서 사용자와 함께 비교·선택한다. BGE CPU 설정을 자동 실행하지 않는다.
- 오로르 모델 교체는 오로르에서 나중에 다룬다. 이 프로젝트에서 오로르 코드·DB·환경을 바꾸지 않는다.
- 부모/아이/신청자/보호자/제도상 가구를 구분한다. 미응답은 탈락이 아니다. 원천 코드 Y/null·키워드·추출 수치만으로 자격을 확정하지 않는다.
- 주민번호·진단명·정확한 생년월일·소득/자산 금액을 필수로 받지 않는다. 디자인보다 데이터·조건 연결을 우선한다.
- 사이트는 ChatGPT 내부가 아닌 외부 브라우저로 연다. 자동 열기가 정책에 막히면 링크를 제공한다.

## Git 외에 반드시 가져갈 파일

로컬에 **`C:\dev\Bene_Fit\data\desktop-transfer`** 폴더를 준비했다. 이 폴더는 Git 제외다. **push/pull만으로 DB나 비밀번호가 전달되지 않는다.**

| 파일 | 내용 |
|---|---|
| Bene_Fit-desktop-data.zip | data/migration/bene_fit_pg.dump, 검증 보고서, 수집 원본·SQLite·JSONL·조건 초안, 모델 비교 표본/수치 |
| private/.env | 공공 API 키. 필요할 때만 본인 기기끼리 복사 |
| private/.env.postgres | 로컬 DB 접속 설정·비밀번호 |
| manifest.json | 파일 크기·SHA-256·생성 시각·코드 커밋 확인용 |
| README.txt | 별도 복사 요약 |

이 폴더는 비공개 자료다. 저장소나 공유 링크에 올리지 않는다. env 파일은 일반 UTF-8 평문이며 암호화 파일이 아니다. AnySign4PC 표시는 Windows 연결 프로그램 문제였다. 브라우저 보관 암호와 API/DB 설정은 별개다.

가상환경·모델 가중치/캐시·node_modules·로그·Docker 볼륨 파일은 제외했다. 새 PC에서 패키지를 다시 설치한다. 브라우저의 암호화 가족 정보는 이 백업에 포함하지 않으며 자동 동기화도 없다. 보관 암호는 어시스턴트/서버가 보관하지 않는다.

## 데스크탑 복원 절차

### 1. 코드와 자료 준비

```powershell
git clone https://github.com/orca305/Bene_Fit.git C:\dev\Bene_Fit
Set-Location C:\dev\Bene_Fit
```

이미 저장소가 있으면 먼저 git status --short를 확인하고, 수정 사항이 없는 상태에서 git pull --ff-only로 받는다. 기존 작업에 reset --hard·강제 push를 사용하지 않는다.

별도 zip은 **프로젝트 루트**에 푼다. 내부 경로는 data/...로 시작한다. private의 .env와 .env.postgres도 필요한 경우 루트로 복사한다. 기존 파일은 확인 없이 덮어쓰지 않는다.

API를 다시 호출하지 않고 기존 DB만 실행할 때는 API .env가 없어도 된다. DB .env.postgres는 필요하다. 새로 만들려면 config/postgres.env.example을 참고하고 **DB 볼륨을 처음 만들기 전에** 비밀번호를 정한다.

### 2. 최소 실행 환경

검증 버전: Python **3.13.15**, Node.js **24.22.2**, psycopg **3.3.9**. Docker Desktop을 기동한다.

```powershell
py -3.13 -m venv .venv-embedding
.venv-embedding\Scripts\python.exe -m pip install -r requirements-db.txt
docker volume create bene-fit-pg-data
docker compose -f compose.postgres.yaml up -d
docker compose -f compose.postgres.yaml ps
```

DB 접속은 127.0.0.1:55432, DB/계정은 bene_fit, 컨테이너 bene-fit-pg, 볼륨 bene-fit-pg-data다. Compose에서 컨테이너 내부 PGPORT를 5432로 고정한다.

기존에 같은 DB/볼륨이 있으면 먼저 확인한다. 다른 프로젝트나 이전 데이터를 지워서 빈 상태로 만들지 않고 별도 DB/볼륨을 준비한다.

### 3. 빈 DB에 백업 복원

DB가 healthy/접속 가능해진 뒤 **테이블이 없는 DB**에 복원한다.

```powershell
docker cp data/migration/bene_fit_pg.dump bene-fit-pg:/tmp/bene_fit.dump
docker exec --env PGHOST=/run/postgresql bene-fit-pg pg_restore --username bene_fit --dbname bene_fit --exit-on-error --no-owner --no-acl /tmp/bene_fit.dump
```

덤프에는 최종 테이블·데이터·함수·뷰·트리거가 모두 있다. **복원 전후에 001/003/005/006이나 migrate_postgres.py, apply_pg_conventions.py를 다시 적용하지 않는다.** 004는 이미 적재한 첫 약칭 DB를 개정하는 과거 업그레이드다.

### 4. 검증과 웹 실행

```powershell
.venv-embedding\Scripts\python.exe scripts/migrate_postgres.py --verify
.venv-embedding\Scripts\python.exe scripts/test_pg_catalog.py
.venv-embedding\Scripts\python.exe scripts/serve_catalog.py
```

외부 브라우저에서 http://127.0.0.1:8765 를 연다. /progress는 벡터 삭제·모델 선택 대기여야 한다. 요청 로그는 남기지 않는다.

검증 명령은 SQLite/collection 원본과 대조한다. 이번 zip에는 그 자료도 포함했다. 백업만 가져오면 대조 파일이 없어 검사가 실패할 수 있다. 최소 웹 실행에는 Torch/임베딩 모델이 필요 없다. 환경 이름 .venv-embedding은 기존 경로를 유지한 것이다.

## DB 인수 기준

| 데이터 | 기준 수 |
|---|---:|
| 기본 테이블 | 20 |
| benefit / benefit_ver / doc | 각각 16,196 |
| src_record / src_snapshot | 각각 16,630 |
| doc_chunk | 88,458 |
| emb_input | 고유 입력 문자열 77,558개 — 벡터 아님 |
| rule_set | 16,196개 초안 |
| rule_node | 117,276 = 미확정 루트 16,196 + 조건 초안 101,080 |
| rule_evidence | 101,109 |
| question | 공개 질문 정의 163 |
| cmmn_cd / cmmn_cd_hist | 각각 61 |
| fact_def / rule_question / emb_model / 승인 규칙 | 0 |

emb_vector는 아직 생성하지 않았다. 마이홈 355행/LH 182행은 snapshot 배열에 모두 보존했지만 제도 매핑 미검증이므로 aply_round는 0개다. 최근 수집·원문 표시가 현재 접수/전국 적용을 뜻하지 않는다.

## 임베딩 상태와 다음 작업

과거 모델은 BGE-M3 1024차원, CPU/float32/4스레드/배치2였다. 사용자가 벡터 삭제를 요청했고 약 2,448개의 생성 벡터와 비교 벡터를 삭제했다. config/embedding.json은 **과거 CPU 시험 설정**이다.

시험 환경은 Torch 2.15.0+cpu, sentence-transformers 6.3.0이다. eval/embedding-runtime-lock.txt는 과거 실험 기록이며 **CUDA 환경 설치용 lock 파일이 아니다.**

198개 복지 근거 조각·32개 합성 질문 비교에서 첫 정답 근거 BGE 28/32, KURE 30/32, top5 둘 다 32/32였다. 일부 상세·불완전한 정답 주석이므로 전체 검색 품질로 일반화하지 않는다. 평가셋과 수치는 zip에 포함했다. KURE 가중치는 삭제했고 노트북 BGE 가중치는 이전에서 제외했다.

데스크탑에서는:

1. DB 복원과 웹 실행부터 확인한다.
2. nvidia-smi로 실제 GPU/드라이버를 확인한다. 공식 설치 안내에 맞춰 GPU용 PyTorch 환경을 준비하고 torch.cuda.is_available()을 확인한다. CPU lock을 그대로 설치하지 않는다.
3. 사용자와 비교 모델을 정한다. BGE 기준선, KURE-v3, Qwen3-Embedding-4B 등이 논의됐지만 운영 모델은 미확정이다. 12GB에서 실제 메모리·입력 길이·배치·정밀도를 측정한다.
4. 같은 입력·질문·근거로 소량 비교하고 결과를 보여준 뒤 선택한다. 8B FP16을 12GB에 그대로 올릴 수 있다고 가정하지 않는다.
5. pgvector가 있는 PostgreSQL 17 환경을 별도로 준비·검증한다. 현재 postgres:17-alpine에는 pgvector가 없다. 필요하면 새 확장 지원 환경에 덤프를 복원해 검증한다.
6. 002_vectors.sql을 적용하고 revision/차원/프롬프트/정규화/출력 설정을 emb_model에 등록한다. 서로 다른 모델의 벡터는 섞지 않는다.
7. **PG용** 생성·재개·검증·검색을 구현한다. embedding_search.py / refresh_search.py / benchmark_embedding.py는 과거 SQLite/CPU 경로라 config만 바꾸고 전체 실행하면 안 된다. Qwen 비교도 별도 어댑터가 필요하다.
8. 단계별 진행률과 실제 근거를 사용자에게 보여주며 전체 생성→품질 평가→활성 모델 전환을 진행한다.

## 임베딩 외 남은 개발

- **PG 증분 갱신:** 현재 importer는 최초 이전 전용이며 기존 DB 재적재를 거절한다. 수집 갱신→새 버전/조각/초안→변경 입력만 생성하는 PG 경로가 필요하다.
- **규칙 연결:** 조건은 전부 미승인/대상 불명이고 fact/질문 매핑도 비어 있다. 공식 원문·단위·대상·AND/OR·예외·기간을 검토해야 한다.
- **조건 계산:** 확인한 조건 충족/미충족/정보 부족/기관 확인 필요를 구분한다. 일부 충족을 전체 자격으로 승격하지 않는다.
- **수집:** 중앙부처 상세 88/461개, 지자체 상세 10개 표본. 나머지 중앙부처 373개는 HTTP429 일일 한도로 보류했다. 쿼터·재개 상태 확인 후 진행한다.
- **갱신 캐시:** collect_catalogs.py는 페이지 재개 캐시다. 반복 실행이 최신 갱신을 뜻하지 않으므로 새 수집 배치/캐시 정책이 필요하다.
- **시점·지역:** 과거 기준 안내가 포함돼 있으며 미검증 기간/지역을 임의로 확정하지 않는다.
- **UI:** 본격 디자인과 브라우저/모바일 시각 검증은 보류했다. CUA/node_repl은 kernel assets 오류가 있었고 최근 검증은 HTTP/Node 중심이다.
- **운영:** 서버 회원·공개 배포·프로필 동기화는 미구현이다. 로컬 DB 소유자 계정을 공개 서비스 계정으로 쓰지 않는다.

## 파일과 검증 안내

| 파일 | 역할 |
|---|---|
| AGENTS.md / docs/CONVENTIONS.md | 다음 작업 규칙과 오로르 기준 컨벤션 |
| docs/DATABASE.md / database/001..006 | ERD·DDL·과거 업그레이드·관리 규칙 |
| compose.postgres.yaml / pg_db.py / requirements-db.txt | DB 실행·접속 |
| migrate_postgres.py / apply_pg_conventions.py | 완료된 최초 이전·컨벤션 변경 |
| pg_catalog.py / serve_catalog.py | 현재 PG 읽기 API·웹 |
| web/guided.js / profile_crypto.js | 선택 질문·가족 분리·브라우저 암호화 |
| collect_catalogs.py / collect_central_details.py | 기존 API 수집·재개 |
| catalog.py / build_knowledge.py / build_condition_drafts.py | 기존 SQLite 가공·검증 |
| docs/POSTGRES_OPERATIONS.md | DB 실행·백업 상세 |
| docs/EMBEDDING_COMPARISON_RESULTS.md | 과거 CPU 비교와 제한 |

위 Python 파일은 scripts/ 아래에 있다. 전체 기록은 docs/HANDOFF.md를 참고한다.

완료한 검증: 네이티브 PG DDL, 정규화/메타데이터·스냅샷 해시·조각/위치·조건 payload·근거·주거 원본 전량 대조, HTTP 목록/상세/민감 파일 차단/모델 대기, 질문·가족 암호화, 공통코드/소프트 삭제. 최종 덤프를 별도 DB에 복원해 다시 대조했고 테스트 DB는 제거했다. 실데이터 소프트 삭제 검사는 롤백했다.

다음 채팅 시작 문구:

> C:\dev\Bene_Fit의 AGENTS.md와 docs/DESKTOP_HANDOFF.md를 읽고 이어서 작업해줘. 먼저 백업 복원과 PostgreSQL 웹 실행을 확인하자. 임베딩은 자동 시작하지 말고 RTX 4070 12GB에서 비교 모델과 GPU 환경부터 같이 확인하자.
