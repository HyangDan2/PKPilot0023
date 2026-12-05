# WO-0002 Gate B — 파츠 생성 · Part Inspector

- **워크오더**: PKPilot0023 — WO-0002 Art Direction & Idle Animation Correction (P0, 기존 PoC 교정)
- **기준선**: `fix/wo-0002-art-direction @ 24fbba81` (Gate A 문서·시안 커밋)
- **이번 단계**: **Gate B (Asset Verification)** — 실제 파츠 생성 + Part Inspector 구현. Gate C(30초 영상·Idle 완성 선언)는 **미착수**.
- **PO 선택 시안**: B안 · 따뜻한 앰버 라운지 (`concept-dimensional-tavern-b.png`)

---

## 1. 고해상도 마스터 확보 (`assets/wo-0002/master/original.png`)

| 항목 | 값 |
| --- | --- |
| 생성 베이스 | PO 승인 시안 B (1122×1402) |
| 교정 | `images --edit`로 **손가락 5지·그립·링** 교정, 얼굴·홍채·더블번·발광 헤드폰·앰버 라운지·우주 창 유지 |
| 작업 마스터 | **1639×2048** (높이 2048px) — Lanczos 1.461× 업스케일 + 휘도 언샤프 0.55 |
| 파일 | `assets/wo-0002/master/original.png` (=inspector `public/master/original.png`) |

- Gate A에서 지적된 잔을 쥔 손은 새 마스터에서 **양손 5지가 분리되어 보이고, 손가락 관절·링·손톱 하이라이트**까지 읽힌다 (확인: `check-hands` 크롭, 시안 B 대비).
- 원화 전체를 다시 그리지 않고 필요한 부분만 교정했으므로 Gate A에서 승인된 정체성(얼굴·보랏빛 눈·더블번·헤어 그라데이션)이 그대로 유지된다.

## 2. FIX-03 — 실제 파츠 생성

### 제작 방법 (마스킹 복제가 아닌 이유)

1. **라벨 파티션**: 마스터의 캐릭터 픽셀을 파츠별로 **한 번씩만** 배정하는 라벨맵을 만든다 (`scripts/gateb/masks2.py`).
   - 헤어: 라벤더 채널 차이(B−G) 기반 소프트 매트 + 구멍 채우기(어두운 그림자만 채우고 피부색 틈은 남김)
   - 얼굴/손: HSV 피부 마스크, 프린지 영역은 저임계값(B−G > −2)으로 **반투명 잔머리까지** 검출
   - 몸통: GrabCut(전경/배경 시드) + 손·헤드폰
   - 전경: 바 테이블 폴리라인 + 잔·병·촛대·꽃·코스터, 손은 제외(손이 잔/테이블 앞에 있으므로)
2. **가려진 영역 복원**: 각 파츠는 자기 실루엣 **전체**를 덮고(불투명 베이스), 앞에 그려지는 파츠(예: 앞머리, 옆머리, 잔)가 차지한 픽셀은 **자기 픽셀에서 복원**한다.
   - 얇은 가림(이마 위 잔머리, 눈두덩): 최근접 채움 + 소프트 블렌드
   - 넓은 가림(뒷머리 뒤 몸통, 손 뒤 테이블): 디퓨전 인페인트
   - → 앞머리를 움직여도 그 아래 **이마 피부**가, 옆머리를 움직여도 **옷/목**이, 잔을 움직여도 **손가락과 테이블**이 남는다.
3. **이중 렌더링 방지**: 앞 파츠의 알파가 0.9 이상인 픽셀은 뒤 파츠에서 **복원된 내용만** 남기고 마스터 픽셀은 쓰지 않는다. 그래서 눈/머리카락이 두 번 그려지지 않는다.
4. **경계·알파**: 파츠 경계는 2~3px 겹치게(팽창) 만들고, 실루엣은 소프트 알파(0.8px feather), 투명 픽셀에는 컬러 블리드(6px)를 넣어 WebGL 선형 샘플링에서 검은 테두리가 생기지 않게 했다.

### 파츠 목록 (정본: `public/parts/manifest.json`)

| 파츠 | 파일 | 크기(px) | z | sway | 비고 |
| --- | --- | --- | --- | --- | --- |
| 배경 | `background.png` | 1639×2048 | 0 | 0 | 캐릭터 제거 플레이트 + 마스터 외곽부 합성 (라운지·우주 창) |
| 뒷머리 | `hair_back.png` | 1027×922 | 1 | 0.45 | 몸 뒤에서 이어지는 백킹 레이어 (구멍 방지) |
| 몸통 | `body.png` | 1211×931 | 2 | 0 | 셔츠·베스트·양팔·손·헤드폰·목걸이 |
| 머리 | `head.png` | 846×846 | 3 | 0.08 | 얼굴·두상·더블번 (눈/앞머리/옆머리 영역은 복원) |
| 눈 | `eyes_open/half/closed.png` | 389×237 | 4 | 0 | 3상태, 동일 rect·동일 좌표 |
| 옆머리 | `hair_side.png` | 1036×1329 | 5 | 1.00 | 좌우 긴 머리 |
| 앞머리 | `hair_front.png` | 413×443 | 6 | 0.75 | 이마·눈 위 잔머리 |
| 전경 | `foreground.png` | 1639×533 | 7 | 0 | 바 테이블·잔·병·촛대·꽃·코스터 (손 뒤 복원) |

- 모든 파츠는 **RGBA PNG**(알파 보존), 좌표는 마스터 1639×2048 기준 `rect`로 manifest에 기록한다. 공통 피벗(`crown`, `neck`, `chest`)도 manifest에 있다.
- 눈 3상태는 같은 rect(389×237)를 공유한다 → Idle에서 이미지 스왑만으로 깜빡임.

### 알파 · 정합 검증

| 항목 | 결과 |
| --- | --- |
| 정지 합성 vs 마스터 (캐릭터 영역) | 평균 오차 **1.31/255**, p99 **10.3/255** |
| 캐릭터 외곽 | 평균 2.78 (배경 플레이트가 캐릭터 제거본이라 생기는 미세 차이) |
| 이중 렌더링 | 눈: 머리 파츠에서 제거 후 복원 → 1회 렌더. 머리카락: 파티션상 1회, 앞머리의 반투명 구간만 뒤 파츠 실루엣과 겹침 |
| 빈 공간 | 파츠 경계 2~3px 겹침 + 복원 레이어로 호흡/흔들림 시 갭 없음 (Idle 캡처 확인) |

- 비교 시트: `original-vs-composite.png` (Original · Composite · 차이 ×6)

## 3. FIX-04 — Part Inspector (4모드)

`inspector.html` (빌드 산출: `dist/inspector.html`)

| 모드 | 내용 |
| --- | --- |
| **Original** | 1639×2048 기준 원화 |
| **Composite** | 정지 합성(Canvas2D, 엔진 효과 없음) — manifest의 rect대로 그대로 그림 |
| **Parts** | 8개 파츠를 체커보드 위에 표시(이름·크기·알파%), 카드 클릭 시 밝은 배경 단독 보기 |
| **Idle** | WebGL2 메시 변형으로 호흡·머리 흔들림·깜빡임 재생 (기존 PoC의 슬라이더 유지) |

- 범용 편집기/워크벤치는 만들지 않았다.

## 4. 산출물 (모두 `/workspace/downloads/pkpilot0023-gate-b/`)

| 파일 | 내용 |
| --- | --- |
| `parts-grid.png` | 8파츠 썸네일 시트 (체커보드) |
| `original-vs-composite.png` | Original vs Composite vs 차이(×6) |
| `inspector-composite.png` | Part Inspector · Composite 모드 |
| `inspector-parts.png` | Part Inspector · Parts 모드 |
| `inspector-original.png` | Part Inspector · Original 모드 |
| `inspector-idle.png`, `inspector-idle-blink.png` | Part Inspector · Idle 모드 |
| `check-composite-pil.png`, `check-composite-half.png`, `check-composite-closed.png` | 눈 3상태 합성 검증 |
| `master-candidate.png`, `bg-from-master.png` | 마스터 원본 생성본 / 캐릭터 제거 플레이트 |

## 5. 한계 (Gate C에서 다룰 것)

- `hair_back`은 실제로 보이는 뒷머리가 아니라 **몸 뒤 빈 공간 방지용 백킹 레이어**다(디퓨전 복원). 화면에 드러나는 구간은 없다.
- 눈 반쯤/감김은 얼굴 크롭을 `images --edit`로 생성 후 ECC 정렬해 같은 좌표에 얹었다. 정지 상태에서 자연스럽고, 아주 미세한 눈꼬리 차이는 남아 있다.
- 배경 파츠는 캐릭터 제거 생성본과 마스터 외곽을 합성했다(캐릭터 뒤는 원래 보이지 않으므로).
- Idle 모션(호흡·흔들림·깜빡임)은 Gate B에서 "구조 검증" 수준이며, 30초 최종 영상/모션 튜닝은 **PO 승인 후 Gate C**.
