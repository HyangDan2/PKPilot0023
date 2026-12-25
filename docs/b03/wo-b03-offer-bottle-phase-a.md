# WO-PKP0023-B03 REV01 — Offer Bottle · Phase A (설계)

[이슈 #3](https://github.com/HyangDan2/PKPilot0023/issues/3#issuecomment-8004303405) · 기준 `main@ba75f30841c1fd43107e1e3418508ab4f3f9b448` · 분기 `feature/b03-offer-bottle`. `main`과 Pages는 바꾸지 않는다.

**상태: 설계 제출 / Phase B는 원화 대기로 BLOCKED.** actual key pose 원화는 아직 없다. 작업 환경에 이미지 생성·편집 도구가 없고(이전 플레이트를 만든 `images --edit` 포함), 병을 쥔 손은 기존 파츠를 늘여 만들 수 없다. 아래 그림은 위치·시간 안내선이며 원화가 아니다.

## 1. 스토리보드

![blockout](storyboard-blockout.jpg)

사용하는 팔은 화면 오른쪽의 들고 있는 팔이다. 왼손은 테이블을 짚은 현재 원화를 그대로 유지한다.

| 구간 | 시간 | 동작 | 병의 위치/가림 | 몸·시선 |
| --- | --- | --- | --- | --- |
| K0 → K1 | 0–1.4s | 오른손을 테이블 아래로 | 없음(테이블 아래) | 눈 half + 홍채 아래쪽, 고개 2° |
| K1 → K2 | 1.4–3.0s | 병을 쥔 채 들어 올림 | 테이블 **뒤**, 상판에 가려짐 | 상체 2–3px 따라감 |
| K2 → K3 | 3.0–4.6s | 손님 쪽으로 내밂, 1.00→1.15배 | 상판 가장자리를 넘는 순간 테이블 **앞** | 시선 정면, 고개 복귀 |
| K3 | 4.6–6.6s | 건네는 자세 유지 | 테이블 앞 | 호흡·깜빡임 유지 |
| K3 → K4 → K0 | 6.6–10.0s | 역경로로 병을 테이블 아래에 두고 손 복귀 | 뒤로 넘어가 상판에 가려진 뒤 손만 올라옴 | Idle 복귀 |

병은 화면 밖이나 테이블 아래에서만 나타나고 사라진다. 1회 재생이며 루프하지 않는다.

## 2. 레이어와 피벗

| z | 레이어 | 비고 |
| --- | --- | --- |
| 0–1 | background, hair_back | 기존 |
| 2 | body (오른팔 제거판) | 팔 뒤 옷·몸통이 드러나므로 복원 원화 필요 |
| 2.5 | arm_upper_r → arm_fore_r | 어깨·팔꿈치 피벗 |
| 2.6 | bottle / hand_grip_r | 손가락이 병 **앞**, 손바닥이 병 **뒤**: 손을 2장으로 분리 |
| 3–7 | head, eyes, mouth, hair | 기존 |
| 8 | foreground(테이블) | K1–K2에서 손·병을 가림 |
| 9 | bottle/hand (offer) | K3 구간만. 전환은 병 밑면이 상판 가장자리(y≈1300)를 넘는 프레임 |

피벗 초기값(스테이지 px): 어깨 (722,775), 팔꿈치 K0 (780,1168), 손목 K0 (878,947). 병은 손바닥 중심에 고정 부착하고 손과 같은 변환을 받는다. 파츠 원화가 오면 관절 위치를 다시 잰다.

## 3. 필요한 파생 원화 (공급 요청)

공통 조건: `assets/wo-0003/master.png`를 베이스로 한 편집. 1086×1448, 같은 카메라·조명·선화. 얼굴·헤어·의상·왼손·테이블은 바꾸지 않는다. 받은 파일은 `assets/b03/gen/`에 두며 기존 파일은 덮어쓰지 않는다.

| 파일 | 내용 | 편집 지시문(초안) |
| --- | --- | --- |
| `no_right_arm.png` | 오른팔·손·그 소매가 없는 상태 (몸통·드레스·배경 복원) | Remove only her raised right-side arm, hand and that arm's sheer sleeve; repaint the dress, waist and bar behind it. Change nothing else. |
| `key_grip.png` | K2: 병목 아래 몸통을 쥔 손, 팔은 내린 자세 | Same character and framing. Her right-side arm reaches down and holds an elegant wine bottle upright, fingers wrapped around it, bottle lower half behind the counter edge. |
| `key_offer.png` | K3: 병을 앞으로 내민 자세 | Same character and framing. She presents the same bottle forward toward the viewer with her right-side hand, forearm foreshortened, bottle slightly larger, label facing viewer. |
| `bottle.png` | 병 단독, 투명 배경, 높이 ≥ 600px | The same bottle alone, front view, transparent background, full length, no hand. |
| `hand_grip.png` | 병 없는 쥔 손 (손가락 5개, 손목·커프 포함), 투명 배경 | The same gripping hand alone without the bottle, transparent background, wrist and cuff included. |

수용 기준: 손가락 5개와 비례 일치 · 병 모양/라벨이 K2·K3·단독에서 동일 · 마스터 대비 얼굴 영역 불변 · 커프와 손목 경계에 잘린 흔적 없음. 생성 결과가 기준을 못 넘으면 해당 장을 다시 받는다.

## 4. 원화 수령 후 구현 (Phase B·C)

- `?action=offer-bottle` 선택 모드. 1회 재생·정지·재시작. 기본 Idle과 `?idle=natural`은 그대로 둔다.
- 팔은 어깨·팔꿈치 mesh 회전, 손은 K0/grip/offer 키포즈 교체(전환은 이동 중간의 짧은 교차 페이드). 2D 회전만으로 전방 원근이 어색하면 중간 키포즈 1장을 추가 요청한다.
- 시선·눈은 기존 `eyes_half`와 홍채 이동을 쓴다. 고개 끄덕임은 이번에도 하지 않는다.
- 검증: 부착·가림·손가락 수 프레임 검사, 정적 영역, 시작=종료 프레임, GPU FPS/P95, 녹화.

## 롤백

이 분기는 병합 전까지 배포에 영향이 없다. 배포 기준은 `main@ba75f30`.
