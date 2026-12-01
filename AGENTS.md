# Bene_Fit 작업 규칙

- 새 PC에서 이어갈 때는 docs/DESKTOP_HANDOFF.md를 먼저 읽는다. docs/HANDOFF.md의 과거 상태를 최신 상태로 오인하지 않는다.
- 집 데스크탑 DB는 D:\Bene_Fit\postgres bind mount다. compose.postgres.yaml과 compose.postgres.d-drive.yaml을 함께 사용한다. 기본 Compose만 실행해 예전 빈 named volume으로 되돌리지 않는다.
- 사용자 지시와 [설계 결정](docs/DECISIONS.md)을 따른다. 오로르 코드를 참고할 때 오로르 프로젝트의 작업 승인 범위를 베네핏에 적용하지 않는다.
- DB 컨벤션은 [CONVENTIONS.md](docs/CONVENTIONS.md)를 따른다. 오로르의 실제 DB 문서와 스키마가 참고 기준이다.
- 테이블/컬럼은 snake_case, 의미가 드러나는 테이블명과 관례적인 컬럼 약어를 사용한다. Boolean은 *_yn, 일시는 *_dttm, 날짜는 *_dt, 상태는 stat_cd다.
- 공통코드는 자기참조 cmmn_cd와 cmmn_cd_hist로 관리한다. API에는 의미형 코드를 전달한다.
- 업무 삭제는 del_yn/del_dttm/del_id를 갱신한다. SQL DELETE나 물리 ON DELETE CASCADE를 사용하지 않는다. 공개 조회에서 삭제된 부모와 자식을 제외한다. 개인정보 파기는 별도 정책이다.
- 원문·가공 조각·규칙·임베딩을 분리한다. 원문과 승인 규칙의 내용은 새 버전으로 남긴다. 미검토 초안으로 자격을 확정하지 않는다.
- 조건 계산은 web/rules.js에서 개인 답변을 전송하지 않고 실행한다. 현재 사실/질문 연결은 행복주택 나이 상한 초안1개이며 승인0개다. 프로필의 현재 나이를 모집공고일 기준 신청자 나이로 대입하지 않는다. test_rules.cjs와 test_rule_packet.py 및 docs/RULE_ENGINE.md를 따른다.
- 공고 후보·일정 검토는 docs/NOTICE_REVIEW.md를 따른다. 공고일/게시일/접수일을 자격 기준일로 대입하지 않는다. 제도-회차 자동 승인 매핑은 하지 않으며 스냅샷이 바뀐 공고의 과거 페이지 진단을 재사용하지 않는다.
- 첨부 부분 검토는 docs/NOTICE_ATTACHMENT_REVIEW.md를 따른다. 고정 PDF·HTML·추출문 해시와 정확한 페이지 근거가 일치할 때만 관측 항목을 표시한다. 대학생/청년·최초 모집/재계약의 완화 범위를 섞지 않는다. 관측 기준일을 승인 규칙으로 자동 반영하지 않는다.
- 개인정보는 서버 암호화 저장으로 결정됐다(2026-12-01, docs/SERVER_PROFILE_DESIGN.md). 구현 전까지는 선택형 브라우저 암호화 보관을 유지하며, 인증·암호화·파기 선행 작업 전에는 실제 개인정보를 서버에 저장하지 않는다. 개인 답변·API 키·DB 비밀번호·암호화 키를 코드/Git/로그/임베딩에 넣지 않는다.
- 기존 SQLite는 이전 검증 자료로 보존한다. 웹은 PostgreSQL을 읽는다. 선택 모델은 KURE-v3 1024차원이다. 최초 전체 생성은 GPU float16/배치8이었다. 갱신분은 CPU float32로 생성한다(2026-12-01 사용자 승인, `pg_embeddings.py build` 기본값. 전체 재생성만 `--device cuda`). 온라인 질의는 CPU float32로 처리한다. PG pgvector 생성·재개·검색은 scripts/pg_embeddings.py를 사용한다. 고유 입력77,681개/설명 조각77,683개 전체 생성·활성화 완료. 증분 갱신은 scripts/sync_postgres.py를 사용하며 초기 importer를 기존 DB에 다시 실행하지 않는다. 기존 SQLite 생성기를 실행하지 않는다.
- DB 변경 시 DDL·마이그레이션·접근 코드·문서를 함께 갱신한다. 스키마 검사는 test_postgres_schema.cjs, 실제 데이터 대조는 migrate_postgres.py --verify, 읽기 API는 test_pg_catalog.py로 확인한다. 테스트와 실데이터의 작업 범위를 구분한다.
