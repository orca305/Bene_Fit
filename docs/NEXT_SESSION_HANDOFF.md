# 다음 작업 인수인계

기준: 2026-11-30. 코드 기준 커밋 `1370804`까지 반영. 이 문서는 다음 작업의 요약이며, 세부 실행 이력은 [DESKTOP_HANDOFF.md](DESKTOP_HANDOFF.md), 작업 규칙은 루트 AGENTS.md를 따른다.

## 바로 이어갈 작업

**방향(2026-12-01 사용자):** 목표는 흩어진 복지·주거·지원금 정보를 모아 사용자에게 해당하는 것만 보여 주는 서비스다. 개인정보는 서버 암호화 저장·새 혜택 알림으로 결정했다([SERVER_PROFILE_DESIGN.md](SERVER_PROFILE_DESIGN.md), 구현 전). 시도 거르기는 구현했다([REGION_FILTER.md](REGION_FILTER.md)). 지방 재단·공기업·교육청의 지역은 원문 기관 코드로 인식한다. 나이 거르기도 구현했다([AGE_FILTER.md](AGE_FILTER.md)). 시·군·구 거르기도 구현했다. 2026-12-01 거르기를 점검해 제도명 기준 나이 규칙을 넓히고, 거주 형태·활동 상황·교육 단계·함께 사는 형태를 결과 순서(교육 단계는 숨김까지)에 반영했다. 장애 여부 같은 대상 특성은 아직 거르지 않는다. 같은 날 갱신 실패 알림, 원본에서 사라진 제도 표시, 주택 공고 갱신을 추가했다. 이어서 출처가 다른 같은 제도 묶기, 해당 상황(장애인 등) 선택 항목, 복지로 상세 매일 채우기를 추가했다. 12-01 수동 실행으로 상세774건과 주택 공고를 운영 DB에 반영했다(남은 상세 중앙288·지자체4,107). 정부24·복지로 밖의 출처 후보는 [COVERAGE.md](COVERAGE.md)에 있고 사용자가 나중에 추가하기로 했다. 2026-12-02 첫 예약 실행(04:00~04:51)은 성공했다. 같은 날 임대 공고 목록 화면(`/housing`), 신청 기간 지남 표시, 14일 넘게 사라진 제도 숨김, 이 PC 전용 [관리자 화면](ADMIN.md)(`/admin`)을 추가했다. 시범 공고의 첨부 PDF 항목 재검토는 PDF 재다운로드 승인 대기다. 제도 갱신 도구로 2026-12-01 첫 수집을 운영 DB에 반영했다(16,209건). 새 벡터98개도 CPU로 만들었다(현재 조각77,766개 전부 색인). 매일04:00 자동 갱신(daily_refresh.py)을 등록했다. `daily_refresh.py status`로 확인한다. DB와 웹은 로그인 뒤 자동 시작하도록 설정했다(재부팅 미확인)([DATA_REFRESH.md](DATA_REFRESH.md)). 카카오 로그인·세션은 구현했고 꺼져 있다(009 운영 미적용, [AUTH.md](AUTH.md)). 검색 화면은 조건 칩 + 지역·전국 목록으로 바꾸고 가족 관리를 계정 화면으로 옮겼다(브라우저 암호화, [SEARCH_SCREEN.md](SEARCH_SCREEN.md)). 외부 공개는 Oracle 무료 서버 우선으로 검토 중이다([CLOUD_PLAN.md](CLOUD_PLAN.md), 2코어·12GB 제한 시험 전). 다음은 거르기 → 자동 갱신 → 인증 → 암호화 저장 → 알림 순서다. 공고 회차·청년 규칙 작업은 상세 자격 확인용으로 뒤에 둔다. 지인 테스트는 맨 마지막이다. 아래 항목들은 이전 계획·진행 기록이다.

**진행(2026-11-30):** 정정 이력 3개 차수를 확인하고 청년 경로 원문 검토 초안을 [NOTICE_YOUTH_PATH_REVIEW.md](NOTICE_YOUTH_PATH_REVIEW.md)에 기록했다. 원본·1차 PDF를 확보해 대조했다. 1차와 현재 PDF는 같은 파일이고 원본과는 3·5쪽의 오기만 다르다. 사실·질문 초안은 [YOUTH_PATH_RULE_DRAFT.md](YOUTH_PATH_RULE_DRAFT.md)와 config/youth_path_draft.json에 작성했다(test_youth_path_draft.py·.cjs). 남은 것은 자동차가액 산정 방식 확인, 질문 문구 검토, 첨부 적재·회차·검증기 설계다. 규칙·회차·DB는 변경하지 않았다. 새 PC에는 원본 PDF·추출문(`data/review/attachments/29fdd320…`)도 옮긴다. 아래 목록은 시작 시점의 계획이다.

**수원당수 정정 전 원문과 현재 첨부의 차이를 확인하고 청년 경로의 전체 조건을 검토한다.** 검토가 끝난 범위에서 제도 버전과 공고 회차를 명시적으로 연결하는 것이 다음 단계다. 현재 회차·실행 규칙을 승인한 상태가 아니다.

1. 대상 공고 후보: `lh:2015122300021149:03:06:10`, 제도: `gov24:999000000026`.
2. 마이홈 현재 공고ID21624의 원천에 beforePblancId21592가 있다. 이전 공고를 찾기 위한 단서이며, 정정 전 PDF와 동일성·변경 내용을 확인했다는 뜻은 아니다.
3. 현재 공식 첨부 파일ID69617331의 PDF와 정정 전 첨부를 확보해 변경 범위를 대조한다. 원문은 새 해시로 보존한다.
4. 청년의 연령 경로와 사회초년생 대체 경로, 혼인·본인 무주택·세대/자동차 산정·입주 전 청약저축 증명·예외와 유지기간을 구분한다. 대학생 조건과 섞지 않는다.
5. 최초 모집과 재계약의 적용 조건을 분리한다. 그 뒤에만 출처·기준일·검토 의견을 갖춘 회차별 초안을 설계한다. 부분 근거를 전체 자격으로 확정하지 않는다.

공식 페이지: [LH 공고](https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?panId=2015122300021149&ccrCnntSysDsCd=03&uppAisTpCd=06&aisTpCd=10&mi=1026), [첨부 PDF](https://apply.lh.or.kr/lhapply/lhFile.do?fileid=69617331).

## 완료한 기능과 현재 상태

| 항목 | 상태 |
|---|---|
| 검색 | KURE-v3·pgvector 전체 설명 검색, 제도당 대표+추가 근거1~4개 |
| 원문 요약 | 기존 로컬 모델의 인용 선별 후 현재 원문과 대조. 자유서술형 자격 답변 아님 |
| 조건 계산 기반 | 브라우저 안에서 세 상태 계산. 개인 답변을 서버에 보내지 않음 |
| 사실·질문 연결 | 모집공고일 기준 신청자 나이 상한 초안1개 연결 |
| 공고 검토 | 행복주택 후보40건, 공식 식별자로 묶기·날짜 역할·원천 추적·충돌 진단 |
| 첨부 부분 검토 | 25쪽 PDF에서8개 항목을 쪽/정확한 추출문 위치에 연결 |
| 실제 승인/회차 | 승인 규칙0개, aply_round0개. 실제 자격 판정은 제공하지 않음 |

첨부1쪽에서 판단 기준일2026-11-18을 확인했다. 이는 미승인 관측값 `attachment.observed_reference_date`이며, 공고 후보의 `eligibility_reference_date`는 null이다. PDF와 HTML의 일부 접수 안내가 달라 기존 충돌 기록은 보존했다. 상세 해석은 [첨부 검토 기록](NOTICE_ATTACHMENT_REVIEW.md)을 따른다.

현재 제도16,196개, 문서 버전16,315개, 설명 조각77,683개, 벡터77,681개, 사실 정의1개, 질문164개, 규칙 질문 연결1개다. 최근 두 공고 검토 개발에서는 DB/벡터/원천 데이터를 변경하지 않았다. AURORE 코드·설정·DB·모델도 변경하지 않았다.

## 작업 위치와 실행

- 저장소: `C:/dev/Bene_Fit`, main, origin `https://github.com/orca305/Bene_Fit.git`.
- DB: 컨테이너 bene-fit-pg, PostgreSQL17/pgvector,127.0.0.1:55432.
- 실제 DB 저장소: **D:/Bene_Fit/postgres**. 아래 Compose 두 파일을 항상 함께 사용한다.
- 모델: `D:/Bene_Fit/models/embedding-comparison/kure-v3`,1024차원. 문서 생성 CUDA fp16/배치8, 온라인 질의 CPU fp32.
- 인용 선별: config/answer.json의 기존 aurore-local:12b/Ollama 로컬 엔드포인트. 다른 프로젝트 모델을 임의 교체·삭제하지 않는다.

```powershell
Set-Location C:\dev\Bene_Fit
git pull --ff-only
docker compose -f compose.postgres.yaml -f compose.postgres.d-drive.yaml up -d
.venv-embedding\Scripts\python.exe scripts/serve_catalog.py
```

이미8765 서버가 실행 중이면 두 번째 서버를 띄우지 않는다. PID는 data/knowledge/web.pid와 실제 프로세스 명령줄을 대조한다. 로그는 data/knowledge/web.stdout.log·web.stderr.log다. 서버 시작 시 질의 모델과 DB를 예열한다.

- 상세: `http://127.0.0.1:8765/benefit?id=gov24:999000000026`
- 공개 검토 API: `/api/rules?id=gov24:999000000026`
- 화면: 검토 상태 확인 → 공고별 일정·검토 항목 → 첨부 PDF에서 확인한 기준일·완화 항목.

## 중요한 파일

| 파일 | 역할 |
|---|---|
| scripts/housing_notices.py | 활성 원천 스냅샷에서 공고 후보·진단 연결 |
| scripts/review_notice_page.py | 공식 HTML의 접수 일정 관측·충돌 보고서 |
| scripts/review_notice_attachment.py | 고정 PDF/HTML/추출문과 페이지 근거 검증 |
| config/notice_attachment_pilot.json | 특정 첨부의 해시·8개 부분 관측·적용 범위 |
| scripts/rule_packet.py | 현재 규칙·질문·근거·공고 검토 API 자료 |
| scripts/prepare_rule_pilot.py | 기존 나이 상한 초안의 사실·질문 연결. 기본은 계획 출력 |
| web/rules.js | 개인 답변의 브라우저 계산과 검토 화면 |
| scripts/refresh_data.py | 제도 새 수집·병합·반영. 기본은 계획, `--confirm`만 운영 반영([DATA_REFRESH.md](DATA_REFRESH.md)) |
| scripts/sync_postgres.py | 기존 제도의 새 원문 버전 증분 반영. 초기 importer 재실행 금지 |

## Git 외에 따로 옮길 자료

Git만 받아서는 데이터·모델·비공개 설정이 복구되지 않는다. API 키·비밀번호를 문서나 커밋에 넣지 않는다.

- `.env`, `.env.postgres` 및 사용 중인 private 설정은 별도 안전한 경로로 이전한다. 값을 출력하지 않는다.
- D:/Bene_Fit/backups의 PG 덤프와 모델 디렉터리. 실행 중 DB 디렉터리를 무작정 복사하는 대신 덤프/검증 절차를 사용한다.
- data/collection, data/normalized, data/knowledge: 원천 수집·SQLite 검증 미러·평가/운영 기록. 임베딩을 새로 생성할 필요는 없다.
- **data/review 전체**: 현재 첨부 검토가 표시되려면 아래 원본·추출문·보고서가 함께 있어야 한다. 새 PC에서는 보고서의 local_html 경로도 확인한다.
  - `data/review/lh-2015122300021149.html`
  - `data/review/attachments/7d6c8da2fe97bf275a7bf2a04070e03c087c2314fe6983aba65c9fc1fc819c42.pdf`
  - 같은 해시의 `.pages.json`
  - `data/review/housing-notices/c5e2e202dd361914c32551d6d8888803aff82c9ff17c591e58f61ab077779335.json`

첨부·추출문·HTML·현재 후보가 달라지면 예전 검토 결과는 표시하지 않는다. 보고서를 고쳐 검사를 우회하지 말고 새 원문으로 다시 검토한다. PDF CLI는 pypdf가 있는 Python이 필요하다. 이번에는 Codex bundled Python을 사용했으며 운영 가상환경에 패키지를 추가하지 않았다.

## 백업과 검증

- 질문 연결 후 최신 PG 덤프: `D:/Bene_Fit/backups/bene_fit-rule-pilot-20261130.dump`,446,858,689bytes. 그 이후 DB 변경 없음.
- 별도 DB 복원을 실제 검증한 덤프: `bene_fit-evidence-20261130.dump`,446,858,030bytes.
- 복원 DB bene_fit_restorecheck_20261130에서 원본 전량 대조와 벡터77,681개 내용 해시/생성시각 일치를 확인했다. 이 덤프는 질문 연결 전 시점이라 fact_def0이고 운영 DB는1이다.
- 2026-12-01 rule-pilot 덤프를 `bene_fit_restorecheck_20261201`에 복원해 원본 대조·벡터·21개 테이블 전체 행 일치를 확인했다. 상세 절차는 [POSTGRES_OPERATIONS.md](POSTGRES_OPERATIONS.md).
- 첨부 적재·회차·검증기 설계는 [NOTICE_ROUND_LOADING_DESIGN.md](NOTICE_ROUND_LOADING_DESIGN.md)다. 검증기 범위 분리·008 SQL·적재기(load_notice_round.py, 기본은 계획)는 구현했다(test_notice_rounds.py). 008은 운영 DB에 미적용이며 연결 승인과 회차 명세는 없다. 남은 것은 회차 수명 주기(갱신 연동), 근거 요약의 첨부 제외, 화면의 회차 표시다. 회차는 `config/rounds` 명세 없이 넣으면 검증과 증분 갱신이 실패한다.

```powershell
.venv-embedding\Scripts\python.exe scripts/test_notice_attachment.py
.venv-embedding\Scripts\python.exe scripts/test_housing_notices.py
.venv-embedding\Scripts\python.exe scripts/test_rule_packet.py
.venv-embedding\Scripts\python.exe scripts/test_web.py
node scripts/test_rules.cjs
```

위 테스트와 실제 API의 첨부8항목·기준일·미승인 반환을 확인했다. native test_rule_packet은 임시 변경을 강제 롤백한다. 최근 원시 확인 기록은 data/knowledge/notice-attachment-http-validation.json이다. DB 갱신을 하는 경우 migrate_postgres.py --verify 등 AGENTS.md의 추가 검사를 따른다.

## 남은 일과 주의점

- 검토 화면은 2026-12-01 Claude 내장 브라우저의 데스크탑·모바일 폭에서 확인했다. 공고 목록·첨부 항목·일정 충돌 표시를 확인하고 모바일 넘침, 지난 정정 공고·마감 경과 표시를 수정했다([NOTICE_REVIEW.md](NOTICE_REVIEW.md)). 다른 브라우저·실기기는 확인하지 않았다. 대전 지인 테스트는 사용자 지시로 다른 작업이 끝난 뒤 맨 마지막에 진행한다.
- 대학생·주거급여수급자·재계약 원문 검토 초안은 [NOTICE_OTHER_TIERS_REVIEW.md](NOTICE_OTHER_TIERS_REVIEW.md)다. 규칙은 만들지 않았고 확인 필요 항목이 남아 있다.
- 중앙 상세99/461건 확보 후429 중단, 지자체 상세30/4,837건 확보. 남은 자료·정기 갱신은 미완료다. 인증/한도 오류가 지속되는데 반복 요청하지 않는다.
- 검색은 무관 질문에도 최근접 후보를 반환할 수 있다. 일부 인용 보류 사례를 일반적인 무관 질문 차단 보장으로 해석하지 않는다. 2026-12-01 새 질문30개 측정에서 무관 질문의 인용은 모두 보류됐으나 모호 질문은 대부분 인용했다. 결과와 선택지는 [NEGATIVE_QUERY_EVALUATION.md](NEGATIVE_QUERY_EVALUATION.md). 동작은 바꾸지 않았다.
- 초기 데이터 대조/증분 검증기는 미승인 추출 초안 기준이다. 실제 회차·새 실행 규칙·승인 이력을 넣기 전 검증기의 범위와 새 이력 대조를 함께 설계해야 한다. 기존 검증을 단순히 완화해 통과시키지 않는다.
- 업무 데이터는 소프트 삭제, 원문/벡터/승인 규칙은 버전 보존. 프로필 현재 나이를 공고일 기준 신청자 나이로 대입하지 않는다. 부분 규칙은 전체 자격 결론으로 만들지 않는다.
