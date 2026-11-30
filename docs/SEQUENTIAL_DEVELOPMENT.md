# 추가 근거·요약·증분 갱신 진행 기록

기준: 2026-11-30. 아래는 실제 실행한 범위이며 전체 제도 품질·자격 검증 완료를 뜻하지 않는다.

후속 구현: [조건 계산과 사실·질문 연결](RULE_ENGINE.md). 현재 사실 정의1개·질문164개·규칙 질문 연결1개이며 실제 승인 규칙은0개다. 기존 덤프를 별도 DB에 복원하여 원본 전량 대조와 벡터77,681개/생성시각 일치를 확인했다. 아래 복원 미검사·사실0개는 이전 단계 기록이다.

| 순서 | 진행한 내용 | 남은 범위 |
|---|---|---|
| 1 추가 근거 | 대표 검색 순위를 유지하고 대상·기준·내용의 항목별 최상위 근거를 추가. 제도당1~4조각 | 긴 원문 전체·모든 예외를 제공하는 것은 아님 |
| 2 새 질문 평가 | 기존24문항과 겹치지 않는8제도 질문, 무관3·정보부족1문항 고정 후 측정 | 사람의 독립 검수·실사용 질문 평가 |
| 3 지연 개선 | CPU 모델 시작 시 준비, PG 버퍼1GB와 벡터 예열. 최종 HTTP 검색4.201~4.324초 | 최초 준비 시간·동시 부하·더 큰 코퍼스 |
| 4 데이터 보완 | 중앙 상세99건, 지자체 상세30건. 새 버전119개·벡터480개 추가 | 중앙은429로362건 미확보, 지자체4,807건 미확보·정기 수집 |
| 5 조건 검토 | 현재 버전의 조건·근거·미확정 항목을 내보내는 검토 팩 | 사실 정의·질문 연결·논리·효력일 검토, 실제 승인·판정 |
| 6 답변 기반 | 로컬 모델이 선별한 원문 인용을 서버가 검증하여 표시 | 자유서술형 생성 답변·넓은 질문에서의 품질 검증 |
| 7 화면 검증 | 외부 Edge에서 질문 건너뛰기·집수리 검색·추가 근거·인용 요약 확인 | 실제 대전 지인 참여 테스트·지역 안내 개선 |

## 데이터와 검증

- 제도16,196개 유지. 문서 버전16,315개, 전체 조각88,700개, 현재 조각88,581개. 설명 조각77,683개를 고유 입력/벡터77,681개로 검색한다. 조건 코드 조각은 임베딩하지 않는다.
- 중앙 상세는99/461건 확보 후 HTTP429에서 중단했다. 지자체는 기존10건을 재사용하고20회 요청하여 총30/4,837건을 확보했다. 지역 상세의 기준 연도가 비어 있는 경우를 임의로 채우지 않았다.
- 기존 초기 importer 대신 `sync_postgres.py`가 기존 제도의 새 버전을 추가한다. 기존 스냅샷·문서·조건·벡터는 지우지 않는다. 현재 버전 전환과 원본 전량 검증은 한 DB 트랜잭션으로 실행한다. 알 수 없는 새 제도ID·미수입 과거 버전은 자동 복구하지 않고 거절한다.
- 현재 정규화ID 집합까지 대조하여 현재 버전이 사라지는 오류를 검출한다. 검증 실패를 주입한 네이티브 검사에서 새 버전/원문과 현재 플래그 전환이 함께 롤백됐다. 동일 갱신 재실행의 대기 버전은0개였다.
- 전체 정규화 필드·메타데이터, 스냅샷 해시, 조각/위치, 인용문, 조건 payload, 주거 공고 원본 대조 통과. 과거 최초32개 벡터의 생성시각도 그대로 보존됐다.
- 현재 증분 검증은 미승인 SQLite 미러 기준이다. 실제 승인 규칙 revision이 생기면 그 이력을 별도로 대조하는 경로가 필요하며, 기존 검증은 이를 덮어쓰지 않고 거절한다.
- 사실 정의0개·규칙 질문 연결0개·승인 규칙0개다. [행복주택 검토 자료](RULE_REVIEW_PACKET.md)의 미확정 항목을 채우기 전에는 자격을 판정하지 않는다.

## 평가 결과

현재 갱신 코퍼스에서 측정했다. 기존24질문은 모델 선택에 사용한 개발셋이다. 새8질문은 이전20개 지정 제도와 겹치지 않으나 여전히 에이전트가 원문을 보고 작성한 합성 질문이며 사람이 검수한 독립 평가셋은 아니다.

| 질문 | 지정 제도 Hit@5 | 대표 근거 조각 Hit@5 | 추가 근거 포함 Hit@5 |
|---|---:|---:|---:|
| 기존24문항 | 24/24 | 20/24 | 24/24 |
| 새 긍정8문항 | 8/8 | 5/8 | 8/8 |

추가 근거 지표의 순위는 제도 순위다. 그 제도의1~4개 표시 조각 중 지정 조각이 있는지 측정하므로, 대표 문장 하나의 순위와 구분한다. 정답 표시는 불완전하며 이 수치는 자격 정확도·전체 정확도가 아니다.

벡터 검색 자체는 무관3질문과 정보가 부족한1질문에도 최근접 후보를 반환했다. 이를 관련성이 검증된 답변으로 사용해서는 안 된다. 별도 로컬 모델 선별의 실제 HTTP 검사에서는 이4문항 모두 인용0개/근거 부족을 반환했다. 이것도4개 진단 사례의 확인이며 일반적인 무관 질문 차단 보장은 아니다.

원시 결과는 Git 제외 `data/knowledge/bundle-after-refresh-evaluation.json`, `independent-after-refresh-evaluation.json`, `summary-negative-http-validation.json`이다. 평가 v2는 질문·코퍼스·모델뿐 아니라 검색 코드와 패키지 버전도 고정한다. 이전 결과와 섞지 않고 새 `--output`을 사용한다.

```powershell
.venv-embedding\Scripts\python.exe scripts/evaluate_pg_search.py --output data/knowledge/new-bundle-evaluation.json
.venv-embedding\Scripts\python.exe scripts/evaluate_pg_search.py --cases eval/search_independent_cases.json --output data/knowledge/new-independent-evaluation.json
```

## 검색 지연과 준비

128MB 버퍼에서 약607MB 벡터 테이블을 읽을 때20초 쿼리 제한 초과를 재현했다. D 드라이브 Compose override의 `shared_buffers=1GB`와 기본 제공 `pg_prewarm`을 적용했다. 벡터 값·정확 코사인 순위는 바꾸지 않았다. 예열은 캐시에서 퇴출될 수 있으며 코퍼스가 커지면 메모리 여유를 다시 측정한다.

웹 시작 시 DB 벡터와 CPU 질의 모델을 준비한다. 서버 준비에는 수십 초가 걸릴 수 있고 준비 전 검색 요청은 대기할 수 있다. `runtime.query_ready`는 `/api/embedding-status`에서 확인한다. 초기 CLI 검색도 예열한다. DB를 재시작한 뒤 웹도 재시작한다.

최종 실제 HTTP 공개 질의3개는 준비 후4.324/4.226/4.201초였다. 동시 부하·SLO 측정은 아니다. 원시 기록은 `data/knowledge/final-http-validation.json`. 캐시 조정 후 실제 DB·HTTP 전체 목록/상세/검색/개인정보 차단 회귀 검사를 통과했다.

근거: [PostgreSQL17 pg_prewarm](https://www.postgresql.org/docs/17/pgprewarm.html), [공유 버퍼·연산별 메모리](https://www.postgresql.org/docs/17/runtime-config-resource.html).

## 로컬 인용 요약

- `config/answer.json`의 기존 `aurore-local:12b`에 loopback으로만 요청한다. 별도 모델 다운로드·AURORE 코드/환경/모델 파일 변경은 없다. 공개 검색어와 선택한 현재 근거만 사용하며 가족 답변은 보내지 않는다.
- 모델은 최대2개의 원문 인용을 선별한다. 인용이 제공 발췌와 DB 원문에 정확히 포함되는지, 근거ID가 현재 버전의 같은 제도에 속하는지 검증한다. 바뀐/삭제된 근거, 외부 제도ID, 지어낸 문장, 중복 인용, 미완료 출력은 표시하지 않는다.
- 문맥 예산에 맞춰 일부 원문만 발췌하므로 요약은 전체 조건을 포괄하지 않는다. 자유서술형 사실 생성이나 개인 자격 결론을 표시하는 기능은 아니다.
- JSON POST만 허용하고 개인 필드·다른 Origin·과대 요청을 거절한다. 모델 실패 시 원문 탐색을 계속할 수 있다. 프롬프트/실사용 질문/가족 답변을 로그에 저장하지 않는다.
- 실제 Edge에서 행복주택 예비신혼부부의 선정 기준 인용과 ‘전체 조건·자격 판정이 아님’ 표시를 확인했다. 집수리 흐름도 개인정보 질문을 건너뛴 상태로 확인했다. 이전 최소화 창으로 인한 화면 검증 제한은 이번 새 Edge 창 검증으로 해소했다.

API 형식 근거: [Ollama Chat/Structured outputs](https://github.com/ollama/ollama/blob/main/docs/api.md).

## 갱신 절차

먼저 D 드라이브 PG 덤프와 정규화/지식 SQLite 미러를 별도로 백업한다. 수집·정규화·증분 적재·벡터 생성은 한 작업자만 실행한다. 다른 프로젝트 모델을 임의로 교체하지 않는다.

```powershell
.venv-embedding\Scripts\python.exe scripts/collect_central_details.py --source welfare-central --max-requests 20
.venv-embedding\Scripts\python.exe scripts/collect_central_details.py --source welfare-local --max-requests 20
.venv-embedding\Scripts\python.exe scripts/catalog.py build
.venv-embedding\Scripts\python.exe scripts/build_condition_drafts.py
.venv-embedding\Scripts\python.exe scripts/build_knowledge.py build
.venv-embedding\Scripts\python.exe scripts/sync_postgres.py
.venv-embedding\Scripts\python.exe scripts/sync_postgres.py --apply
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py build
.venv-embedding\Scripts\python.exe scripts/migrate_postgres.py --verify
```

수집 종료 코드1은 요청 한도/미완료를 뜻할 수 있으므로 요약 JSON의 completed/pending/stop_reason을 확인한다. 401/403/429 이후 자동 반복 요청하지 않는다. 이번 GPU 생성 때 허용된 임시 언로드 방식으로 AURORE 감시/상주만 일시 해제했고,14초의480벡터 생성 직후 supervisor와 두 모델을 복구했다. 화면/백엔드/AI HTTP200 확인.

- 갱신 전 PG: `D:/Bene_Fit/backups/bene_fit-pre-central-refresh-20261130.dump`
- 갱신 전 SQLite: `D:/Bene_Fit/backups/sqlite-before-detail-20261130-094031`
- 최종 PG: `D:/Bene_Fit/backups/bene_fit-evidence-20261130.dump` (446,858,030 bytes)

덤프 생성은 확인했으며 이번 덤프를 별도 DB에 복원하는 검사는 하지 않았다. 새 PC에서는 Git 외에 데이터·모델·비공개 설정을 별도로 가져와야 한다.
