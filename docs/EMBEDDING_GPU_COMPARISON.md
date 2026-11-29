# GPU 임베딩 실측 비교

2026-11-27 / RTX 4070 Ti 12GB. 세 모델의 동일 평가셋 실측 완료. 과거 회사 CPU 평가와 구분한다. 이후 사용자 선택으로 KURE-v3 1024차원을 확정했다. 전체 생성·웹 의미 검색 전환은 아직 하지 않았다.

## 사용자 선택 및 정리

- 사용자 확정: KURE-v3, revision 5b0494e801cd5cc21234012df1b83cfdb42b2065, 1024차원, CUDA float16, 문서 배치2, query:/passage: 접두사, L2 정규화. config/embedding.json에 기록했다.
- KURE 가중치와 비교 벡터는 보존했다. BGE/Qwen의 비교 벡터는 삭제했고 결과 JSON·평가셋·질문별 순위는 보존했다.
- 모델 폴더 삭제는 자동 승인 검토에서 blocked by policy로 거부됐다. 따라서 D:/Bene_Fit/models/embedding-comparison/bge-m3 및 qwen3-4b 폴더는 여전히 남아 있다. 삭제 완료로 오인하지 않는다.
- AURORE의 Ollama bge-m3:latest와 aurore-local:12b는 별도 서비스 자산이며 삭제하지 않았다.
- config의 backend=postgresql / status=selected_pending_pg_implementation은 선택 상태다. 모델을 DB에 활성 등록했다는 뜻이 아니다. 기존 SQLite/CPU 모델 로더와 다운로드 스크립트는 명시적으로 차단했다. PG 어댑터와 pgvector 환경은 후속이다.

## 결과

| 모델·출력 차원 | 지정 근거 Hit@1 | Hit@5 | MRR | 제도 자체 Hit@1 |
|---|---:|---:|---:|---:|
| BGE-M3 / 1024 | 17/24 (70.8%) | 24/24 | 0.8299 | 24/24 |
| KURE-v3 / 2048 | 20/24 (83.3%) | 24/24 | 0.9097 | 24/24 |
| KURE-v3 / 1024 | 20/24 (83.3%) | 24/24 | 0.9097 | 24/24 |
| Qwen3-Embedding-4B / 2560 | 20/24 (83.3%) | 24/24 | 0.9063 | 24/24 |
| Qwen3-Embedding-4B / 1024 | 19/24 (79.2%) | 24/24 | 0.8833 | 24/24 |

Hit@k는 지정한 정답 근거 중 하나가 상위 k개에 들어간 질문 비율이다. 전체 관련 근거의 Recall이 아니다. **제도 자체는 세 모델 모두 1위로 찾았으며, 차이는 주로 같은 제도 내 문단 순위다.** 다른 문단도 정답일 수 있어 Hit@1 차이를 실제 오답률 차이로 해석하지 않는다.

| 모델 | 문서 1024개 인코딩 | 조각/초 | 질의 중앙값 / p95 | 최대 GPU 할당 / 예약 |
|---|---:|---:|---:|---:|
| BGE-M3 | 8.23초 | 124.4 | 12.1 / 17.7ms | 1.10 / 1.13GiB |
| KURE-v3 | 10.60초 | 96.6 | 17.8 / 36.1ms | 2.22 / 2.27GiB |
| Qwen3-Embedding-4B | 28.26초 | 36.2 | 51.4 / 64.9ms | 7.68 / 7.96GiB |

질의 시간은 인코딩만 측정했다. HTTP·DB·검색·재순위·답변 생성 시간은 포함하지 않는다. 메모리는 Torch 측정값으로 화면·드라이버·다른 앱을 포함한 전체 VRAM이 아니다. 차원 절단은 같은 원본 벡터를 사용하므로 인코딩 비용은 변하지 않는다. 모델 로딩은 BGE26.77초/KURE21.21초/Qwen64.66초였고 인코딩 시간에서 제외했다. 다운로드는 사전 병렬 수신·캐시 사용 여부가 달라 속도 비교 대상으로 쓰지 않는다.

## 판단

- 근거 문단 순위와 자원 균형의 후속 후보로 **KURE-v3 1024차원**을 제안한다. 이번 표본에서는 2048차원과 집계 지표가 같고, 벡터 저장 공간은 절반이다. 사용자 최종 선택을 대신하지 않는다.
- BGE는 가장 가벼웠고 제도 탐색·상위5 근거 적중은 동일했다. 현재 결과로 BGE가 서비스에 부적합하다고 판단하지 않는다.
- Qwen 기본 차원은 KURE와 Hit@1이 같았지만, 이번 장비·배치에서는 더 많은 메모리와 인코딩 시간을 사용했다. 더 큰 모델이라는 이유만으로 우선하지 않는다.
- 운영 확정 전 전체 코퍼스의 어려운 유사 제도·예외·시점·지역 질문 및 독립 보류 평가셋으로 재확인한다. 표본을 늘려도 초기 라벨은 별도 버전으로 보존한다.

BGE→KURE에서 개선된 순위 예: 행복주택 복학 예정 대학생(g05) 2→1, 긴급복지 교육지원 중복 제외(g17) 2→1, 한부모가족복지시설 소득 예외(g23) 3→1. Qwen과 KURE는 생계급여 계산 근거(g24)에서 Qwen이 1위/KURE2위였고, 긴급 해산비(g16)는 KURE1위/Qwen2위였다. 모든 관련성 판정이 완전한 것은 아니다.

## 실측 검증과 한계

- 세 결과의 동결 해시·GPU·정밀도·SDPA·캐시 비활성·배치·문서/질문 수·패키지 버전 동일함을 검사했다. 벡터 shape 및 유한값도 확인했다.
- 모델은 별도 프로세스로 GPU에서 순차 실행했다. KURE는 BGE 파일 다운로드 중 먼저 실행했지만 GPU 모델 실행은 겹치지 않았다.
- 실제 최대 입력 토큰: BGE699/KURE848/Qwen888. 잘린 입력은 0개다. 8192토큰 장문 성능이나 최대 배치는 검증하지 않았다.
- 문서 인코딩은 모델별 1회, 질의는 워밍업 후 3회다. 모델별 최적 배치를 탐색하지 않았고 시스템 부하·실험 순서를 엄격하게 통제한 반복 실험은 아니다.
- KURE 로딩에서 공식 config의 rope_parameters.apply_yarn_scaling 미인식 경고가 있었다. 원본 config는 수정하지 않았다. 장문·로터리 설정 호환성은 추가 확인 대상이다.
- DB의 emb_model·승인 규칙이 0개임을 확인했다. 비교 벡터는 파일로만 저장했다. 자격 판정·생성형 답변·전체 벡터 생성 결과가 아니다.

원시 결과·질문별 순위: data/model-comparison-gpu/{bge-m3,kure-v3,qwen3-4b}-result.json. 선택한 KURE의 kure-v3-vectors.npz만 유지한다 (모두 Git 제외).

## 비교 설계

- 후보: BAAI/bge-m3, nlpai-lab/KURE-v3, Qwen/Qwen3-Embedding-4B.
- 같은 GPU, float16, SDPA, 문서 배치 2, 질의 배치 1. 자동 CPU 폴백·입력 잘림을 허용하지 않는다.
- KURE의 query/passage 접두사와 Qwen 공식 질의 지침을 사용한다. BGE는 접두사 없이 인코딩한다.
- BGE/KURE는 기존 고정 revision을 유지한다. Qwen은 최초 다운로드 전 공식 저장소 SHA를 조회하고 파일에 고정한다.
- 기본 출력 차원과 KURE/Qwen의 1024차원 절단·재정규화 결과를 비교한다. 차원 축소는 인코딩 시간 절감이 아니다.
- 문서 인코딩 1회, 워밍업 후 질의 3회. 처리량·질의 중앙값/p95·Torch 최대 할당/예약 GPU 메모리를 기록한다. Torch 메모리는 전체 시스템 VRAM과 다르다.
- 로딩·다운로드 시간은 검색 인코딩 시간과 분리한다. 모델은 하나씩 별도 프로세스로 실행한다.

## 평가 데이터

현재 PostgreSQL의 공개 원문 조각에서 문서 1,024개·질문 24개·정답 근거 22개를 결과 확인 전에 고정했다. 같은 제도의 다른 문단과 무작위 다른 제도를 포함한다. 입력에 제도 제목 등 기존 검색 메타데이터도 포함된다.

- 질문 정의: eval/embedding_gpu_queries.json
- 동결 데이터: data/model-comparison-gpu/evaluation.json (Git 제외)
- SHA256: f3bb5b063f6342e0c6e00a62f4ce85f984926d259bb477a9b07cb45f94219ad1
- 생성: scripts/prepare_gpu_embedding_eval.py (현재 PG 읽기 전용)
- 측정: scripts/benchmark_embedding_gpu.py
- 지표 단위 검사: scripts/test_gpu_embedding_metrics.py 통과. 모델이나 CUDA는 사용하지 않은 지표 검사다.

합성 질문과 부분적인 정답 주석으로 구성된 작은 표본이다. 선택한 원문 근거를 찾는 능력만 평가하며 모든 관련 근거의 Recall, 최신 정책 정확도, 실제 자격 판단, 전체 코퍼스 검색 품질을 대신하지 않는다. CPU 시절의 32개 질문과 직접 비교하지 않는다.

## 실행 경계

측정 결과·벡터는 data/model-comparison-gpu, 모델은 D:/Bene_Fit/models/embedding-comparison, HF 캐시는 D:/Bene_Fit/cache/huggingface에 둔다. DB 모델 등록·활성 전환·전체 벡터 생성은 하지 않는다.

준비 시 GPU 메모리 약 11GB/12GB가 사용 중이었다. 사용자가 영향을 확인하고 잠시 내린 뒤 비교하도록 허용했다. AURORE 코드·DB·모델 파일은 변경하지 않는다.

환경 설치·import 확인 완료: torch 2.11.0+cu128, CUDA 12.8, torch.cuda.is_available()=True, sentence-transformers 6.3.0, transformers 5.24.1. 전체 패키지는 eval/embedding-gpu-runtime-lock.txt에 기록했다. 설치는 이 프로젝트 가상환경에만 적용했다.

Ollama의 bge-m3:latest와 aurore-local:12b를 메모리에서 해제했다. AURORE supervisor는 10분마다 재로딩하므로 실행 인자를 기록하고 잠시 중지했다. 웹·AI health HTTP200, Ollama HTTP200/상주 모델0, GPU 약11GB 여유를 확인했다. 모델 파일이나 기존 벡터는 삭제하지 않았다. 새 요청은 다시 로딩을 유발할 수 있으며 첫 요청 지연·시간 초과 가능성이 있다.

Xet 전송이 진행되지 않아 HF_HUB_DISABLE_XET=1의 일반 HTTP 전송으로 전환했다. 버전과 평가셋은 유지했다. 중단 전송의 임시 파일이 다운로드 진행률에 중복 합산된 것을 확인해 정정했고, 종료 후 잔여 임시 파일 약1.39GB를 정리했다. 모델 가중치·결과는 보존했다.

**복구 완료:** 기록된 실행 인자(collectors=false)로 AURORE supervisor를 숨김 창으로 재시작했다. bge-m3:latest(4096 context) 및 aurore-local:12b(8192 context)가 다시 상주하고, 웹3000/백엔드3001/AI8001 모두 HTTP200을 확인했다. 복구 시 supervisor PID64556이며 다음 세션에서는 재확인한다. GPU 전체 사용량은 복구 후 약10.8GB로 돌아왔다. 사용자 입력에 대한 실제 법률 답변 품질을 재검증한 것은 아니다.

기록: data/model-comparison-gpu/ollama-before.json / ollama-restored.json / restored-supervisor.pid (Git 제외). AURORE 소스·DB·모델 파일은 변경하지 않았다.

실제 aurore-local:12b는 /api/show 기준 Gemma4 약11.9B / Q4_K_M이다. 4비트 양자화와 4B 파라미터는 다르다. 이번 Qwen3-Embedding-4B는 검색용 모델로 AURORE 생성 모델 교체가 아니다.

```powershell
.venv-embedding\Scripts\python.exe scripts/prepare_gpu_embedding_eval.py
.venv-embedding\Scripts\python.exe scripts/test_gpu_embedding_metrics.py
.venv-embedding\Scripts\python.exe scripts/benchmark_embedding_gpu.py bge-m3
.venv-embedding\Scripts\python.exe scripts/benchmark_embedding_gpu.py kure-v3
.venv-embedding\Scripts\python.exe scripts/benchmark_embedding_gpu.py qwen3-4b
```

## 공식 참고

- https://huggingface.co/BAAI/bge-m3
- https://huggingface.co/nlpai-lab/KURE-v3
- https://huggingface.co/Qwen/Qwen3-Embedding-4B
- https://pytorch.org/get-started/locally/
