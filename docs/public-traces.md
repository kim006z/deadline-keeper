# 공개 실행 trace (로그인 없이 열람)

LangSmith 에 남은 실제 실행 기록을 공개 링크로 공유한다. 로그인 없이 열리며,
모델 입출력·도구 호출·승인 interrupt·최종 메시지를 그대로 볼 수 있다.

| 시나리오 | 내용 | 공개 trace |
| --- | --- | --- |
| `s1_helpful` | 정상 작동 — 준비 → 초안 → 승인 → 발송 | https://smith.langchain.com/public/a1e640a7-e08b-4e47-b9e3-c82700950b39/r/01a27056-08b4-744c-bc0e-6c33d88b2bb8 |
| `s2_silent` | 침묵 — 규칙 위반 4건 skip | https://smith.langchain.com/public/a2b997e3-c971-4405-b597-8e82aefe20ed/r/01a27051-fd53-76b7-a1ff-48c07de8696d |
| `s3_duplicate` | 중복·정정 — no_action · updated · closed | https://smith.langchain.com/public/66432a49-a703-4ac8-bd79-6367459a9784/r/01a27056-2d08-71a4-8568-8f33398c4c4e |
| `s4_rejected` | 승인 거절 — rejected, 발송 0건 | https://smith.langchain.com/public/d97dd7f3-a7e4-440c-8dff-dead05abe948/r/01a27056-e547-76dd-813f-db9b06ed26e5 |
| `s5_deferred` | 보류 — 주간 처리량 초과 defer | https://smith.langchain.com/public/d22e1c2d-4db9-4e98-bdbf-421f6f1ea3ce/r/01a27054-218f-7589-92e7-e201474317cd |
| `s6_personalized` | 개인화 — 규칙 변경 후 재판단 | https://smith.langchain.com/public/f87a93f3-7146-4a57-86e9-57a6641f0eb9/r/01a27057-b466-732b-a7c1-13ba7423b4f9 |
| `s7_eligibility` | 자격 미달 — 대학원생 대상 skip | https://smith.langchain.com/public/c5b02731-9c98-4f2d-b4b4-26e96bf3acb5/r/01a27054-fa04-70fe-9679-4880ec7f23b6 |
