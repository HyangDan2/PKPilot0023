# WO-0002B.1 — Part-first Artwork Pipeline Correction

- **워크오더**: PKPilot0023 — WO-0002B.1 (Gate B 교정)
- **브랜치**: `fix/wo-0002-art-direction` · **기준선**: `94f496f` (Gate B)
- **커밋 작성자**: `HD2 <chunxiang2022@gmail.com>`
- **범위**: 파츠 독립 생성 · 4화면 Part Inspector · QA 산출물. **Gate C(30초 영상·Idle 완성) 미착수**, PO 승인 전 Idle 엔진 개선·신규 기능 개발 없음.

---

## 0. 원칙 — Parts First, Composite Last

이번 단계의 모든 아트워크는 **파츠마다 따로 생성한 독립 원화**다. 승인 시안 B(`assets/wo-0002/concept/concept-dimensional-tavern-b.png`)는 **Design Reference 전용**이며, 그 픽셀에서 무엇도 잘라내지 않았다.

Gate B(`94f496f`)의 산출물은 이 파이프라인에서 **사용하지 않는다**. 그때의 `scripts/build_parts.py` 계열(라벨 파티션 · GrabCut · HSV/RGB 임계값 · 폴리곤 · 디퓨전 인페인팅)은 이력으로만 남아 있고, `public/parts/`의 PNG는 이번에 전부 새 생성본으로 교체했다.

| 금지 항목 | 이번 처리 |
| --- | --- |
| 완성 원화 영역별 크롭 · GrabCut · HSV/RGB 역분할 | 사용 안 함 (원화를 입력으로 받는 단계 자체가 없음) |
| 폴리곤 마스크 파츠화 | 사용 안 함 |
| OpenCV 인페인팅 · 최근접 픽셀 채움 | 사용 안 함 |
| 실체 없는 Backing Layer | 없음 — `hair_back`은 실제로 그려진 완전한 뒷머리 원화 |
| 업스케일을 신규 원화로 보고 | 없음 — 캔버스는 생성 해상도 그대로 **1122×1402** |
| 정지 합성 오차만으로 검증 | 정지 오차 대신 **파츠 단독 확인 + Occlusion Stress Test**로 검증 |
| (허용) 독립 생성 파츠의 단색 배경 제거 · 알파 경계 정리 | 크로마 키 · 플랫 스킨 플레이트 제거 · 디스필 · 1px 페더 |

---

## 1. 파츠 생성 (Provenance)

모두 `images` CLI(text-to-image, `--edit`/베이스 이미지 없음)로 **개별 생성**했다. 원본 생성 PNG는 `assets/wo-0002b1/raw/`, 최종 알파 PNG는 `public/parts/`에 함께 보존한다.

| 파츠 | 원본 생성 | 플레이트 | 최종 PNG | rect (1122×1402) | 프롬프트 요지 |
| --- | --- | --- | --- | --- | --- |
| `background` | `raw/background.png` | 없음(전면 원화) | `background.png` 1122×1402 | 0,0,1122,1402 | 빈 주점: 앰버 라운지·백라이트 병 선반·벨벳 체어·우측 통창(성운·고리 행성·유리 큐브), 사람·텍스트 없음 |
| `hair_back` | `raw/hair_back.png` | 크로마 그린 | 868×1475 | 241,42,640,1088 | **뒤에서 본** 더블번 2개 + 검은 발광 밴드 + 허리까지의 긴 웨이브, 피부·얼굴 없음 |
| `body` | `raw/body.png` | 크로마 그린 | 1007×1351 | 321,560,480,644 | 턱 아래~힙, 아이보리 롤업 셔츠 + 플럼 더블 베스트 + 목에 건 발광 헤드폰 + 링 펜던트, 양손 5지·손가락 관절 |
| `head` | `raw/head.png` | 크로마 그린 | 844×1127 | 441,262,240,320 | 이마·볼·턱·귀·두상 포함, 두피에 짧은 기본 모발층, 눈은 **부드러운 눈꺼풀(속눈썹·홍채 없음)** → Eyes 파츠와 이중 렌더 없음 |
| `eyes_open` | `raw/eyes_open.png` | 크로마 그린 + 플랫 스킨 | 480×300(정합) | 466,362,202,126 | 두 눈+눈썹만, 보랏빛 홍채·긴 속눈썹. 평평한 단색 피부 플레이트 위에 그려 생성 → 플레이트 제거 |
| `eyes_half` | `raw/eyes_half.png` | 동일 | 480×300(정합) | (동일 rect) | 반쯤 내린 눈꺼풀 |
| `eyes_closed` | `raw/eyes_closed.png` | 동일 | 480×300(정합) | (동일 rect) | 감은 눈꺼풀 + 눈꺼풀 라인 |
| `hair_side` | `raw/hair_side.png` | 크로마 그린 | 1251×1056 | 253,300,615,519 | 좌우 긴 옆머리 두 갈래, 얼굴·머리 없이 독립 |
| `hair_front` | `raw/hair_front.png` | 크로마 그린 | 1172×775 | 402,240,327,216 | 정수리 캡 + 이마 앞머리(얼굴 구멍을 가진 프런트 헤어 조각) |
| `foreground` | `raw/foreground.png` | 크로마 그린 | 1536×681 | 0,1080,1122,497 | 바 카운터 모서리·유리 촛대·제비꽃·엠블럼 코스터·위스키 잔·디캔터 |

- 눈 3상태는 처음 생성본이 눈 주위에 분홍 글로우 링을 그려 얼굴에 얹으면 링이 보였으므로 **플랫 스킨 플레이트로 재생성**했다(원본은 최종본으로 교체, 시도본은 저장소에 남기지 않음).
- 얼굴 정체성(보랏빛 홍채·더블번·헤드폰 밴드·링 펜던트)은 텍스트 프롬프트로만 지정했고, 어떤 파츠도 다른 파츠나 완성 원화를 베이스로 편집하지 않았다.

### 파츠별 배치 (합성 rect)

`public/parts/layout.json` → `public/parts/manifest.json`. z 순서:
`background(0) → hair_back(1) → body(2) → head(3) → eyes(4) → hair_side(5) → hair_front(6) → foreground(7)`.

- 캔버스는 생성 해상도와 같은 **1122×1402**(업스케일 없음).
- head는 240×320, eyes는 head의 눈 앵커에 맞춰 D(눈 간격) 105px로 배치.
- 눈 3상태는 공통 텍스처 캔버스(480×300, D=250)로 **정합**했으므로 한 rect에서 스왑만으로 깜빡인다.

---

## 2. 처리 파이프라인 (`scripts/wo2b1/`)

| 스크립트 | 역할 |
| --- | --- |
| `matte.py <part> [--skin]` | 크로마 그린 플레이트 제거 → 프리멀티플라이 역산 → 디스필 → 1px 페더 → 알파 bbox 크롭 → 테두리 헤이즈 제거. `--skin`은 눈 원화의 **플랫 스킨 플레이트**만 제거(그림자·글로우 없이 생성했으므로 거리 기반으로 깔끔히 분리) |
| `eye_align.py` | 눈 3상태의 홍채(또는 감은 눈의 속눈썹) 두 클러스터 중심을 측정 → `eye-metrics.json` |
| `register_eyes.py` | 세 상태를 공통 캔버스(480×300)에 같은 앵커·같은 눈 간격으로 정합 |
| `compose.py` | layout.json의 rect대로 파츠를 합성(정지 합성·미리보기) |
| `build_manifest.py` | `manifest.json` 생성 (rect·z·sway·상태·provenance) |
| `shots.py` / `capture_qa.py` | `dist/`를 로컬 서빙해 Part Inspector 4화면과 QA 상태를 Playwright로 캡처 |
| `deliverables.py` | 접점 시트 · Occlusion Stress Test 격자 · Reference 비교 시트 합성 |

알파 경계는 파츠 자체의 실루엣만 정리했다. 가려진 영역을 추정해 채운 레이어는 **없다** — 각 파츠는 자기 실루엣 전체를 실제로 그린 원화다.

---

## 3. Part Inspector — 4화면 (`inspector.html`)

| 화면 | 내용 |
| --- | --- |
| **Reference** | 승인 시안 B 원본. "Design Reference 전용 · 파츠 분리 원본 아님"을 화면에 명시 |
| **Parts** | 8파츠 + 눈 3상태를 체커보드 위에. 각 카드에 `png 크기 · rect 크기 · z · 생성 방법` |
| **Composite** | manifest의 rect대로 Canvas2D 합성. 눈 상태(open/half/closed) 전환 |
| **Exploded** | 0.34× 보드에 파츠별 슬롯 배치 + 점선 rect + z 라벨 + 조립 위치(assembled target)로의 리더선 |

QA 패널(범용 편집기 아님, 검증 토글만): 파츠 숨김(앞머리/옆머리/머리), Idle 변위 0~3×, 눈 상태. 쿼리 파라미터 `?mode=`, `?hide=`, `?move=`, `?idle=`, `?eyes=`로 같은 상태를 재현할 수 있어 스크린샷이 결정적이다.

Idle 변위는 엔진 공식(머리 흔들림 진폭 13px × sway, 머리/눈 호흡 bob 2px)을 대상 파츠에만 적용한 **강체 근사**다(엔진 코드는 건드리지 않았다).

---

## 4. QA 결과

| 항목 | 결과 | 근거 |
| --- | --- | --- |
| **QA-01** 원본 생성 + 최종 PNG 보존 | ✅ 11개 원본(`assets/wo-0002b1/raw/`) + 11개 최종 PNG(`public/parts/`) 커밋 | `parts-contact-sheet.png` 좌/우 열 |
| **QA-02** 파츠 독립 완전성 | ✅ 가려진 영역을 흐린 복원·단색 패치로 메운 파츠 없음. `hair_back`은 뒤에서 본 완전한 머리, `body`는 목 아래 전신 상체, `head`는 두상·귀·이마 포함 | `parts-contact-sheet.png`, `inspector-exploded.png` |
| **QA-03** 4화면 Inspector | ✅ Reference / Parts / Composite / Exploded만 제공, 편집기·워크벤치 없음 | `inspector-reference.png`, `inspector-parts.png`, `inspector-composite.png`, `inspector-exploded.png` |
| **QA-04** Occlusion Stress Test | ✅ 3파츠 × (Hidden / 1× / 2×) 9셀. 빈 공간·이중 이미지·비정상 복원 없음 — 앞머리를 숨기면 두상 기본 모발과 이마가, 옆머리를 숨기면 뒷머리가, 머리를 숨기면 뒷머리·옷깃이 그대로 남는다 | `occlusion-stress-test.png` |
| **QA-05** 빌드·콘솔·산출물 | ✅ `npm run build`(tsc + vite) 통과, 브라우저 콘솔 에러 0, 산출물 5종 생성 | 아래 경로 |

### 검증 절차

1. `python3 scripts/wo2b1/matte.py <part>` (눈은 `--skin`) → `public/parts/*.png`
2. `python3 scripts/wo2b1/eye_align.py && python3 scripts/wo2b1/register_eyes.py`
3. `python3 scripts/wo2b1/build_manifest.py`
4. `npm run build` → tsc 통과, vite 산출
5. `python3 scripts/wo2b1/capture_qa.py` → 캔버스 캡처 + `console_errors: []`
6. `python3 scripts/wo2b1/deliverables.py` → QA 시트

---

## 5. 산출물

`/workspace/downloads/pkpilot0023-wo-0002b1/`

| 파일 | 내용 |
| --- | --- |
| `parts-contact-sheet.png` | 원본 생성 이미지 ↔ 최종 알파 PNG 11쌍 비교 시트 |
| `inspector-exploded.png` | Part Inspector · Exploded 화면 |
| `inspector-composite.png` | Part Inspector · Composite 화면 |
| `inspector-reference.png`, `inspector-parts.png` | Reference · Parts 화면 |
| `composite-vs-reference.png` | Reference · Composite · 50% Overlay 3분할 |
| `occlusion-stress-test.png` | QA-04 3×3 격자 |

---

## 6. 한계 · Gate C로 넘길 것

- 파츠는 각각 독립 생성이라 **비율·화풍이 완전히 같지는 않다**. head/eyes는 앵커 기반으로 정합했지만, 앞머리·옆머리의 끝단과 어깨선은 좌표 교정으로 맞춘 근사다(재생성으로 더 다듬을 수 있다).
- `hair_front`는 정수리 캡을 포함한 프런트 헤어 조각이다(순수 앞머리만 분리한 조각은 생성이 캡 형태로 수렴).
- Idle 모션 튜닝·30초 최종 영상·Gate C 검증은 **PO 승인 후** 착수한다.
