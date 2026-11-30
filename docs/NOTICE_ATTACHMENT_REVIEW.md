# 행복주택 첨부 원문 검토

2026-11-30. 수원당수1·2단지 공고 후보 `lh:2015122300021149:03:06:10`의 공식 첨부 PDF를 확보하고 일부 항목을 근거에 연결했다. 실행 규칙·회차 승인·전체 자격 판정으로 전환하지 않았다.

## 확보·확인한 원문

- [LH 공식 공고](https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do?panId=2015122300021149&ccrCnntSysDsCd=03&uppAisTpCd=06&aisTpCd=10&mi=1026)의 첨부 링크에서 파일ID69617331을 확인했다. 제목 유사도나 추정 다운로드 주소로 연결하지 않았다.
- [공식 PDF](https://apply.lh.or.kr/lhapply/lhFile.do?fileid=69617331),25쪽,583,314 bytes. SHA256 `7d6c8da2fe97bf275a7bf2a04070e03c087c2314fe6983aba65c9fc1fc819c42`.
- 원본과 추출 페이지 JSON은 Git 제외 data/review/attachments/ 아래 내용 해시 이름으로 보존한다. PDF1·2·7·8·10쪽을 렌더링해 표와 각주를 확인했다. 전체25쪽의 모든 조건·예외를 검토한 것은 아니다.

| 위치 | 확인한 범위 | 해석의 한계 |
|---|---|---|
| 1쪽 | 입주자격 검증의 판단 기준일을2026-11-18로 명시 | 이 공고의 원문 관측값이며 일반 제도의 기준일로 쓰지 않음 |
| 2·7쪽 | 이번 모집 청년 계층 소득 요건 제외, 총자산 요건과 자동차 요건을 구분 | 최초 모집의 완화이며 소득 조사가 사라진다는 뜻은 아님 |
| 7쪽 청년 | 자동차가액 상한4,542만원, 사회초년생 경로의 업무 기간7년 | 세대 범위·예외·증빙 계산은 추가 검토 필요 |
| 7쪽 대학생 | 산출대상 자동차 미소유 조건 | 청년의 금액 상한을 대학생에게 대입하지 않음 |
| 2쪽 재계약 | 갱신 차수·예비자 여부 등에 따른 별도 조건 | 최초 모집의 완화를 모든 갱신에 적용하지 않음 |
| 8·10쪽 | 첨부의 인터넷·모바일 접수는11월30일10시~12월2일16시 안내 | HTML에 남은8월 안내를 삭제하거나 충돌 자체를 숨기지 않음 |

입주자격 기준일과 접수 시작일이 다르다는 점을 첨부로 확인했다. API의 `eligibility_reference_date`는 여전히 null이며, 관측한 날짜는 미승인 `attachment.observed_reference_date`로만 제공한다. 승인 규칙0개·회차0개·사실1개·규칙 질문 연결1개·벡터77,681개 상태를 유지한다.

## 검토 코드와 재현

`config/notice_attachment_pilot.json`은 이번 첨부의 고정 해시·쪽수·검토 항목8개와 적용 범위를 기록한다. 다른 PDF에 같은 문구가 있다는 이유로 결과를 재사용하지 않는다. `review_notice_attachment.py`는 다음을 확인한 뒤 기존 페이지 보고서에 부분 검토 결과를 추가한다.

1. 공고 후보ID, HTML 해시, HTML에 연결된 파일ID/확장자, PDF 해시·크기·쪽수.
2. 페이지의 유일한 근거 문구와 정확한 추출문 시작/끝 위치. 중복된 문구는 오류로 처리한다.
3. 대학생/청년처럼 같은 쪽의 다른 절은 명시한 절 안에서만 찾는다.
4. 관측 기준일이 실제 기준일 근거에 들어 있는지 검사한다.
5. 보고서를 교체하기 전에 모든 검증을 끝낸다. 실패한 입력으로 기존 결과를 덮어쓰지 않는다.

PDF 추출은 bundled Python의 pypdf layout 모드를 사용했다. 운영 웹에 새 Python 패키지를 추가하지 않았다. 검토 CLI는 pypdf가 있는 Python에서 실행한다.

```powershell
# pypdf가 있는 Python 사용. bundled 실행 경로는 Codex workspace dependencies로 확인한다.
python scripts/review_notice_attachment.py --report data/review/housing-notices/c5e2e202dd361914c32551d6d8888803aff82c9ff17c591e58f61ab077779335.json
.venv-embedding\Scripts\python.exe scripts/test_notice_attachment.py
.venv-embedding\Scripts\python.exe scripts/test_rule_packet.py
```

웹은 저장된 PDF·추출 페이지의 해시와 근거를 다시 검사하고 현재 후보/HTML과 일치할 때만 요약을 붙인다. 원문·추출문·근거 변조와 범위 오류를 거절하는 테스트를 통과했다. 공개 API에는 로컬 파일 경로를 노출하지 않는다. UI는 첨부의 기준일·완화 항목·쪽수·인용·공식 PDF 링크를 표시하며 개인 답변을 전송하지 않는다. 새 UI의 실제 시각 확인은 아직 미완료다.

## 이어서 할 일

후속(2026-11-30): 정정 전 첨부를 확보해 대조했고 청년 경로 검토 초안을 [NOTICE_YOUTH_PATH_REVIEW.md](NOTICE_YOUTH_PATH_REVIEW.md)에 기록했다. 아래는 이 단계 당시의 계획이다.

현재 첨부 내용과 이전 공고의 차이를 확정하려면 정정 전 첨부도 확보해야 한다. 청년 경로의 전체 논리·세대/자동차 산정·입주 전 증명·무주택 유지기간과 갱신 예외를 검토한 뒤, 제도 버전과 회차를 명시적으로 연결한다. 이번 부분 관측을 일괄 승인하거나 원천 일반 조건을 덮어쓰지 않는다.
