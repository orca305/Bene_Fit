# 첨부 적재·공고 회차·검증기 설계

2026-12-01. [청년 경로 초안](YOUTH_PATH_RULE_DRAFT.md)을 DB에 넣기 위한 설계다.

**진행(2026-12-01):** 5절의 1~3단계(008 SQL 작성, 검증기 범위 분리, 적재기)를 구현했다. 008은 **운영 DB에 적용하지 않았고** 실제 회차 명세·화면 변경은 아직 없다. 1절의 1~4번은 구현 전 상태이며 검증기에서 해소했다. 5~10번은 남아 있다(5번은 008 적용 시 해소).

승인 규칙0개·회차0개를 유지한다. 제도와 공고 회차의 연결 승인, 규칙 승인은 사람의 결정이며 이 설계로 자동화하지 않는다.

## 1. 지금 구조에서 막히는 지점

DDL·코드와 운영 DB의 제약을 읽어 확인했다. 운영 DB의 공고 원천 레코드434개(LH182, 마이홈252)는 모두 제도에 연결되지 않았다.

| # | 지점 | 그대로 적재하면 |
|---|---|---|
| 1 | `migrate_postgres.verify`는 제도·문서·조각·규칙·노드 수가 SQLite 검증 미러와 같아야 한다 | 첨부 문서 한 건만 넣어도 실패 |
| 2 | 같은 함수의 현재 버전 대조가 `src_record.benefit_id`로 조인하며 원천 종류를 거르지 않는다 | 공고 레코드를 제도에 연결하면 `old_rec_id`가 없는 행이 섞여 실패 |
| 3 | `sync_postgres.apply`는 끝에서 위 검증을 호출한다 | 한 건이라도 적재한 뒤에는 **제도 원문 증분 갱신이 모두 롤백** |
| 4 | 승인 규칙이 있으면 검증 실패, `verify_restore`도 같은 함수를 쓴다 | 승인 뒤 갱신·복원 검증 불가 |
| 5 | `src_snapshot.repr_type_cd`는 CHECK로 두 값만, 문서 종류 공통코드는 `api_fields`만 있다 | 첨부를 정직한 종류로 기록할 수 없음 |
| 6 | 검증기와 `housing_notices`는 `lh-notice`·`myhome` 공고 스냅샷에 `rows`가 있다고 가정한다 | 첨부 스냅샷을 같은 원천에 넣으면 웹 API와 검증 오류 |
| 7 | 회차와 문서의 스냅샷은 같은 제도에 연결된 원천이어야 한다(트리거) | 연결 승인 없이는 회차를 만들 수 없음 |
| 8 | `/api/rules`와 화면은 규칙의 회차를 전달·표시하지 않는다 | 특정 공고의 조건이 제도 일반 조건처럼 보임 |
| 9 | `active_rule_set`은 회차의 `current_yn`만 본다. 새 공고 스냅샷이나 후속 정정 공고를 확인하지 않는다 | 정정 뒤에도 이전 규칙이 현재 규칙으로 남을 수 있음 |
| 10 | 문서와 규칙은 `benefit_ver`에 묶인다 | 제도 설명이 갱신되면 회차 문서·규칙이 현재에서 빠짐. 다시 검토해 새로 연결해야 함 |

2026-12-01 복원한 시험 DB에서 롤백 트랜잭션으로 다시 확인했다. 공고 레코드 한 건 연결 후 검증은 `KeyError: None`(2번), 문서 한 건 추가 후 검증은 행 수 불일치(1번), 새 표현 종류 삽입은 공통코드 오류(5번)였다. 시험 뒤 21개 테이블은 운영 DB와 같았다. 다른 항목은 코드·DDL 확인이다.

문제가 없는 부분: 첨부 조각의 `emb_input_hash`를 NULL로 두면 임베딩 생성·검색·커버리지 쿼리에서 제외된다. 새 테이블은 필요 없다.

## 2. 적재 모델

한 공고 회차는 아래 순서로 한 트랜잭션에서 만든다.

| 순서 | 테이블 | 내용 |
|---:|---|---|
| 1 | `data_src` | `lh-attachment` 추가. 기존 공고 원천과 분리 |
| 2 | `src_record` | 대상 LH 공고 레코드의 `benefit_id` 설정, `map_stat_cd=confirmed`. 연결 승인에 해당 |
| 3 | `src_record` | 첨부 레코드: `lh-attachment`, 종류 `notice`, 외부ID는 `panId:fileid`, 같은 제도 |
| 4 | `ingest_run`·`src_snapshot` | `raw_json`에 파일ID·PDF 해시·쪽수·추출기·추출문 해시·공식 URL. 표현 종류 `extracted_attachment`, `cont_hash`는 기존 규칙대로 `raw_json` 해시 |
| 5 | `aply_round` | LH 스냅샷 기준. `rnd_key=lh:<식별자>`, 접수 시각은 첨부 값, 일정 충돌이 남으면 `period_verify_yn=false` |
| 6 | `doc` | `doc_type_cd=notice_attachment`, `aply_round_id`, 첨부 스냅샷, 현재 `benefit_ver`, `old_doc_id`는 NULL |
| 7 | `doc_chunk` | 비어 있지 않은 쪽마다 조각 하나. `fld_nm=page_007`, 위치는 쪽 본문 전체, `split_ver=attachment-page-v1`, 임베딩 입력 NULL |
| 8 | `fact_def`·`question` | 초안의 제안 항목 추가. 기존 나이 항목은 정의가 같을 때만 재사용 |
| 9 | `rule_set` | 회차 지정, `var_key=initial_youth`, `draft`·`partial` |
| 10 | `rule_node`·`rule_question`·`rule_evidence` | 초안 트리. 근거는 쪽 조각 안의 정확한 시작·끝 위치. 미확정 노드는 `unresolved`로 유지 |

- ID는 기존 `uid()` 방식으로 결정적으로 만든다. 조각 ID는 문서 ID와 쪽 번호까지 넣은 SHA256이다. 정정 공고들이 같은 PDF를 쓰므로 파일 해시만으로 만들면 충돌한다.
- 회차의 원천은 LH 레코드 하나다. 마이홈 단지 레코드는 연결하지 않고 후보 화면의 관측으로 남긴다.
- PDF 원본은 DB에 넣지 않는다. `data/review` 파일은 덤프에 포함되지 않으므로 해시와 함께 따로 백업한다.
- 적재기는 기본이 계획 출력이고 `--apply`에서만 쓴다. 첨부 해시·추출문·후보 원천이 [초안](../config/youth_path_draft.json)과 다르면 중단한다.

## 3. 검증기

기존 검사를 풀지 않는다. 행을 두 범위로 나눠 **둘 다 전량 대조**한다.

| 범위 | 대상 | 기준 |
|---|---|---|
| 미러 | `api_fields` 문서와 그 조각, 회차가 없는 규칙·노드·근거, 제도 원천 레코드 | SQLite 검증 미러와 지금처럼 정확히 일치. 승인 금지 |
| 검토 | 회차, 첨부 원천·문서·조각, 회차 규칙과 하위 행, 연결된 공고 레코드 | Git에 있는 회차 명세 `config/rounds/<공고>.json`의 합과 정확히 일치 |

- 두 범위 어디에도 속하지 않는 행, 명세에 없는 회차 행, 명세에 있는데 빠진 행은 실패다.
- 회차 명세는 제도 버전 해시, 공고 원천 해시, 첨부·추출문 해시, 규칙 초안 해시를 고정한다. 예상 행을 명세에서 다시 계산해 본문·위치·값까지 비교한다.
- 승인 규칙은 명세에 검토자·검토 시각·의견·적용 기간·기준이 있고 DB 값과 같을 때만 허용한다. 미러 범위 승인은 계속 금지한다.
- 현재 버전 대조 조인은 `type_cd='program'`으로 좁힌다. 공고 레코드의 연결은 검토 범위에서 따로 검사한다.
- 과거 버전의 회차 행은 지우지 않으며 명세도 남긴다. 현재 여부는 뷰가 판단한다.

### 3.1 구현 (2026-12-01)

- `scripts/notice_rounds.py`: 회차 명세에서 13개 테이블의 예상 행을 계산하고 검토 범위와 비교한다. 쓰기는 하지 않는다. `config/rounds/`가 없거나 비면 검토 범위 행이 하나도 없어야 한다.
- `migrate_postgres.verify`: 미러 범위(`api_fields`이면서 회차 없는 문서, 회차 없는 규칙)를 SQLite와 대조한 뒤 검토 범위를 명세와 대조한다. 미러 근거가 미러 밖 문서를 인용하면 실패한다. `sync_postgres`와 `verify_restore`가 같은 함수를 쓴다.
- 명세에 있는 회차를 확인하려면 `data/review` 첨부 원본과 추출문이 있어야 한다. 없으면 실패한다. 새 PC와 백업에 함께 옮긴다.
- 소프트 삭제와 `current_yn` 변경은 보존 이력으로 보고 비교에서 제외한다. 승인된 규칙의 `retired` 전환은 허용한다.
- 미러 범위에서 검사하지 않는 것은 이전과 같다. 공개 질문163개 정의와 미러 근거의 개수는 SQLite와 대조하지 않는다.

명세 형식(`manifest_version` 1):

| 항목 | 내용 |
|---|---|
| `program_id`, `benefit_ver_hash` | 제도와 버전 원문 해시 |
| `notice` | 후보ID, `lh-notice`, 외부ID, 스냅샷 해시 |
| `attachment` | 파일ID, PDF 해시, 추출 JSON 파일 해시, 쪽수, 추출기 |
| `round` | `rev_no`, 제목, 공고·접수 시각(UTC 오프셋 포함), `period_verified`, 원천 상태 |
| `rules` | 초안 경로, 줄바꿈을 통일한 초안 해시, `variant`, `rev_no` |
| `mapping_approval` | **필수.** 제도와 공고를 연결한다고 확인한 사람의 `reviewer`, `reviewed_at`, `note`. DB에는 열이 없어 명세의 Git 이력이 기록 |
| `approval` | 없으면 `null`. 있으면 `eff_start`, `eff_end`, `ref_basis`, `reviewer`, `reviewed_at`, `note`, `coverage` |

```powershell
.venv-embedding\Scripts\python.exe scripts/test_notice_rounds.py
.venv-embedding\Scripts\python.exe scripts/test_notice_rounds.py --native bene_fit_restorecheck_20261201
```

native 검사는 `bene_fit_restorecheck_` 복원 DB에서만 실행하며 모두 롤백한다. 008 반복 실행, 회차 없는 기준선, 초안 회차 한 건(검토 범위103행) 적재 후 전체 검증, 명세 누락·변조·원문 변경·명세 밖 조각/연결/사실 거절, 소프트 삭제, 합성 승인의 명세 일치·불일치·폐기, 미러 승인 거절을 통과했다. 운영 DB 읽기 검증(검토 범위0행), 복원 대조, 증분 갱신 롤백 검사도 통과했다. 합성 승인은 실제 승인이 아니다.

### 3.2 적재기 (2026-12-01)

`scripts/load_notice_round.py`. 기본은 **읽기 전용 계획**이다.

```powershell
# 현재 원천의 해시를 채운 명세 틀 출력. 쓰지 않는다.
.venv-embedding\Scripts\python.exe scripts/load_notice_round.py --template config/youth_path_draft.json
# 계획: 넣을 행 수와 차단 사유
.venv-embedding\Scripts\python.exe scripts/load_notice_round.py config/rounds/<명세>.json
# 적재: 위 계획에 차단 사유가 없을 때
.venv-embedding\Scripts\python.exe scripts/load_notice_round.py config/rounds/<명세>.json --apply
```

- 명세에 있고 DB에 없는 행만 넣는다. 저장된 행이 명세와 다르면 중단하며 고쳐 쓰지 않는다. 재실행하면 넣는 행이0개다.
- 한 트랜잭션에서 writer 잠금을 잡고 넣은 뒤 전체 검증을 통과해야 커밋한다.
- 차단: 008 미적용, 연결 승인 기록 없음, 명세에 규칙 승인 포함, 정책의 현재 버전 아님, 공고의 최신 스냅샷 아님, 뒤에 수집된 정정 공고 있음. 마지막 세 가지는 새로 넣을 행이 있을 때만 검사한다.
- 규칙은 `draft`·`partial`만 넣는다. **승인을 실행하는 도구는 없다.**
- 복원 시험 DB가 아니면 명세가 `config/rounds/`에 있어야 `--apply`를 받는다. `--database`로 시험 DB를 지정한다. 008은 적재기가 적용하지 않는다.
- 접수 시작·종료 시각은 틀에서 비워 둔다. 첨부에서 확인해 사람이 적고, 페이지 일정 충돌이 남으면 `period_verified=false`다.

복원 DB의 롤백 검사에서 계획, 차단, 검증 실패 시 전체 롤백, 새 스냅샷 거절, 적재103행·전체 검증·재실행0행, 변조 거절을 통과했다. 운영 DB 계획의 차단 사유는 008 미적용과 연결 승인 없음이며 회차·공고 연결0건, 공통코드61개 그대로다. 실제 커밋 적재는 어느 DB에도 하지 않았다.

## 4. 수명 주기

| 사건 | 처리 |
|---|---|
| 같은 공고의 원천 스냅샷 변경 | 새 회차 `rev_no`를 검토해 만들고 이전 회차 `current_yn=false`. 갱신 경로가 알리지 못하면 승인 규칙을 현재로 보지 않는 검사를 추가 |
| 후속 정정 공고 수집(`beforePblancId`) | 이전 회차 `current_yn=false`. 첨부가 같아도 규칙을 자동 승계하지 않음 |
| 제도 설명 새 버전 | 회차 규칙이 현재에서 빠지는 것을 보고에 표시하고 재검토 |
| 접수 종료 | 규칙을 삭제하지 않음. 화면의 종료 경과 안내를 함께 표시 |
| 잘못 적재 | 소프트 삭제(`del_yn`). 승인 규칙은 `retired` 후 새 `rev_no` |

## 5. 코드 변경 순서

1. `database/008_notice_attachment.sql`: 표현 종류 CHECK 확장(제약 이름은 006에서 바뀌었으므로 정의로 찾음), 공통코드 `notice_attachment`·`extracted_attachment` 추가.
2. 검증기 범위 분리와 합성 음성 검사(명세에 없는 행, 변조, 미러 승인). **적재기보다 먼저** 만든다.
3. 적재기와 회차 명세. 롤백 검사.
4. `sync_postgres`에 회차 영향 보고, 정정·스냅샷 변경 시 현재 해제.
5. `evidence_summary`를 `api_fields` 조각으로 제한.
6. `/api/rules`와 화면에 회차 제목·접수 기간·기준일·원문 쪽을 표시하고, 확인 기준일은 회차 값으로 제시. 경로 단위 결과 표시.

각 단계는 별도 복원 DB에서 먼저 확인한다. 운영 DB 적용 전에는 새 덤프를 만든다. 변경 때는 DDL·접근 코드·문서와 `test_postgres_schema.cjs`, `migrate_postgres.py --verify`, `test_pg_catalog.py`를 함께 확인한다.

## 6. 결정이 필요한 것

| 결정 | 제안 |
|---|---|
| 시범 대상 | 수원당수 공고는 12월 2일 접수가 끝난다. 운영 적용 없이 복원 DB의 적재 연습 대상으로만 쓴다 |
| 제도-회차 연결 승인 | 사람이 공고 식별자와 제도를 확인해 명세에 기록 |
| 규칙 승인 | 자동차가액 산정 방식 확인 전에는 하지 않음 |
| 승인 이력의 검토자 식별 | 현재 `rvwr_id`는 문자열이다. 사용할 값을 정함 |
