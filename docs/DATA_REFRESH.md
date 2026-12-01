# 자료 갱신

2026-12-01. `scripts/refresh_data.py`. 정부24·복지로의 **제도**를 새로 받아 기존 이력을 지우지 않고 반영한다. 주택 공고(마이홈·LH)는 갱신하지 않는다.

**상태:** 실제 API 수집과 운영 DB 반영은 **아직 한 번도 실행하지 않았다.** 예약 실행도 없다. 아래 확인은 기존 수집 자료를 바꾼 모의 갱신과 복원 시험 DB의 롤백 결과다.

## 순서

```powershell
.venv-embedding\Scripts\python.exe scripts/refresh_data.py collect
```

```powershell
.venv-embedding\Scripts\python.exe scripts/refresh_data.py prepare <묶음>
```

```powershell
.venv-embedding\Scripts\python.exe scripts/refresh_data.py apply <묶음>
```

```powershell
.venv-embedding\Scripts\python.exe scripts/refresh_data.py apply <묶음> --confirm
```

```powershell
.venv-embedding\Scripts\python.exe scripts/pg_embeddings.py build
```

| 단계 | 하는 일 | 바꾸는 것 |
|---|---|---|
| `collect` | 목록5종을 새 폴더에 수집하고, 새로 생겼거나 바뀐 복지로 제도의 상세를 요청 한도(기본80) 안에서 받는다. 중단되면 같은 `--batch`로 다시 실행해 이어 받는다 | `data/refresh/<묶음>/fresh` |
| `prepare` | 현재 수집본과 합쳐 검색 목록·지식 파일을 묶음 폴더에 새로 만들고 `report.json`에 새·변경·사라진 건수를 적는다 | `data/refresh/<묶음>/root` |
| `apply` | 넣을 새 제도·새 버전 수만 알려 준다 | 없음 |
| `apply --rehearse <bene_fit_restorecheck_…>` | 복원 DB에 반영·전체 검증 후 롤백 | 없음 |
| `apply --confirm` | pg_dump 백업 → 한 트랜잭션에서 새 제도·새 버전 추가, 출처 존재 상태 표시, 전체 검증 → 새 파일을 현재 위치로 이동. 실패하면 DB를 롤백하고 파일을 되돌린다 | 운영 DB, `data/` |
| `pg_embeddings.py build` | 새 설명 조각의 벡터 생성. 실행 전에는 새·변경 제도가 의미 검색에 잡히지 않는다. GPU 설정이며 AURORE와 GPU를 나눠 쓰므로 자동 실행하지 않는다 | 운영 DB |

목록 수집은 이전 수집 기준 약385회 요청이다(실행당 상한850). 복지로 중앙 상세는 2026-11-27에 100회 부근에서 HTTP 429가 났다.

## 반영 규칙

- 조회수(`조회수`, `inqNum`)만 바뀐 제도는 저장된 원문과 수집 시각을 그대로 쓴다. 새 버전이 생기지 않는다.
- 내용이 바뀐 제도는 새 버전을 추가하고 이전 버전은 남긴다. 원문이 이전과 완전히 같아지면 저장된 버전을 다시 현재로 만든다. 저장된 버전은 수정하지 않는다.
- **출처 목록에서 사라진 제도는 지우지 않고 계속 보여 준다.** `src_record.presence_stat_cd='missing'`으로만 표시한다. 화면에는 아직 표시하지 않으며 언제 숨길지는 미결정이다.
- 한 목록에서 5%를 넘게 사라지면 `prepare`가 중단한다. 원천을 확인한 뒤 `--allow-shrink`.
- 상세를 다시 받지 못한 변경 제도는 이전 상세를 유지하고 `stale_details`에 적는다. 상세 미수집분(기존)은 채우지 않는다.
- `prepare` 뒤 현재 파일이 바뀌면 `apply`를 거절한다.

## 저장 공간

자동 삭제는 없다. 묶음 하나는 새 수집분 외에 약0.8GB(반영 후에는 교체 전 파일 `previous/`)이며 C 드라이브 `data/refresh`에 쌓인다. 반영할 때마다 `D:/Bene_Fit/backups`에 덤프 약0.45GB가 생긴다. 2026-12-01 C 드라이브 여유는 약30GB였다.

## 복구

`apply --confirm`이 도중에 강제 종료되면 DB 트랜잭션은 롤백된다. 파일 이동 중이었다면 `data/refresh/<묶음>/previous/`의 항목을 `data/` 아래 같은 위치로 되돌린 뒤 `migrate_postgres.py --verify`로 확인한다. 커밋 뒤의 되돌리기는 해당 묶음의 덤프와 `previous/`를 함께 써야 한다(복원 절차는 [POSTGRES_OPERATIONS.md](POSTGRES_OPERATIONS.md)).

## 확인

```powershell
.venv-embedding\Scripts\python.exe scripts/test_refresh_data.py
```

```powershell
.venv-embedding\Scripts\python.exe scripts/test_refresh_data.py --native bene_fit_restorecheck_20261201
```

2026-12-01 통과: 조회수만 변경 시 새 버전0개, 합성 변경2·추가2·누락2의 계획과 복원 DB 검증·롤백, 되돌아온 원문의 버전 재사용, 현재 파일 불변, 파일 이동 실패 시 복구. 백업 단계는 복원 DB로 한 번 실행해 덤프 생성·목록 읽기를 확인하고 시험 파일을 지웠다. **`--confirm`의 전체 경로(운영 커밋과 파일 교체)는 실행하지 않았다.**

## 남은 일

실제 수집 1회와 결과 확인, 첫 운영 반영, 예약 실행, 사라진 제도의 표시·숨김, 주택 공고 갱신.
