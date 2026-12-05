# Qwen4 한국어 응답의 한자 혼입 측정과 토큰 억제 시험

**English summary.** A local Qwen4 35B-A3B (Q4_K_M GGUF) model sometimes leaks CJK Han characters into Korean answers. This repository contains a small measurement kit by Wellsa AI. Stage 1 sets `logit_bias=-100` on every vocabulary token whose decoded string contains a Han character (U+3400–4DBF, U+4E00–9FFF, U+F900–FAFF) on a llama.cpp server; 55,328 of 248,320 tokens are suppressed. Stage 2 is a regex check that only reports Han characters and never edits answers. On 60 Korean prompts (temperature 0, seed 37, 256-token cap, one run per condition): llama.cpp baseline 8/60 answers mixed (13.3%, character ratio 0.19%), Ollama baseline 7/60 (11.7%, 0.30%), llama.cpp with suppression 0/60. Caveats: requests that legitimately need Han characters break; byte-fragment tokens can combine into a Han character that stage 1 misses, so stage 2 is needed; one run per condition; truncated answers are counted; suppression was tested only on llama.cpp.

## 측정 개요

질문 60개를 일상·업무 메일·기술 설명·가상 조문 요약에 각 15개씩 배정했습니다. 서로 다른 두 장비(장비 A: llama.cpp 서버, 장비 B: Ollama)가 이미 서비스하던 동일 이름의 모델에 같은 질문과 시스템 지시를 순서대로 보냈습니다. 요청마다 온도 0, seed 37, 최대 생성 256토큰을 지정했습니다. 제공 API에 맞춰 llama.cpp는 OpenAI 호환 채팅과 `chat_template_kwargs.enable_thinking=false`, Ollama는 `/api/chat`과 `think=false`를 사용했습니다. 각 조건을 한 번 측정했습니다. 두 장비의 모델 파일·런타임·컨텍스트가 같다는 전제는 두지 않았습니다.

조건 이름은 다음과 같습니다.

- `llamacpp-baseline`: llama.cpp 기준
- `ollama-baseline`: Ollama 기준
- `llamacpp-han-suppression`: llama.cpp + 한자 토큰 억제

## 한자 판정 (2단계: 정규식)

본문에서 여러 줄의 코드 블록, Markdown 블록 인용, 한 줄 안에서 인용부호로 짝지어진 인용을 제외했습니다. 질문에 포함된 한자 코드포인트도 답변에서 제외하는 규칙을 적용했습니다. 이번 질문 60개에는 해당 범위의 한자가 없습니다. 본문 글자 수는 제외 처리 뒤의 공백을 뺀 유니코드 코드포인트 수이며 문장부호를 포함합니다. U+3400–4DBF, U+4E00–9FFF, U+F900–FAFF를 검사했습니다. 추론 필드와 API 오류는 본문에 넣지 않았습니다. 응답이 최대 토큰에서 끝났어도 받은 본문을 집계했고, 해당 건수를 별도 표시했습니다.

정규식 단계는 답변을 고치지 않고 세 조건 모두에서 한자를 발견한 답변, 글자 수, 해당 문자를 기록합니다. 토큰 경계에서 조합되는 한자처럼 토큰 단위 억제가 놓칠 수 있는 결과도 이 단계에서 검출할 수 있습니다.

## 1단계: 한자 토큰 억제

GGUF 파일의 토크나이저 메타데이터에서 어휘 목록만 읽기 전용으로 읽었습니다. 가중치는 복사하거나 다시 올리지 않았습니다. 토큰 248,320개 중 디코딩한 문자열에 위 범위의 한자가 하나 이상 포함된 55,328개 ID에 `logit_bias=-100`을 요청마다 지정했습니다. 후보 6개는 실행 중인 서버의 `/detokenize` 결과와 일치했습니다. 억제한 ID 목록은 `han-token-ids.json`입니다.

참고: [GGUF 형식](https://github.com/ggml-org/ggml/blob/master/docs/gguf.md) · [llama.cpp 서버 API](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)

## 결과

| 조건 | 한자가 섞인 답변 | 본문 한자 비율 | 256토큰 상한 도달 |
|---|---:|---:|---:|
| llama.cpp 기준 | 8/60 (13.33%) | 23/12,041 (0.1910%) | 13/60 |
| Ollama 기준 | 7/60 (11.67%) | 36/11,942 (0.3015%) | 11/60 |
| llama.cpp + 한자 토큰 억제 | 0/60 (0.00%) | 0/12,106 (0.0000%) | 13/60 |

llama.cpp 응답 60개 중 52개는 기준과 억제 두 조건에서 문자가 모두 같았습니다. 달라진 8개는 기준판에서 정규식에 걸린 8개와 일치했습니다. 미리 고른 10개(`quality-comparison.md`)에서는 9개가 같았고, D09의 혼입 문구는 자연스러운 한국어 표현으로 바뀌었습니다. 이 답변에는 강수 시간 범위와 장마전선이 머무는 기간에 관한 새 설명도 들어갔습니다. 10개 중 4개는 두 조건 모두 토큰 상한에서 끝났습니다.

## 한계

- 한자가 필요한 요청은 억제 조건에서 깨집니다. 별도 확인 문장(한자 두 글자를 그대로 출력하라는 요청)에서 기준은 漢字를 출력했고, 억제 조건은 `kanji`를 반복하다 24토큰 상한에서 끝났습니다.
- 바이트 조각 토큰이 이어져 한자를 만드는 경우 1단계가 놓칩니다. T12의 인용부에 남은 `痳`은 토큰 95998과 111의 UTF-8 바이트를 이어 붙여 만들어졌고, 두 토큰에는 단독으로 완성된 한자가 없어 억제 목록에 들어 있지 않았습니다. 이 문자는 인용 안에 있어 지정된 본문 집계에서는 제외했습니다. 그래서 2단계 정규식 검사가 필요합니다.
- T12는 인코딩 표의 전체 설명을 주지만 EUC-KR 해석 예에 오류가 있으며 두 조건에 그대로 남았습니다. 이 표본으로 전체 답변 품질의 동등성을 판정할 수 없습니다.
- 조건당 한 번만 측정했습니다. 256토큰 상한에서 잘린 답변도 집계에 포함했습니다.
- 억제는 llama.cpp에서만 시험했고 Ollama에서는 시험하지 않았습니다.
- 질문 60개와 단일 모델 파일에 한정한 결과이며, 다른 모델·양자화·질문 집합으로 일반화하지 않습니다.

## 파일

| 파일 | 내용 |
|---|---|
| `questions.tsv` | 질문 60개 (id, 분류, 질문) |
| `extract_han_tokens.py` | GGUF 어휘에서 한자 포함 토큰 ID 추출 |
| `han-token-ids.json` | 억제한 토큰 ID 55,328개 (정수 배열) |
| `bench.py` | 질문을 서버에 보내 응답을 JSONL로 저장 |
| `score.py` | 정규식 판정과 집계 |
| `regex-stage2.tsv` | 질문별 정규식 판정 |
| `summary.tsv` | 조건·분류별 집계 |
| `quality-comparison.md` | 미리 고른 10문의 기준·억제 응답 비교 |
| `common.py` | 공용 함수 |

원본 응답 JSONL은 포함하지 않았습니다. 따라서 `score.py`는 같은 절차로 직접 측정한 JSONL에 적용하는 용도이며, 표의 숫자는 `summary.tsv`와 `regex-stage2.tsv`에 기록되어 있습니다.

## 사용법

서버 주소와 모델 이름은 인자(`--server`, `--model`) 또는 환경 변수(`LLM_SERVER`, `LLM_MODEL`)로 지정합니다. 기본값은 `http://127.0.0.1:8080`과 `qwen4:35b-a3b`입니다. Python 3 표준 라이브러리만 사용합니다.

```bash
# 1) 토큰 ID 추출 (선택: --server 로 서버 detokenize 와 대조)
python3 extract_han_tokens.py --gguf /path/to/model.gguf --server http://127.0.0.1:8080

# 2) 측정
python3 bench.py llamacpp questions.tsv base.jsonl
python3 bench.py llamacpp questions.tsv suppressed.jsonl --bias han-token-ids.json
python3 bench.py ollama   questions.tsv ollama.jsonl --server http://127.0.0.1:11434 --model <모델 이름>

# 3) 판정과 집계
python3 score.py questions.tsv llamacpp-baseline=base.jsonl \
    llamacpp-han-suppression=suppressed.jsonl ollama-baseline=ollama.jsonl
```

## 라이선스

MIT. `LICENSE`를 참고하십시오.
