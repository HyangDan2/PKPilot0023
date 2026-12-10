# WO-B02-0001 REV.01 — Articulation Correction & Artwork Attachment

기준 `9e53dd60b4ea5abf6c1a930ac45abd1f82a1f374`은 **REJECT**로 보존한다. B0.1 승인 동결점은 `e6250fd8caf5d9bdb43220900f9656ad41febdfb`다. 작업 전 로컬·원격 `beta`가 REJECT 기준과 일치했으며 작업 트리는 깨끗했다. [REV.00 영상·QA](wo-b02-0001-report.md) · [작업 전 원화·패키지 해시](rev01-evidence/preflight.sha256)

## 원인과 부착 관계

| 조사 결과 | REV.01 교정 |
| --- | --- |
| 기존 Nod는 머리 전체의 Y축을 최대 4.5% 압축했다. | 압축 항과 Nod 타이밍을 제거했다. 한 장의 원화에서 자연스러운 전후 회전에 필요한 가려진 형태를 확보하지 못해 Nod는 **BLOCKED**다. |
| Head PNG에는 얼굴과 함께 목 헤드폰 일부가 들어 있고, Body와 옆머리에도 동일 장식의 경계 픽셀이 있다. | 얼굴·눈·입·두상·머리 장식은 목 피벗 기준 회전을 공유한다. 턱 아래는 목으로 부드럽게 연결하고, 기존 헤드폰의 두 컵 영역은 모든 교차 레이어에서 같은 위치의 감쇠 마스크를 사용한다. 목걸이는 몸통에 남겼다. |
| 귀·머리 장식·머리카락 뿌리는 기존 머리와 헤어에 이미 그려져 있다. | 루트와 머리 장식은 머리 회전에 연동한다. 기존 Idle Hair Sway와 아래쪽 감쇠를 유지한다. 해당 파츠 PNG 재분리는 생략했다. |
| 팔을 제거한 격리 렌더에도 손 뒤에 보이던 어두운 실루엣이 **정적 Background PNG**에 있었다. Body에는 실제 손·전완·커프가 있었고, 배경 실루엣의 픽셀 소유 레이어를 확인했다. | 팔·동시 검수 모드에 한해 기존 생성 배경 플레이트에서 팔이 지나가는 영역을 합성한다. 팔꿈치와 손목에는 각도 가중 회전을 차례로 적용하고, 손바닥과 손가락이 포함된 원화 영역을 함께 회전한다. |

[기존 파츠 격리](rev01-evidence/ownership-before.png) · [실렌더 부착점 표시](rev01-evidence/attachment-points.png). 표시 이미지의 청록 점은 머리 특징점, 주황 점은 목 액세서리, 흰 십자는 목 피벗이다.

## 국소 아트워크

스테이지 ROI는 `[823,760,1060,1020]`이고, 그 안의 팔 이동 다각형과 경계 페더만 사용한다. 등록된 `assets/wo-0003/gen/background.png`의 실제 배경 RGB를 복원 재료로 썼다. ROI 내부 29,656 픽셀을 교정했고 ROI 밖 변경은 0이었다. 원래 Background, 승인 B 마스터, Body, HF01 눈·헤어 PNG는 보존했다. 새 PNG는 팔·동시 모드에서 기존 Background 자리에 한 장을 대체하며 전체 프레임에서 정적으로 유지된다. 기본 Idle과 Head는 승인 Background를 사용한다.

[생성 스크립트](../../scripts/wo3/repair_b02_background.py) · [ROI와 원본·플레이트·출력 해시](rev01-evidence/arm-repair.json) · [팔 실루엣 전후 확대 영상](rev01-evidence/arm-zoom.mp4)

## 후보와 검증

| 고개 후보 | 주요 얼굴 특징점 거리 최대 변화 | 폭 / 높이 최대 변화 | 판정 |
| --- | ---: | ---: | --- |
| ±4° | 1.369% | 0.269% / 0.221% | 검토 후보 · ±2% 이내 |
| ±6° | 2.016% | 0.394% / 0.352% | 비교 전용 · 일부 표본 ±2% 초과 |
| ±8° | 2.680% | 0.714% / 0.484% | 비교 전용 · 일부 표본 ±2% 초과 |

얼굴 수치는 고정 OPEN, 호흡·헤어 0, 동일 카메라에서 실제 WebGL2 특징점을 추적한 뒤 목 피벗의 회전 성분을 제거해 계산했다. 눈 중심 간 거리, 눈·코·입, 턱·귀 및 얼굴 폭·높이 대용 지표를 검사했다. ±4°에서 두상 장식의 예측 위치 대비 잔차 최대 0.08px, 머리 뿌리 최대 0.35px, 목 헤드폰 최대 0.23px(화면 기준)였다. 얼굴 압축 수식은 제거했으며 위 수치는 렌더 이미지 특징점 오차를 포함한다.

팔 1×·1.5×·2×를 비교하고 **1.5×**를 검토 기본으로 설정했다. 두 포즈 사이 손 특징점 이동 중앙값은 **13.55px**(원화 26.37px)였고, 손바닥 특징점의 유사변환 추정 배율은 1.0049였다(일치점 19개). 2×는 최대 범위 비교용으로 남겼다. 3×는 재시험하지 않았다. [고개 후보](rev01-evidence/rev01-head-range.png) · [팔 후보](rev01-evidence/rev01-arm-range.png) · [팔·배경 격리 전후](rev01-evidence/arm-occlusion.png) · [손 형상 측정](rev01-evidence/arm-geometry.json)

- **회귀** — Production 빌드 PASS. B0.1 복귀, Profile C, 기존 Gesture·Expressive의 총 12쌍 픽셀 차이 0. 승인 원본 PNG와 머리·눈·몸통 파츠는 이전 해시와 일치했다.
- **정적 영역·복귀** — 세 검수 모드의 기본·최대 표본에서 배경·테이블 격리 및 테이블 위 반대쪽 손 픽셀 변화 0. 중립 포즈 복귀 시 각 모드 시작 포즈와 동일했다. 팔·동시 모드의 복원 배경으로 기본 C와 3,097픽셀 차이가 있었고, 비교 ROI 밖 차이 0이었다.
- **깜빡임·플랫폼** — 좌우 자세의 OPEN/HALF/CLOSED 캡처에서 HF01 가닥을 검수했다. Desktop과 Mobile 에뮬레이션에서 독립·동시 모드 로드를 확인했다. [블링크 확대](rev01-evidence/blink-attachment.png) · [회귀·얼굴 측정 JSON](rev01-evidence/qa.json)

### 실제 WebGL2 영상

모든 녹화는 같은 카메라와 강도 74%로 맞췄다. 비교 영상의 왼쪽은 REJECT, 오른쪽은 REV.01이다. B0.1 프리뷰의 실제 기본 슬라이더는 50%로 유지된다.

| 모드 | 영상 |
| --- | --- |
| B0.1 기준 | [기준 정상 속도](rev01-evidence/b01.mp4) |
| REJECT ↔ Head Tilt | [정상 속도](rev01-evidence/head-before-after.mp4) · [확대](rev01-evidence/head-zoom.mp4) |
| REJECT ↔ Arm & Wrist | [정상 속도](rev01-evidence/arm-before-after.mp4) · [확대](rev01-evidence/arm-zoom.mp4) |
| Head + Arm | [정상 속도](rev01-evidence/both.mp4) · [확대](rev01-evidence/both-zoom.mp4) |

Head, Arm, 동시 영상에서 실제 양방향 HALF를 포함한 블링크가 각각 3회, 3회, 3회 렌더됐다. [녹화 기록](rev01-evidence/recordings.json)

## 녹화 OFF 성능

| 모드 | 평균 FPS | P95 프레임 시간 | 텍스처 / 예상 RGBA8 mip 메모리 |
| --- | ---: | ---: | ---: |
| rejected_profile_c | 31.05 | 58.30 ms | 11 / 20.87 MiB |
| profile_c | 33.24 | 50.00 ms | 11 / 20.87 MiB |
| head | 32.15 | 50.04 ms | 11 / 20.87 MiB |
| arm | 33.20 | 50.00 ms | 11 / 20.87 MiB |
| both | 30.69 | 58.35 ms | 11 / 20.87 MiB |

동일 Desktop 1440×900의 Chromium/SwiftShader에서 녹화 OFF로 각 모드를 5초씩 두 번, 두 번째는 순서를 뒤집어 실행했다. 표는 중앙값이다. Profile C 기준과 비교해 FPS +7.05%, P95 시간 -14.24%였다. FPS 하락과 P95 증가를 저하 방향으로 기록했다. 동시 모드는 REV.01 기본 Idle보다 FPS가 낮고 P95가 높았다. 두 관절의 동시 검수를 위한 모드에서 관찰한 부하이며, 실제 GPU로 일반화할 수 없는 짧은 소프트웨어 측정이다. [성능 원자료](rev01-evidence/performance.json)


## UAT 주소 및 보류

- 기본 Profile C `/`, B0.1 복귀 `/?idle=b01`, Head Tilt `/?articulation=head`, Arm & Wrist `/?articulation=arm`, 동시 `/?articulation=both`.
- 실험은 새로고침 뒤 한 차례 실행된다. 동시 모드는 두 독립 시험을 같은 타임라인에 표시한다. 손가락·헤어 후행·Gate 3 행동 시퀀스는 **NOT RUN · HOLD**다.
- 하드웨어 GPU와 물리 모바일 **NOT RUN**. G18 최종 시각 판정은 PO 승인 대기다.
