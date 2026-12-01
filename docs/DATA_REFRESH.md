# 자료 갱신

2026-12-01. `scripts/refresh_data.py`. 정부24·복지로의 **제도**를 새로 받아 기존 이력을 지우지 않고 반영한다. 주택 공고(마이홈·LH)는 갱신하지 않는다.

**상태:** 2026-12-01 첫 수집을 운영 DB에 반영했다([첫 수집](#첫-수집-2026-12-01)). 새 벡터98개는 CPU로 만들어 반영했다. 예약 실행은 없다.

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
| `pg_embeddings.py build` | 새 설명 조각의 벡터 생성. 실행 전에는 새·변경 제도가 의미 검색에 잡히지 않는다. 기본은 CPU라 그래픽카드를 쓰지 않는다 | 운영 DB |

목록 수집은 이전 수집 기준 약385회 요청이다(실행당 상한850). 복지로 중앙 상세는 2026-11-27에 100회 부근에서 HTTP 429가 났다.

## 반영 규칙

- 조회수(`조회수`, `inqNum`)만 바뀐 제도는 저장된 원문과 수집 시각을 그대로 쓴다. 새 버전이 생기지 않는다.
- 내용이 바뀐 제도는 새 버전을 추가하고 이전 버전은 남긴다. 원문이 이전과 완전히 같아지면 저장된 버전을 다시 현재로 만든다. 저장된 버전은 수정하지 않는다.
- **출처 목록에서 사라진 제도는 지우지 않고 계속 보여 준다.** `src_record.presence_stat_cd='missing'`으로만 표시한다. 화면에는 아직 표시하지 않으며 언제 숨길지는 미결정이다.
- 한 목록에서 5%를 넘게 사라지면 `prepare`가 중단한다. 원천을 확인한 뒤 `--allow-shrink`.
- 상세를 다시 받지 못한 변경 제도는 이전 상세를 유지하고 `stale_details`에 적는다. 상세 미수집분(기존)은 채우지 않는다.
- `prepare` 뒤 현재 파일이 바뀌면 `apply`를 거절한다.

## 저장 공간

수동 명령은 지우지 않는다. 자동 실행기는 아래 [정리 기준](#정리-기준)대로 지운다. 묶음 하나는 새 수집분 외에 약0.8GB(반영 후에는 교체 전 파일 `previous/`)이며 C 드라이브 `data/refresh`에 쌓인다. 반영할 때마다 `D:/Bene_Fit/backups`에 덤프 약0.45GB가 생긴다. 2026-12-01 C 드라이브 여유는 약30GB였다.

## 복구

`apply --confirm`이 도중에 강제 종료되면 DB 트랜잭션은 롤백된다. 파일 이동 중이었다면 `data/refresh/<묶음>/previous/`의 항목을 `data/` 아래 같은 위치로 되돌린 뒤 `migrate_postgres.py --verify`로 확인한다. 커밋 뒤의 되돌리기는 해당 묶음의 덤프와 `previous/`를 함께 써야 한다(복원 절차는 [POSTGRES_OPERATIONS.md](POSTGRES_OPERATIONS.md)).

## 확인

```powershell
.venv-embedding\Scripts\python.exe scripts/test_refresh_data.py
```

```powershell
.venv-embedding\Scripts\python.exe scripts/test_refresh_data.py --native bene_fit_restorecheck_20261201
```

2026-12-01 반영 전 통과: 조회수만 변경 시 새 버전0개, 합성 변경2·추가2·누락2의 계획과 복원 DB 검증·롤백, 되돌아온 원문의 버전 재사용, 현재 파일 불변, 파일 이동 실패 시 복구. 백업 단계는 복원 DB로 한 번 실행해 덤프 생성·목록 읽기를 확인하고 시험 파일을 지웠다. `--confirm`의 전체 경로(운영 커밋과 파일 교체)는 위 첫 반영에서 실행했다.

## 첫 수집 (2026-12-01)

묶음 `20261201-120000`. 목록5종 모두 완료, 상세 필요2건 모두 수신, 요청383회. 이전 수집은 2026-11-27이다.

| 항목 | 건수 |
|---|---:|
| 제도 | 16,196 → 16,209 |
| 새 제도 | 13 (정부24 11, 복지로 지자체2) |
| 변경 제도 | 97 (원천 수정일은97건 모두, 지원 대상·내용·신청 방법 등 보이는 문구는 일부) |
| 목록에서 사라진 제도 | 16 (정부24 15, 지자체1. 서울 강동구가8건) |
| 새로 만들 벡터 입력 | 98 |

`apply --rehearse`로 복원 DB에 새 버전110개를 넣어 전체 검증을 통과하고 롤백했다. 운영 DB 검증은 계속16,196건으로 통과했다. 묶음 폴더는 반영 전 기준 약0.94GB였다.

이어서 `apply --confirm`을 실행했다. 백업 `D:/Bene_Fit/backups/bene_fit-pre-refresh-20261201-120000.dump`(446,858,689 bytes, 별도 DB 복원은 하지 않음), 새 제도13·새 버전110·존재 표시16, 전체 검증 통과(제도16,209·문서16,425), 파일 교체 후 재검증 통과, 대기 버전0이었다. 웹 목록16,209건과 새 제도 상세3건을 확인했다.

반영 직후에는 그래픽 메모리 여유가 약0.9GB라(다른 프로젝트의 로컬 모델 상주) 벡터를 만들지 않아 새·변경 조각98개가 의미 검색에서 빠져 있었다. 같은 날 CPU로 `pg_embeddings.py build`를 실행해98개를 저장했다(전체 약2분25초). 현재 조각77,766개 전부 색인, 의미 검색에서 새 제도(청년 복지포인트)가 나오고 운영 DB 검증을 통과했다. 실행 중 AURORE 모델2개는 상주 상태였다.

## 매일 자동 갱신

2026-12-01 `scripts/daily_refresh.py`를 만들고 **매일04:00 윈도우 작업을 등록했다**(첫 예약 실행 2026-12-02, 아직 지나지 않음).

등록 전에 `pythonw`(창 없음)로 실제 갱신을1회 실행했다(묶음 `20261201-151210`, 15:12~15:15). 수집 성공, 새·변경0건, 사라짐16건은 기존 표시와 같아 `unchanged`: DB 쓰기·백업 없이 묶음 폴더를 지우고 색인77,766개를 확인했다. 운영 DB 전체 검증16,209건 통과, 실행 기록에서 키가 발견되지 않았다. 변경이 있을 때 쓰는 백업 단계는 창 없이 복원 DB로 따로 실행해 확인하고 시험 덤프를 지웠다. **변경이 있는 반영 전체를 창 없이 실행한 적은 없다.**

**재부팅 뒤 자동 시작(2026-12-01 설정):** DB 컨테이너는 `restart: unless-stopped`(실행 중 컨테이너에도 적용), 웹 서버는 로그인 때 시작하는 윈도우 작업 `Bene_Fit web server`(`scripts/register_web_autostart.ps1`). 웹과 갱신은 DB가 뜰 때까지 기다린다(웹900초, 갱신600초). 작업을 직접 실행해 창 없이 홈200과 의미 검색 응답(첫 요청42초, 모델 준비37.5초)을 확인했다. **실제 재부팅은 해 보지 않았다.**

```powershell
.venv-embedding\Scripts\python.exe scripts/daily_refresh.py run --plan-only
```

```powershell
.venv-embedding\Scripts\python.exe scripts/daily_refresh.py status
```

`run` 한 번의 순서: DB 연결 확인 → 수집(상세 요청80) → 합치기(5% 넘게 사라지면 중단) → 계획 → 바뀐 것이 있으면 백업 후 반영·전체 검증 → 남은 벡터를 CPU로 생성 → 오래된 파일 정리. 어느 단계든 실패하면 거기서 멈춘다.

- 바뀐 것은 새 버전이 있거나 사라진 제도 목록이 DB 표시와 다른 경우다. 없으면 백업·DB 쓰기를 하지 않고 이번 묶음 폴더를 지운다.
- `--plan-only`는 수집과 계획까지만 한다. DB·벡터·정리를 건드리지 않는다.
- 동시에 두 번 실행하지 않는다(파일 잠금). 마지막 결과는 `data/refresh/last-run.json`, 실행 기록은 `data/refresh/logs/`. 키는 기록 전에 지운다.
- **실패를 알려 주는 알림은 없다.** `status`로 확인한다.

### 정리 기준

| 대상 | 남기는 것 |
|---|---|
| 갱신 묶음 폴더 | 최근7개와 마지막으로 반영한 묶음 |
| `bene_fit-pre-refresh-*.dump` | 30일 이내와 최근7개 |
| 실행 기록 | 30일 |

그 밖의 파일(다른 이름의 백업, 시험용 DB, `data/`의 현재 파일)은 지우지 않는다. 30일 전 시점으로 파일까지 되돌리려면 해당 묶음의 `previous/`가 필요한데 최근7개만 남는다.

### 예약 등록

```powershell
.\scripts\register_daily_refresh.ps1 -At 04:00
```

```powershell
.\scripts\register_daily_refresh.ps1 -Remove
```

윈도우 작업 `Bene_Fit daily refresh`를 만든다. 로그인한 상태에서만 실행되며(DB가 Docker Desktop에서 돈다) 그 시각에 PC가 꺼져 있었으면 다음에 실행한다. PC를 절전에서 깨우지 않는다. 2시간이 넘으면 중단한다. 등록 설정(실행 파일·작업 폴더·매일04:00·놓친 실행 보충·2시간 제한)을 확인했다.

## 남은 일

첫 예약 실행 확인, 재부팅 확인, 실패 알림, 사라진 제도의 표시·숨김, 주택 공고 갱신.
