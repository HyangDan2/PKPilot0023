# WO-PKP0023-B02-RESUME-REV00 — 인수·재현·교정 보고

[이슈 #2](https://github.com/HyangDan2/PKPilot0023/issues/2) · 기준 `beta@55abc37987719ef70c155556773e5d5f518444cb` · 작업 분기 `feature/b02-resume-chloe`. `main`과 Pages는 건드리지 않았다. 아래는 작업자 자체 검증이며 독립 QA가 아니다. **시각 수용은 PO 판정 대기다.**

> **2026-12-24 갱신:** Overlord order에 따라 이 후보를 `main`에 병합하고 Pages에 배포한다. 위의 "건드리지 않았다"와 아래 "PO 판정 대기", "병합하지 않으면"은 제출 시점 기록이다. 배포 전 롤백 지점은 `main@8f2f3dd`.

## Gate A — 형상과 재현

- `beta`, `main@8f2f3dd92299b579476e299b908b6c5bd96c0d04` 모두 WO 기재와 일치했다.
- **라이브 PoC는 승인 B 향단이가 아니다.** Pages는 `main`(2026-12-05 배포)을 서빙하며, 초록 눈·초록 의상의 초기 PoC 캐릭터가 표시된다. 승인 B 원화 작업은 전부 `beta` 계열에 있다.
- 승인 원화(`assets/wo-0003/master.png`)와 파츠가 저장소에 모두 있어 새 원화 없이 재현할 수 있었다.
- 모든 기존 모드를 Apple M6 GPU(ANGLE Metal, Chrome 159)에서 같은 시각·강도로 렌더했다.

### 중단 원인 (증거로 분리)

| 증상 | 원인 | 분류 |
| --- | --- | --- |
| 움직일 때 머리·어깨·팔 둘레에 검은 캐릭터 모양 그림자 | 배경판이 캐릭터 안쪽에 밝기가 다른 생성 장면(`gen/background.png`)을 그대로 끼워 넣었다. 이전 REV.01은 팔 ROI만 고쳤다 | 레이어 제작 |
| 팔이 움직이면 손목 옆에 흰 조각과 검은 선이 남음 | 커프·소매 조각이 `hair_side`/`hair_back` 소유여서 머리카락과 함께 흔들리고 팔을 따라가지 않았다 | 레이어 소유권 |
| 호흡할 때 목걸이 아래에 검은 가로선 (기본 Idle 포함) | `head`에 목·옷깃이 들어 있는데 얼굴 변위를 받아, 몸통 변위와 어긋나 경계가 벌어졌다 | 변위 수식 |
| 조합 동작이 기계적 | 10초 주기 반복, 고개가 0.75초에 4° 이동, 좌→우가 거의 연속 | 타임라인 |

피벗·물리 파라미터는 원인으로 확인되지 않아 바꾸지 않았다.

## Gate B — 교정

원본 PNG는 덮어쓰지 않았다. 파생 파츠는 [`public/parts/b02-resume/`](../../public/parts/b02-resume)에 있고 [`scripts/b02_resume/build_assets.py`](../../scripts/b02_resume/build_assets.py)가 원본에서 재생성한다(2회 연속 동일 출력). `build_parts.py`로 manifest를 다시 만들면 이 스크립트를 뒤이어 실행해야 한다.

- **배경** — 캐릭터 밖은 승인 마스터 픽셀, 안쪽은 생성 플레이트를 주변 색에 맞춰 합성. 새 원화 생성 없음. REV.01의 팔 전용 복원 플레이트는 더 쓰지 않는다(파일은 보존).
- **커프 조각** — 스테이지 y≥735의 헤어 픽셀을 몸통 레이어로 이관.
- **옷깃** — `rig.breath.faceBlend=[590,655]`: 얼굴 아래는 몸통과 같은 변위를 쓴다. 경계 밑에는 불투명 마스터 픽셀을 몇 px 겹쳐 두었다.
- **타임라인** — 선택형 `naturalProfile`(24초 루프): 고개 좌 2.4–8.1s, 팔·손가락 8.4–13.4s, 고개 우(0.7배) 12.6–18.0s, 작은 팔 17.6–21.9s. 고개 ±4°, 팔 1.5×, 손가락 0.065rad, `damped` 스프링 등 승인 범위는 그대로이며 시간만 늘리고 팔 진폭은 낮췄다(lift 1.0→0.8, lower 0.72→0.55, wrist 0.061→0.05).

## Gate C — 검토 방법

```bash
git checkout feature/b02-resume-chloe
npm install && npm run build && npm run preview
```

| 주소 (`http://127.0.0.1:4183/`) | 내용 |
| --- | --- |
| `?idle=natural` | **새 후보** — 호흡·깜빡임·헤어 + 고개·팔·손가락·헤어 후행 |
| `?idle=natural&gateb=head-hair` / `arm-finger` | 동작 분리 |
| `/` | 기존 Profile C (배경·커프·옷깃 교정만 적용) |
| `?gateb=combined`, `?articulation=…`, `?idle=b01` | 기존 모드 유지 |

영상(실제 WebGL2 캔버스 녹화): [새 후보](resume-evidence/natural.mp4) · [최대 강도](resume-evidence/natural-max.mp4) · [전/후 나란히](resume-evidence/before-after.mp4) · [전/후 확대](resume-evidence/before-after-zoom.mp4). "전"은 `beta`의 `?gateb=combined`, "후"는 `?idle=natural`이다.

확대 정지: [머리 그림자](resume-evidence/hair-ghost.png) · [손목](resume-evidence/wrist.png) · [옷깃](resume-evidence/collar.png) · [자세 모음](resume-evidence/natural-poses.jpg) · [모바일 에뮬레이션](resume-evidence/mobile-emulation.png)

## 검증

[`scripts/b02_resume/check.py`](../../scripts/b02_resume/check.py) · [원자료](resume-evidence/qa.json)

- Production 빌드·타입 검사 통과. 15개 모드 × Desktop/모바일 에뮬레이션에서 콘솔 오류 0, 가로 넘침 0. Inspector 오류 0.
- 배경·테이블 격리 렌더는 시각이 달라도 변화 0px.
- 호흡·헤어 0에서 23.8/24/48/72초가 시작 프레임과 픽셀 일치.
- 얼굴·눈·입 레이어의 y<585 영역은 `beta`와 변화 0px(표본 3시각).
- 정지 합성 대 마스터 평균 오차(기본 Idle): 5.258 → 5.294/255. 사실상 같다.
- Play/Pause와 두 슬라이더 동작.
- 성능(녹화 OFF, 8초 × 2회): 기준·후보 모두 60.0 FPS, P95 16.7–16.8ms(디스플레이 주사율 상한). 텍스처 11개 / 20.87 MiB로 증가 없음.

## 남은 한계

- 옷깃 경계에 8배 확대에서만 보이는 옅은 선이 있다.
- 머리 오른쪽 창틀에 드러나는 배경에 수 px의 어두운 점 하나가 있다.
- 복원 배경의 캐릭터 안쪽은 생성 플레이트 기반이라 원화와 세부가 다를 수 있다(움직임으로 드러나는 좁은 띠만 보인다).
- 파생 파츠는 RGBA PNG라 팔레트 원본보다 파일이 크다(GPU 메모리는 동일).
- 물리 모바일 **NOT RUN**. 내장 M6 GPU 외의 하드웨어 **NOT RUN**.

## 필요한 추가 원화 (기존 BLOCKED/DEFERRED 유지)

| 항목 | 필요한 파츠 |
| --- | --- |
| Head Nod — BLOCKED | 숙임/젖힘 각도의 얼굴·턱·앞머리, 턱에 가려진 목 |
| 손가락 큰 개폐 — BLOCKED | 맞닿은 두 손가락과 접힌 손가락의 가려진 마디·손톱을 분리한 손 파츠 |
| 소매 후행 — DEFERRED | 커프 천 단독 파츠와 그 아래 손목 피부 |

## 롤백

`beta@55abc37`이 그대로 있다. 분기를 병합하지 않으면 영향이 없다.
