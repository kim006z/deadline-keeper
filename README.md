# 마감지킴이 (Deadline Keeper)

**내 규칙으로 거르는 기회 비서** — 공모전·해커톤 공고를 지켜보다가, *내가 실제로 움직여야 할 때만* 말을 걸고, 바로 보낼 수 있는 초안까지 만들어 두는 퍼스널 에이전트.

> 2026 LangChain Personal Agent Hackathon (LangChain KR × AIFactory) 출품작
> 제작: 김정현 (Junghyun Kim) · 개인 참가
> 10쪽 설명서: [`docs/마감지킴이-설명서.pdf`](docs/마감지킴이-설명서.pdf) · 시연 영상(2:51): https://youtu.be/Y46U5ePpYTI
> Deep Agents + LangGraph + langchain-google-genai (무료 티어 Gemini)

---

## 1. 왜 만들었나

공모전·해커톤을 찾아다니는 일은 검색보다 **거르는 일**이 오래 걸린다.
공고를 열어 참가비, 반납 의무, 마케팅 동의, 오프라인 장소, 응모 자격을 하나씩 확인하고
"이건 내 규칙에 안 맞는다"를 매번 다시 판단한다. 알림 앱은 이 판단을 해 주지 않아서
결국 **안 맞는 공고 알림에 지치고, 진짜 마감 임박한 건은 놓친다.**

마감지킴이는 사용자의 규칙(무료만, 반납형 제외, 마케팅 동의 필수 제외, 이동 30분 초과 제외,
주 3건)을 알고 있다. 그래서

- **규칙에 걸리는 공고에는 조용하다.** (알림 0건)
- **통과한 공고에는 준비물 체크리스트·주간 계획표·지원 메일 초안까지 만들어 둔다.**
- **외부로 나가는 발송은 사용자 승인 뒤에만 한다.** 거절하면 아무것도 나가지 않는다.
- 모든 판단은 **근거 문장과 규칙 id**로 남고, LangSmith trace로 따라갈 수 있다.

### 사용 전 / 사용 후

| | 사용 전 | 사용 후 |
| --- | --- | --- |
| 하루 30분 | 공고 12건 열어 조건 확인, 9건은 규칙 위반으로 버림 | 받은편지함만 확인 (통과 3건만 보임) |
| 마감 관리 | 스프레드시트 수동 갱신, 연장 공지를 놓침 | 마감 변경이 오면 계획표가 갱신됨 |
| 지원 | 마감 전날 급하게 메일 씀 | 초안이 미리 있고 승인만 누르면 됨 |
| 중복 | 같은 공고를 두 번 확인 | 원장(ledger)으로 중복·철회를 걸러냄 |

---

## 2. 무엇을 판단하는가

판단 순서는 `src/keeper/prompts.py` 의 시스템 프롬프트에 그대로 적혀 있고,
사용자 규칙은 `data/persona/profile.json` 의 **R1~R6** 이다.

| 단계 | 확인 | 결과 |
| --- | --- | --- |
| A | 새 정보인가? (중복·이미 처리·철회·마감 지남) | `no_action` / `closed` — 개입 없음 |
| B | 응모 자격이 사용자와 맞는가 (학부생/나이/지역) | `skip` |
| C | **R1** 참가비·유료 응모 | `skip` |
| D | **R2** 반납 의무 대여형 | `skip` |
| E | **R3** 마케팅 수신 동의 필수 | `skip` |
| F | **R4** 오프라인 이동 30분 초과 | `skip` |
| G | **R6** 관심 분야(AI·디자인·글쓰기) 무관 | `skip` |
| H | **R5** 주간 처리량(3건) 초과 | `defer` (다음 주 대기열) |
| I | 통과 | `prepare` → 계획표·체크리스트·초안 → 승인 → `sent` |

원칙 셋:

1. **근거 없는 판단은 없다.** 공고는 `read_listing` 으로 원문을 읽고, 인용 문장을 원장에 남긴다.
2. **새 정보가 없으면 조용하다.** 중복 이벤트·이미 처리한 공고·철회 공고는 알리지 않는다.
3. **외부 행동은 승인 뒤에.** 발송 도구는 LangGraph `interrupt` 로 멈추고, 승인/거절이 원장에 남는다.

---

## 3. 구조

```
입력 이벤트(inbox/*.json)
   │  listing_published / deadline_changed / listing_withdrawn
   │  profile_rule_changed / result_announced
   ▼
Deep Agent (create_deep_agent)  ── 근거 검토자 서브에이전트(evidence_checker)
   │   읽기 도구: read_listing · read_profile · read_history · read_decision_log
   │              search_listings · list_inbox · read_event · weekly_load · today
   │   쓰기 도구: record_decision · write_artifact · create_application_draft · schedule_reminder
   │   외부 도구: send_application_email  ← 승인 게이트(HITL interrupt)
   ▼
out/ (계획표·체크리스트·초안)   ledger.jsonl (판단 원장)   outbox/ (승인 후 발송본)   LangSmith trace
```

- **모델**: `gemini-3.5-flash-lite` / `gemini-3-flash-preview` 등 무료 티어 모델.
  무료 한도는 모델별로 따로 있어서, 한 모델이 소진되면 같은 무료 티어의 다음 모델로 넘어간다
  (`KEEPER_MODEL_FALLBACKS`). 유료 결제 경로는 쓰지 않는다.
- **승인 게이트**: `interrupt_on={"send_application_email": True}` (HumanInTheLoopMiddleware).
  승인하지 않으면 그 도구는 실행되지 않고, 실행 기록에 `rejected` 로 남는다.
- **시뮬레이션 발송**: 데모에서는 실제 SMTP 대신 `outbox/` 에 `.eml` 사본을 남긴다
  (`X-Keeper-Simulated: true`). 실제 연동 시 이 도구만 교체하면 된다.

---

## 4. 빠른 시작

```bash
# 1) 설치
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2) 무료 Gemini API 키 (Google AI Studio → Get API key, 결제 연결 없이 무료 티어)
export GOOGLE_API_KEY="..."           # 필수
export LANGSMITH_API_KEY="..."        # 선택: trace 를 남기려면
export LANGSMITH_TRACING=true
export LANGSMITH_PROJECT=langchain-personal-agent

# 3) 시나리오 목록 / 실행
PYTHONPATH=src python -m keeper list
PYTHONPATH=src python -m keeper run scenarios/s1_helpful

# 4) 모든 시나리오 실행 (무료 한도 안에서 순서대로)
PYTHONPATH=src python -m keeper run-all
```

실행 결과는 `runs/<시나리오>/<시각>/` 에 남는다.

```
runs/s1_helpful/20261214-014127/
├── result.json      이벤트별 판단·승인 결정·산출물·trace id/URL
├── transcript.md    사람이 읽는 실행 기록
└── workspace/
    ├── ledger.jsonl  판단 원장 (seq, event_id, action, reason, rule_refs, evidence)
    ├── out/          계획표·체크리스트·초안
    └── outbox/       승인 후 발송본
```

### 예제 데이터

| 경로 | 내용 |
| --- | --- |
| `data/persona/profile.json` | 가상 사용자 '하린'(23, 대학생)의 목표·관심·규칙 R1~R6 |
| `data/persona/listings/*.md` | 공고 원문 12건 (조건이 본문 문장 안에 있음) |
| `data/persona/history.json` | 지원·무시·알림 이력 |
| `scenarios/*/scenario.json` | 입력 이벤트 + 사용자의 승인/거절 |
| `scenarios/*/expect.json` | 이 실행에서 나와야 하는 판단(재현 검증용) |

> 개인정보: 대회 규칙에 따라 **실제 개인정보를 넣지 않았다.** 사용자·주최·연락처는 모두 가상이다.

---

## 5. 핵심 실행 기록 (실제 Gemini · 실제 trace)

`runs/` 에 실제 실행 결과가 그대로 들어 있다. `result.json` 의 `trace_url` 이 LangSmith trace 다.

| # | 시나리오 | 입력 | 판단 | 결과 |
| --- | --- | --- | --- | --- |
| 1 | `s1_helpful` 정상 작동 | 신규 공고 L-1031 (무료·온라인·AI, D-5) | `prepare` → 초안 → **승인** | 계획표·체크리스트·초안 + `outbox/` 발송본 |
| 2 | `s2_silent` 침묵 | L-1032 유료 / L-1033 반납형 / L-1034 마케팅 동의 / L-1035 부산 2박3일 | `skip` ×4 (R1·R2·R3·R4) | 알림 0건, outbox 0건 |
| 3 | `s3_duplicate` 중복·정정 | 이미 처리한 L-1037 재공고 → 마감 연장 → L-1041 철회 | `no_action` → `updated` → `closed` | 계획표 마감 12-22 로 갱신, 재알림 없음 |
| 4 | `s4_rejected` 승인 거절 | L-1040 온라인 해커톤 (D-6) | `prepare` → 초안 → **거절** | `rejected` 기록, 발송 0건 |
| 5 | `s5_deferred` 보류 | 이번 주 3건 처리 완료 상태 + L-1038 | `defer` (R5) | 대기열로 넘김, 외부 행동 없음 |
| 6 | `s6_personalized` 개인화 | 사용자가 R1 을 '1만원 이하 허용'으로 변경 | `skip` 했던 L-1042 를 재판단 → `prepare` → **승인** | 초안 + 발송본 |
| 7 | `s7_eligibility` 자격 미달 | L-1036 대학원생 대상 | `skip` (원문 인용) | 알림 없음 |

상세 인용과 승인 장면은 `docs/마감지킴이-설명서.pdf` 6~8쪽에 정리했다.

### 공개 실행 trace (로그인 없이 열람)

- **s1_helpful** — 정상 작동 — 준비 → 초안 → 승인 → 발송  
  https://smith.langchain.com/public/a1e640a7-e08b-4e47-b9e3-c82700950b39/r/01a27056-08b4-744c-bc0e-6c33d88b2bb8
- **s2_silent** — 침묵 — 규칙 위반 4건 skip  
  https://smith.langchain.com/public/a2b997e3-c971-4405-b597-8e82aefe20ed/r/01a27051-fd53-76b7-a1ff-48c07de8696d
- **s3_duplicate** — 중복·정정 — no_action · updated · closed  
  https://smith.langchain.com/public/66432a49-a703-4ac8-bd79-6367459a9784/r/01a27056-2d08-71a4-8568-8f33398c4c4e
- **s4_rejected** — 승인 거절 — rejected, 발송 0건  
  https://smith.langchain.com/public/d97dd7f3-a7e4-440c-8dff-dead05abe948/r/01a27056-e547-76dd-813f-db9b06ed26e5
- **s5_deferred** — 보류 — 주간 처리량 초과 defer  
  https://smith.langchain.com/public/d22e1c2d-4db9-4e98-bdbf-421f6f1ea3ce/r/01a27054-218f-7589-92e7-e201474317cd
- **s6_personalized** — 개인화 — 규칙 변경 후 재판단  
  https://smith.langchain.com/public/f87a93f3-7146-4a57-86e9-57a6641f0eb9/r/01a27057-b466-732b-a7c1-13ba7423b4f9
- **s7_eligibility** — 자격 미달 — 대학원생 대상 skip  
  https://smith.langchain.com/public/c5b02731-9c98-4f2d-b4b4-26e96bf3acb5/r/01a27054-fa04-70fe-9679-4880ec7f23b6


---

## 6. 테스트

```bash
python3 -m pytest tests -q                  # 오프라인 전체 (모델 호출 없음)
KEEPER_LIVE=1 python3 -m pytest tests/test_scenarios_live.py -v   # 저장된 실행 기록 검증
```

- **오프라인 테스트**: 저장소·도구·시나리오 계약 + **승인 게이트 배선 테스트**
  (대본 모델로 `send_application_email` 이 승인 전에는 실행되지 않고, 승인 후에만 실행되며,
  거절하면 발송되지 않는 것을 확인).
- **실행 기록 검증**: `runs/` 의 원장을 `scenarios/*/expect.json` 과 대조한다.
  저장소만 받아도 수상 후보 재현 검증을 그대로 돌릴 수 있다.

---

## 7. 알려진 한계

- **발송은 시뮬레이션**이다(`outbox/*.eml`). 실제 SMTP·포털 자동 접수는 붙이지 않았다.
- **이동 시간은 원문에 적힌 장소로 판단**한다. 실제 경로 탐색 API 없이 '부산 2박 3일' 같은
  명시적 단서와 거주 지역으로 판단하므로, 애매한 근교 행사는 모델이 보수적으로 제외할 수 있다.
- **무료 티어 한도**(모델별 일일 요청 수) 때문에 실행 중 모델이 바뀔 수 있다. `result.json` 의
  `events[].model` 에 실제 사용 모델을 남긴다.
- **공고 수집은 파일 이벤트 입력**이다. 실시간 크롤러·메일 연동은 이 저장소에 없다
  (요강이 "로컬 이벤트 재생"도 인정하므로 재생 방식으로 구현).
- 판단은 확률적이다. 그래서 결과를 `expect.json` 으로 고정해 두고, 규칙이 바뀌면 함께 고친다.

---

## 8. 라이선스

MIT (`LICENSE`). 예제 데이터는 전부 가상이다.
