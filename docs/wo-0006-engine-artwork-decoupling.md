# WO-0006 REV.00 — Engine & Artwork Decoupling

기준 커밋 `71412192eccf87e7cc92e7eae5bd66c5a6c82027`. 작업 전 로컬·원격 `beta`가 일치했고 작업 트리는 깨끗했다. 기준 Production 빌드를 별도로 복사하여 회귀 비교용으로 제공했다. Gate C의 기본·최대 Idle 및 Expressive 영상은 승인 기준 증적으로 재사용했다. [Gate C 보고서](wo-0005-gate-c.md) · [기준 원화 해시](wo-0006-evidence/baseline-artwork.sha256)

## 구조 변경 전후

| 변경 전 | 변경 후 |
| --- | --- |
| Renderer가 특정 manifest를 직접 읽고 모드 쿼리, 레이어 이름, 눈·팔 좌표를 해석 | 앱이 패키지 루트와 모드를 선택하고 `Artwork`을 엔진에 전달 |
| Idle 스케줄러가 DOM용 `main.ts`와 같은 모듈에 있음 | `src/engine/blink.ts`가 기존 시간·상태 알고리즘을 실행하고 `main.ts`가 UI와 QA 훅을 연결 |
| Inspector는 별도 fetch와 고정 분해 슬롯을 사용 | 같은 패키지 로더로 텍스처를 검증하고 manifest의 레이어·슬롯을 사용 |
| 승인 파츠는 하나의 manifest에 있음 | 같은 manifest에 리그·기능 정보 추가. 배경과 테이블은 같은 패키지의 변위 0 레이어 |

## 캐릭터 종속 데이터 감사

| 기존 위치 | 이관 또는 유지 |
| --- | --- |
| `renderer.ts`의 가슴·목 호흡 범위, 리프트, 헤어 감쇠 거리 및 레이어별 시드 | `rig.breath`·`rig.hair`, 레이어 `phase`와 `faceAnchor` |
| `renderer.ts`에 있던 홍채 좌표, 손·전완 컷아웃 경로, 커프와 앞머리 감쇠 좌표 | `rig.gesture`·`rig.expressive`. 기존 선택적 연기 모드와 비활성 기본값 유지 |
| 셰이더의 가우시안과 파동 형태, 메시 분할 알고리즘, WebGL2 알파 합성 | 엔진에서 보존. 캐릭터의 고정 수치는 패키지를 바탕으로 셰이더를 링크하기 전에 전달하고 재생 중 변화하는 값은 uniform으로 전달 |
| `main.ts`의 눈 상태 예약, 간격·지속시간, 마우스·키보드·슬라이더 | 예약은 엔진, 간격은 `rig.blink`, UI와 모드 선택은 앱 |
| `inspector.ts`의 파츠 정합 좌표 및 분해 슬롯 | `inspector` 및 기존 레이어 rect, 레퍼런스 경로로 이관. 기존 버튼과 검수 화면 유지 |
| 기존 `manifest.json`, Stage 1/2 생성기, 검수 스크립트 | 승인 패키지의 manifest와 PNG 경로 유지. 생성기는 패키지 필드를 보존하며, 회귀 스크립트는 이 패키지의 검수 도구로 유지 |

[`src/engine/` 검색 증적](wo-0006-evidence/engine-audit.txt)

## Artwork Package v1 계약

단일 정본은 [public/parts/manifest.json](../public/parts/manifest.json)이다. [타입과 런타임 검증](../src/engine/artwork.ts)이 같은 계약을 사용한다. 기본 패키지 루트는 Vite 앱의 base URL이다. 외부 루트에도 같은 구조로 `parts/manifest.json`과 manifest가 참조하는 상대 경로의 파일을 둔다. HTTPS 교차 출처 루트는 manifest와 이미지 응답에 CORS를 설정해야 한다.

| 필드 | 형식 및 역할 |
| --- | --- |
| `schemaVersion`, `characterId`, `capabilities` | 버전 1, 비어 있지 않은 문자열 ID, 실제 리그에 대응하는 기능 목록 |
| `stage`, `crownY`, `pivots` | 스테이지 가로·세로, 헤어 앵커, 이름이 있는 스테이지 좌표 |
| `layers[]` | 고유 이름, 상대 `src`, 정수 `rect: [x,y,w,h]`, `z`, 기존 Inspector용 `sway`, 엔진용 `phase`·`faceAnchor`·`motion: {breath,hair}`, 선택적 상태 매핑 |
| `eyeStates` | 해당 레이어의 `open/half/closed` 파일 매핑과 일치 |
| `rig` | 필수 `breath/hair/blink`; 선택 `gesture` 및 `expressive`. 시선·팔·앞머리 타이밍 배열은 `[변위, 시작, 상승, 유지, 복귀]` |
| `reference`, `inspector` | 상대 참조 이미지, 분해 모드 보드 치수와 레이어별 슬롯 |

검증기는 스키마 버전, 유한 수치 및 레이어 사각형, 지원 기능과 참조 관계, 상대 경로, PNG 디코딩과 크기를 검사한다. 승인 패키지는 읽기 전용으로 사용한다. 패키지 오류는 초기화 전에 화면에 표시한다.

로컬 검수 주소 예시는 `/?package=/qa-copy/`, `/?expressive=1&package=/qa-copy/`, `/inspector.html?package=/qa-copy/`다. 기존 `?gesture=1` 진입도 유지한다. 복제 패키지는 검증 중 빌드 출력 `dist/`에만 만들고 하네스 종료 시 삭제한다.

## 회귀 및 로더 검증

- Production 빌드 PASS. 승인 PNG 및 기타 원화 파일 31개 SHA-256 전부 일치.
- 동일 Chromium에서 고정 시각·눈 상태·강도로 Desktop과 Mobile 에뮬레이션을 비교했다. 기본, 최대, Gesture, Expressive의 총 **108쌍에서 변화 픽셀 0**. 격리한 정적 레이어 4개 시각에서도 변화 0.
- 자동 깜빡임을 실시간으로 별도 확인했다. `OPEN → HALF → CLOSED → HALF → OPEN`. Inspector의 눈 전환·분해·파츠·참조·합성 확인.
- 복제 패키지 Expressive의 4개 시각에서 변화 0. 별도 복제본의 `rig.breath.headLift`만 바꾸자 101,657픽셀이 달라졌다. 동일 아트워크의 경로·메타데이터 교체 시험이다.
- Stage 2는 폐기 가능한 복사본에서 3회 연속 동일 출력과 부분 실패 복구를 확인했다. 원본 체크아웃의 PNG와 manifest를 건드리지 않았다.
- 잘못된 버전, 스테이지 밖 사각형, 누락 이미지, 이미지 치수 불일치를 각각 명시적 오류로 표시했다. 정상 패키지에 영향을 주지 않았다.

[픽셀 비교 이미지](wo-0006-evidence/pixel-comparison.png) · [회귀·복제 패키지 및 오류 결과](wo-0006-evidence/qa.json)

| 검수 항목 | 결과 |
| --- | --- |
| G01–G02 빌드·원화 | PASS · Production Build, SHA-256 31/31 |
| G03–G04 기본·최대 | PASS · 고정 시각과 상태에서 픽셀 동일 |
| G05 깜빡임 | PASS · 양방향 HALF |
| G06 정적 파츠 | PASS · 배경과 바 테이블 변화 0 |
| G07 실험 모드 | PASS · Gesture, Expressive 기준 렌더 일치 |
| G08 엔진 감사 | PASS · 캐릭터명, PNG 이름, 이관 좌표 검색 0건 |
| G09–G10 로더 | PASS · 복제, 메타데이터 반영, 오류 차단 |
| G11 Inspector | PASS · 기존 검수 화면 및 눈 상태 전환 |
| G12 Desktop/Mobile 에뮬레이션 | PASS · 동일 브라우저 비교 완료 |
| G13 성능 | FAIL · 아래 실측 표의 지정 허용 범위 초과 |

## 녹화 OFF 성능

| 프로필 | 평균 FPS 기준 → 현재 | P95 ms 기준 → 현재 | 첫 렌더 ms 기준 → 현재 | 판정 |
| --- | ---: | ---: | ---: | --- |
| Desktop | 31.94 → 31.25 (-2.18%) | 50.10 → 50.10 (-0.00%) | 398.5 → 239.8 | PASS |
| Mobile 에뮬레이션 | 28.75 → 31.13 (+8.26%) | 66.60 → 50.10 (-24.77%) | 362.9 → 213.7 | FAIL |

같은 Chromium/ANGLE SwiftShader에서 기준과 현재 빌드를 8초씩 프로필별 3회 교대로 실행했다. 표는 각 지표의 3회 중앙값이다. 텍스처는 모두 11개, RGBA8과 mipmap 예상 메모리는 21,880,352바이트(20.87 MiB)로 증가량 0이다. 로딩 시간은 각 로컬 서버의 첫 렌더까지이며 성능 통과 기준에는 포함하지 않았다.

초기 검증에서 고정 셰이더 수치까지 uniform으로 전달한 빌드는 ±5% 범위를 벗어났다. 최종 빌드는 검증된 패키지의 고정 수치로 기존 셰이더를 링크해 컴파일러의 상수 계산을 유지한다. 픽셀 회귀 검사를 최종 빌드에서 다시 실행했다. Mobile 에뮬레이션의 FPS 상승과 P95 감소가 양방향 ±5% 허용 범위를 넘어서 G13 종합 판정은 FAIL이다. 실제 하드웨어 성능은 별도 측정이 필요하다. [최종 성능 원자료](wo-0006-evidence/performance.json) · [초기 측정](wo-0006-evidence/performance-uniforms.json)

재현하려면 기준 Production 빌드를 별도 로컬 포트에 열고, 현재 빌드는 `npm run build` 후 다른 포트에 제공한다. `python3 scripts/wo3/check_wo6.py <baseline-url> <current-url>`로 회귀를, 같은 명령에 `--performance`를 붙여 녹화 OFF 성능을 측정한다. URL에는 끝 슬래시가 필요하며, 현재 빌드의 로컬 `dist/`를 제공해야 테스트용 경로를 사용할 수 있다.

실제 하드웨어 GPU 및 물리 모바일은 NOT RUN. 소프트웨어 측정으로 하드웨어 성능을 추정하지 않았다.
