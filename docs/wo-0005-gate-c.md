# WO-0005C — Final Idle Validation & Expressive Motion Trial

기준 `697030a4552014f15fc5c54ff781f8991de1135f`, 작업 브랜치 `beta`. 기존 손·전완 실험을 체크포인트 `09282d3`에 보존했다. 승인 B 마스터·기존 레이어 manifest·기본 Idle 동작은 Gate B 기준을 사용한다. [Gate B 보고서](wo-0005-gate-b.md) · [기존 손·전완 실험](raised-arm-poc.md)

## Gate B 대비 변경

- 일반 주소는 기본 Idle이다. `?gesture=1`에서 기존 손·전완 반복 실험을, `?expressive=1`에서 일회성 연기를 실행한다.
- 장면 시간 3.2초부터 기존 눈 그림의 홍채 주변을 국소 이동한다. 3.7초부터 들고 있는 쪽 손과 전완을 커프에 고정한 채 최대 약 2° 움직이고, 4.05초부터 앞머리 끝이 뒤따른다. 약 6.45초에 추가 변위가 소멸한다. 자동 눈 깜빡임과 호흡·기본 헤어 흔들림은 이어진다.
- 시선은 열린 눈에만 적용했다. 손가락에 별도 변형을 부여하지 않았으며 바에 닿은 손과 소품은 고정 영역으로 유지했다. 기존 PNG의 노출 영역과 정합을 유지하면서 작은 연기를 비교하기 위한 시험이다. [연기 단계 확대](wo-0005-evidence/gate-c/expressive-cues.png)

## 기본 Idle 및 영상 QA

실제 WebGL2 기본 강도 녹화 **32.63초**, 최대 강도 녹화 **32.72초**, 연기 실험 녹화 **11.87초**. 완전한 자동 블링크는 각각 9회, 9회, 3회였다. 세 녹화에서 콘솔 오류와 컨텍스트 손실은 0이었다. FFmpeg로 변환하고 실제 디코딩 프레임 수를 확인했다. [영상 검증 JSON](wo-0005-evidence/gate-c/video-probe.json)

기본·최대에서 얼굴과 목, 어깨와 머리카락, 들고 있는 손의 커프 및 테이블에 얹은 손을 확대 비교했다. 승인 원화 특성과 Gate B의 정지·동작 경계를 기준으로 비교했다. 확대 프레임에서 새 접합부 단절이나 손·바 접촉 이상은 관찰되지 않았다. 손짓과 시선 이동은 작은 동작으로 유지했으며 체감 강도에 대한 최종 판단은 PO 검토 대상이다. [파츠 경계 확대](wo-0005-evidence/gate-c/part-boundaries.png)

Gate B 빌드와 현재 기본 Idle의 동일 시각 정지 RGBA를 비교했다. 기본 및 최대 강도의 총 8개 비교에서 차이 픽셀은 0이었다. 배경 및 테이블 격리 렌더도 4개 시각에서 두 모드 모두 차이 0이었다. 연기의 경우 레이어 격리 결과 3.50초에는 눈만, 3.95초에는 눈·손, 4.35초에는 눈·손·앞머리가 달라졌고 7.20초에는 세 레이어가 중립 상태의 픽셀과 일치했다.

[기본 강도 영상](wo-0005-evidence/gate-c/idle-default.mp4) · [기본/최대 비교 영상](wo-0005-evidence/gate-c/intensity-comparison.mp4) · [연기 실험 영상](wo-0005-evidence/gate-c/expressive.mp4) · [녹화 QA JSON](wo-0005-evidence/gate-c/recordings.json) · [픽셀 QA JSON](wo-0005-evidence/gate-c/pixel-qa.json)

## 성능 — 녹화 OFF

| 조건 | 평균 FPS | P95 프레임 시간 | 목표 |
| --- | ---: | ---: | --- |
| Desktop | 46.72 | 34.30ms | 60 FPS 미달 |
| Mobile 에뮬레이션 | 34.36 | 42.11ms | 30 FPS 이상 달성 |
| 물리 모바일 | — | — | NOT RUN |

Chromium 156.0.8078.79 기본 실행에서 ANGLE/SwiftShader를 확인했고 `/dev/dri`는 없었다. 실제 GPU 하드웨어 가속은 이 Cloud 환경에서 활성화되지 않았다. Desktop과 Mobile 에뮬레이션 수치는 소프트웨어 렌더링 결과다.

별도 Chromium 프로세스에서 Canvas 영상 캡처나 스크린샷 없이 각 프로필의 draw 호출 사이 간격을 수집했다. Desktop은 1440×900/DPR 1, Mobile 에뮬레이션은 390×844/DPR 2다. 실제 GPU 한계나 애플리케이션 병목을 분리할 하드웨어 데이터가 없어 렌더러 최적화는 수행하지 않았다. [원시 프레임 간격 JSON](wo-0005-evidence/gate-c/performance.json)

## 재현

`npm run build` 후 빌드 산출물을 제공한다. `scripts/wo3/check_gate_c.py`의 `performance`와 `record`를 순차 실행하고, `scripts/wo3/inspect_gate_c.py`에 현재 빌드 URL과 Gate B 빌드 URL을 전달해 픽셀 비교와 확대 자료를 생성한다. 기존 `?gesture=1`의 렌더 변화도 별도로 확인했다.

## 제출 상태

기본 Idle과 연기 실험은 별도 모드로 비교할 수 있다. 연기 채택과 Gate C 최종 모션 승인은 PO 결정 대기다. Desktop 하드웨어 성능과 물리 모바일은 후속 확인 대상이다.
