# WO-0005 REV.01 — Gate B

로컬 작업 브랜치 `beta`. 기준 커밋 `1d444524b8028eea09d3f14395733611302fcbd1`. Gate A 보고서·ADR·증거 체크포인트 `6a919d9`. 승인 B 마스터와 기존 WebGL2 메시·텍스처 경로를 사용했다. [Gate A 보고서](wo-0005-gate-a.md) · [Gate A 원본 측정](wo-0005-evidence/gate-a/baseline.json)

## FIX-01 — 자동 깜빡임

열고 닫는 두 HALF 구간에 각각 체류 시간을 부여한다. 라이브 루프는 다음 상태를 최대 한 개 적용한 뒤 그린다. 늦은 프레임이 있으면 남은 예약을 같은 만큼 미뤄 복귀 HALF를 건너뛰지 않는다. 두 눈은 같은 텍스처의 동일 프레임에 들어 있다. 일시정지 중에는 눈 상태와 장면 시간이 함께 정지한다. 기존 QA API의 `setBlink`에서 체류 강도와 주기 배율을 조정할 수 있다. 강도 0은 자동 깜빡임을 끈다. [실제 자동 재생 얼굴 프레임](wo-0005-evidence/gate-b/automatic-blink.png)

```mermaid
flowchart LR
  Open0["OPEN"] --> HalfIn["HALF · 닫힘"]
  HalfIn -->|"기본 60 ms"| Closed["CLOSED"]
  Closed -->|"기본 75 ms"| HalfOut["HALF · 열림"]
  HalfOut -->|"기본 55 ms"| Open1["OPEN"]
```

## FIX-02 — 레이어 변위와 픽셀 비교

```mermaid
flowchart TD
  Manifest["Manifest · 레이어별 호흡 및 헤어 가중치"] --> Static["배경과 바 테이블 · 변위 0"]
  Manifest --> Body["몸 · 국소 흉곽 호흡"]
  Manifest --> Face["민얼굴·눈·입 · 같은 수직 이동"]
  Manifest --> Hair["헤어 · 호흡 + 뿌리 고정 sway"]
  Static --> Draw["동일 카메라 · 기존 z 순서로 WebGL2 합성"]
  Body --> Draw
  Face --> Draw
  Hair --> Draw
```

호흡 제곱은 GLSL의 음수 밑 `pow` 대신 곱셈으로 계산한다. 헤어 가중치는 한 번 적용하며, 기존 파츠별 값에서 최대 0.55로 제한했다. Inspector의 2D 오프셋은 겹침 점검용으로 표시하고 수치 검증은 WebGL2 framebuffer에서 수행했다.

동일 카메라·렌더 설정·시각에 호흡과 헤어 강도를 각각 0과 1로 렌더했다. 캐릭터 알파 덮임 합집합 전체를 보수적으로 제외해 노출 고정 영역을 계산했다. 격리한 정적 레이어와 전체 합성을 별도로 검사했다. 아래 열지도에서 청록은 노출 고정 영역, 주황은 캐릭터·가림 영역 내 변화다. 고정 영역의 변화가 있다면 적색으로 표시된다. [픽셀 차이 열지도](wo-0005-evidence/gate-b/static-region-difference.png)

| 장면 시각 | 노출 고정 픽셀 | 노출 고정 변화 | 격리 정적 변화 | 캐릭터 변화 | 캐릭터 알파 경계 이동 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1.15s | 205,332 | 0 | 0 | 152,125 | 2,764 |
| 3.45s | 206,340 | 0 | 0 | 150,372 | 2,650 |
| 6.10s | 205,368 | 0 | 0 | 151,807 | 2,712 |

Gate A에서는 호흡만 바꾼 격리 렌더에서 배경 348,710픽셀, 바 테이블 18,786픽셀이 달라졌다.

## FIX-03 — Stage 2 재현성

기존 눈과 입 출력을 Base에서 모두 제외한다. Stage 2의 PNG 4개는 파일 내용으로 주소가 결정되는 세대 디렉터리에 저장한다. 각 레이어의 PNG를 검사하고 완성된 세대를 검증한 후 manifest를 원자적으로 교체한다. 기존 승인 입력과 이전 세대 파일은 계속 접근할 수 있다. PNG 파일 바이트와 디코딩한 RGBA 픽셀의 SHA-256을 각각 기록한다. Manifest에는 원화·복원 플레이트·Base 파츠의 출처 및 해시, 생성 코드 SHA-256, 실행 설정과 라이브러리 버전을 포함했다. [Asset Hash Manifest](../public/parts/manifest.json)

| 연속 실행 | Manifest SHA-256 | PNG byte / RGBA SHA-256 | 치수 / 알파 / 위치 |
| --- | --- | --- | --- |
| [1회](wo-0005-evidence/gate-b/stage2-run-1.txt) | `4907abc83534…` | 11/11 일치 | PASS |
| [2회](wo-0005-evidence/gate-b/stage2-run-2.txt) | `4907abc83534…` | 11/11 일치 | PASS |
| [3회](wo-0005-evidence/gate-b/stage2-run-3.txt) | `4907abc83534…` | 11/11 일치 | PASS |

부분 실패 시험에서는 임시 복사본에 불완전한 세대 후보를 두어 발행 직전 검증을 실패시켰다. 기존 manifest 및 참조 파일이 보존됐고, 불완전한 후보를 제거한 뒤 재시도한 manifest와 PNG 해시는 정상 실행과 일치했다. [Stage 2 QA JSON](wo-0005-evidence/gate-b/stage2-qa.json)

## FIX-04 — 원화 및 시각 검수

승인 마스터의 SHA-256은 `29f0e70e5887eaa9581828463689b64ad1ca9e4dec01a7e79d3aff45b0108a6b`이다. Gate A→B 정지 합성에서 달라진 픽셀은 18개로 모두 눈·입 사각형 안이다. 승인 마스터와의 전체 평균 채널 오차는 Gate A와 Gate B 모두 3.9165/255이다. 실제 자동 블링크 프레임에서 두 눈의 동시 전환이 보이고 입 위치는 유지됐다. 대표 영상 프레임에서 눈·입 중복이나 모발 아래 빈 공간은 관찰되지 않았다.

정지 합성의 원화·Gate A·Gate B 비교에는 동일한 원본 픽셀 크기와 z 순서를 사용했다. face strip, 합성 시트와 실제 영상에서 얼굴 형태, 눈·입 정렬, 머리·색상, 의상·손·소품, 겹침과 빈 공간을 확인했다. 미세한 알파 경계와 모션의 최종 미술 평가는 PO 검토 대상이다. [승인 원화·Before/After 비교](wo-0005-evidence/gate-b/artwork-comparison.png) · [정지 얼굴 3상태](wo-0005-evidence/gate-b/face-states.png)

## 런타임 및 성능

| 지표 | Desktop 1440×900 / DPR 1 | Mobile 에뮬레이션 390×844 / DPR 2 |
| --- | ---: | ---: |
| 연속 재생 | 32.01s | 32.01s |
| 완전한 자동 블링크 | 9회 | 9회 |
| 평균 FPS | 24.06 | 36.41 |
| P95 프레임 간격 | 73.36ms | 51.80ms |
| 60 Hz 대비 추정 드롭 | 1,214 | 701 |
| 텍스처 수 / 예상 점유 | 11개 / 20.87 MiB | 11개 / 20.87 MiB |
| 처음 렌더까지 | 1472ms | 343ms |
| 콘솔 오류 / 컨텍스트 손실 | 0 / 0 | 0 / 0 |

Chromium 156.0.8078.79, ANGLE/SwiftShader. 실제 WebGL2 캔버스 녹화는 32.00초이며 디코딩된 프레임은 771개다. Desktop 녹화 조건에서 60 FPS 목표 미달. Mobile 30 FPS 기준은 에뮬레이션에서 달성했고 물리 기기는 NOT RUN이다.

프레임 간격은 실제 브라우저 draw 콜백 사이의 시간을 사용했다. 드롭 수는 각 간격을 60 Hz 기준 refresh slot에 반올림해서 추정했다. GPU 메모리는 RGBA8의 전체 mipmap 합계로, 드라이버 및 framebuffer 오버헤드는 포함하지 않는다. 로딩 시간은 탐색 시작부터 첫 렌더까지다. Desktop은 실시간 WebM 캡처·인코딩과 함께 측정했다. Mobile 에뮬레이션은 동일 Cloud 머신의 SwiftShader를 사용했다.

[실제 WebGL2 영상](wo-0005-evidence/gate-b/runtime.mp4) · [대표 프레임 시트](wo-0005-evidence/gate-b/runtime-contact-sheet.png) · [프레임 시간 차트](wo-0005-evidence/gate-b/frame-times.png) · [Desktop](wo-0005-evidence/gate-b/desktop.png) · [Mobile 에뮬레이션](wo-0005-evidence/gate-b/mobile-emulation.png) · [런타임 QA JSON](wo-0005-evidence/gate-b/runtime-qa.json)

## Gate B 판정

| 기준 | 결과 |
| --- | --- |
| G01 승인 B 원화 보존 | PASS. 소스 마스터와 공개 B 참조 이미지의 SHA-256이 기준 커밋과 일치했다. |
| G02 WebGL2 유지 | PASS. 기존 WebGL2 renderer로 앱을 그렸다. |
| G03 양방향 HALF | PASS. Desktop 및 Mobile 에뮬레이션의 실제 draw 상태를 기록했다. |
| G04 고정 레이어 | PASS. 3개 시각에서 노출 고정 영역과 격리 장면 픽셀 변화 0. |
| G05 Stage 2 반복 정합 | PASS. 3회 연속 실행 및 부분 실패 복구 검증. |
| G06 Manifest / PNG 해시 | PASS. 참조 PNG 11개와 좌표·치수·알파·바이트/RGBA 해시 검증. |
| G07 연속 Idle | PASS. 두 프로필에서 30초 이상 자동 재생했다. |
| G08 Pause/Resume·강도 조절 | PASS. CLOSED에서 일시정지하고 같은 상태에서 재개했다. 호흡·헤어 100%, 블링크 조정 및 비활성화를 확인했다. |
| G09 TypeScript / Production | PASS. `npm run build` 완료 후 빌드 산출물로 브라우저 검사. |
| G10 Desktop / Mobile Emulation | PASS. 두 창 크기에서 실행·측정 완료. 물리 Mobile은 NOT RUN. |
| G11 실제 영상·시각 QA | PASS. 브라우저 canvas를 실시간 녹화하고 MP4 디코딩 및 대표 프레임 시트 생성. |
| G12 승인 캐릭터 일관성 | 기술·시각 비교 PASS. 정지 합성에서 눈·입 사각형 밖 픽셀이 기준 합성과 동일했다. 최종 미술 승인 대기. |

## 재현

Cloud Chromium, Python Playwright, Pillow, NumPy, OpenCV, Matplotlib, FFmpeg를 사용했다. 저장소 루트에서 다음을 실행한다.

```bash
PYTHONPATH="$PWD/work/python" python3 scripts/wo3/check_stage2.py
npm run build
npm run preview -- --host 127.0.0.1 --port 5293 --strictPort
```

다른 셸에서 실제 렌더를 검사하고 녹화 원본을 MP4로 변환한다.

```bash
python3 scripts/wo3/check_gate_b.py http://127.0.0.1:5293/
evidence=docs/wo-0005-evidence/gate-b
ffmpeg -i "$evidence/runtime.webm" -an -c:v libx264 -crf 18 -pix_fmt yuv420p \
  -fps_mode vfr -movflags +faststart "$evidence/runtime.mp4"
python3 scripts/wo3/make_gate_b_figures.py
```
