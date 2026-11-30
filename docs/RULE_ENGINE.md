# 사실·질문 연결과 브라우저 조건 계산

2026-11-30 후속 구현. 실제 승인 규칙은0개이며 아직 전체 자격 판정을 제공하지 않는다.

후속: [공고·일정 검토 연결](NOTICE_REVIEW.md). 행복주택 공고 후보40건과 실제 공식 페이지의 일정 충돌을 확인했다. 공고일/접수일을 자격 기준일로 사용하지 않으며 제도-회차 승인 매핑도 아직 없다.

## 원문 검토 결과

행복주택 공급 `gov24:999000000026`의 현재 정부24 원문과 [LH 입주자격 안내](https://apply.lh.or.kr/lhapply/cm/cntnts/cntntsView.do?cntntsId=1201391&mi=1201663)를 대조했다. LH 안내는 청년·사회초년생·대학생 등 경로를 구분한다. 연령 경로의 범위를 제도 전체의 필수 나이로 사용하지 않는다. 혼인·주택 소유의 대상도 본인/세대별로 구분해야 한다.

수집된 정부24 기준과 LH 안내의 일부 자산 금액이 서로 달랐다. 안내의 수정일이나 조회일을 법적 효력일로 대체하지 않는다. 실제 모집공고·적용 연도 확인 전에는 소득·자산 금액을 실행 규칙으로 승인하지 않는다. 외부 페이지는 검토 참고자료이며 수집한 정부24 원문/벡터를 덮어쓰지 않았다.

## 실제 DB에 연결한 범위

- `fact_def`: `age_at_notice_years`, number/years. **모집공고일 기준 신청자 본인**의 만 나이. 현재 프로필 나이 또는 가족 나이를 자동 대입하지 않는다.
- `question`: `applicant_age_at_notice_v1`. 모든 질문은 건너뛸 수 있으며 공고일을 모르면 응답하지 않는다.
- 행복주택 기존 초안 중 원문 `39세 이하`의 한 노드에 applicant/lte/39와 질문1개를 연결했다. 기존 추출 payload와 근거·원문은 보존했다.
- 나이 하한·대체 경로·소득·자산·논리 트리·기준일은 미확정이다. 루트는 unresolved, 규칙은 draft/partial 그대로다. 한 노드의 연결이 청년 경로 또는 제도 전체 검토 완료를 뜻하지 않는다.
- 현재 사실 정의1개, 질문164개, 규칙 질문 연결1개. 원본 전량 대조와 재실행 검사 통과. 테이블 구조 변경은 없다.

```powershell
.venv-embedding\Scripts\python.exe scripts/prepare_rule_pilot.py
.venv-embedding\Scripts\python.exe scripts/prepare_rule_pilot.py --apply
.venv-embedding\Scripts\python.exe scripts/export_rule_review.py gov24:999000000026 --output data/review/happy-housing-typed-review.json
```

기본 실행은 계획만 출력한다. apply는 같은 writer 잠금과 트랜잭션 안에서 사실/질문 정의 충돌을 검사하고 원본 전량 검증 뒤 반영한다. 현재 원문과 초안이 달라졌으면 실패한다. 기존 원천 분류값을 곧바로 조건으로 사용하거나 승인 상태로 바꾸지 않는다.

## 계산과 웹 흐름

`GET /api/rules?id=...`는 현재 공개 제도의 규칙·사실·선택 질문·정확한 인용·검토 차단 사유만 읽는다. 개인 답변 필드와 중복 ID는400, 없는 제도는404다. 검토 자료에도 전체 노드와 질문/근거를 포함한다. 승인 규칙의 current 여부는 기존 `active_rule_set` 뷰로 확인하므로 삭제된 부모·근거·질문, 오래된 회차를 실행 대상으로 되살리지 않는다.

제도 상세에서 **검토 상태 확인**을 누르면 실제 검토 차단 사유가 표시된다. 초안에는 추가 개인 답변을 수집하는 폼을 표시하지 않는다. 승인된 규칙이 생긴 경우에만 기준일과 해당 질문을 표시한다. 입력은 페이지 메모리 안에서 계산하고 저장·전송하지 않는다. 기존 가족 프로필에서 나이를 자동 복사하지 않는다.

`web/rules.js`는 number/boolean/enum, eq/neq/gt/gte/lt/lte/in/not_in과 all/any/not을 처리한다. 빈 답변·잘못된 타입·가족의 다른 질문ID는 unknown이다. false와0은 미응답으로 바꾸지 않는다. AND는 false가 있으면 false, OR는 true가 있으면 true, 나머지는 unknown 전파 규칙을 따른다. 입력 문자열을 숫자/boolean으로 암묵 변환하지 않는다.

미승인·오래된 버전·날짜 누락/범위 밖·잘못된 트리·해결되지 않은 논리·정확한 현재 근거/질문 부족이면 계산 결과는 unknown이다. 부분 규칙은 내부 조건 결과가 met/not_met여도 전체 결과를 unknown으로 유지한다. 조건 결과는 최종 기관 심사나 공고 접수 상태를 대신하지 않는다.

## 검증과 남은 범위

```powershell
node scripts/test_rules.cjs
.venv-embedding\Scripts\python.exe scripts/test_rule_packet.py
.venv-embedding\Scripts\python.exe scripts/test_web.py
.venv-embedding\Scripts\python.exe scripts/migrate_postgres.py --verify
```

계산기의 양성/음성/경계·미응답·다른 대상·boolean false·enum·논리·일자·원문·부분/초안 차단 검사를 통과했다. 승인 예시는 합성 메모리 fixture이며 실제 규칙을 승인하지 않는다. 네이티브 검사는 초안 연결 재실행·현재 버전 제외·원문 인용·API의 개인 필드 거절을 확인하고 모든 임시 변경을 롤백한다.

HTTP와 계산 코드 검증은 통과했다. 이번 새 화면은 CUA 연결 만료 후 Edge 접근이 허용되지 않아 실제 시각 검증을 완료하지 못했다. 기존 검색 화면 검증과 구분한다. 실제 지인 참여 검증도 아직이다.

다음은 모집공고의 적용 시점 확보 → 청년 경로의 AND/OR·예외와 주체 확정 → 나이 하한/혼인/무주택 사실과 질문 연결 → 소득/자산의 공고별 산정 기준 검토 → 검토자·근거·의견 기록 → 제한된 범위의 승인 순서다. 공개 승인 API와 자유서술형 자격 답변은 제공하지 않는다.
