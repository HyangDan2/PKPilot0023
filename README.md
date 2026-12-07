# PKPilot0023 — Idle Animation PoC

한 장의 2D 일러스트를 투명 PNG 파츠로 분리해, **호흡 / 눈 깜빡임 / 머리카락 흔들림** 세 가지 유휴 모션만 재생하는 PoC입니다.

화면에는 네 가지만 있습니다.

1. 캐릭터 미리보기 (WebGL2)
2. Play / Pause 버튼
3. 호흡 강도 슬라이더
4. 머리카락 움직임 강도 슬라이더

편집기·대시보드·범용 엔진·리깅(IK)·AI 연동은 넣지 않았습니다.

## 실행

```bash
npm install
npm run dev        # http://127.0.0.1:5183
npm run build      # dist/ (base: './' — GitHub Pages 하위 경로에서 그대로 동작)
npm run preview    # dist 미리보기
```

빌드 산출물은 `dist/`입니다. GitHub Pages 배포용 워크플로는 `docs/ci/deploy-workflow.yml.txt`에 있고(작업 트리에는 `.github/workflows/deploy.yml`로도 두었습니다), 저장소 쪽에서 남은 설정은 `docs/ci/README.md`에 정리했습니다.

## 구조

```
src/renderer.ts    WebGL2 레이어 렌더러 (파츠 메시 변형 · 프리멀티플라이드 알파)
src/main.ts        Play / Pause, 슬라이더, 눈 깜빡임 스케줄러
src/inspector.ts   Part Inspector (Reference / Parts / Composite / Exploded + Occlusion QA)
public/parts/      분리된 투명 PNG 파츠 + manifest.json / layout.json / eye-metrics.json
scripts/wo3/       파츠 빌드 · 최적화 · 로컬 검증
assets/wo-0003/    승인 마스터 + 생성 플레이트 + 파생 마스크
```

### 아트워크 · 파츠 (WO-0003)

PO 승인 **B안 마스터**(1086×1448)를 기준으로, **보이는 픽셀은 마스터에서 그대로** 뽑고 **가려져 있던 영역만 생성 플레이트로** 채웠습니다. 그래서 정지 상태의 합성은 마스터와 사실상 같고(평균 오차 1.75/255, 이마·앞머리는 최대 1/255), 머리카락이 움직여 아래가 드러나도 재구성된 피부·드레스가 자연스럽습니다.

| z | 파일 | 내용 |
| --- | --- | --- |
| 0 | `background.png` | 캐릭터가 빠진 초차원 주점 — 병 선반·앰버 라운지·우주 창 |
| 1 | `hair_back.png` | 뒤에서 본 뒷머리(더블번·발광 밴드·긴 웨이브) |
| 2 | `body.png` | 목·어깨·양팔·양손·홀터넥 드레스 |
| 3 | `head.png` | 얼굴·두상·귀 (머리 아래 스칼프 포함) |
| 4 | `eyes_open/half/closed.png` | 눈꺼풀 3상태 — 같은 rect에서 텍스처 스왑 (마스크·색 정합으로 경계선 없음, 눈꺼풀 위 뜬 눈 잔상 선 제거) |
| 5 | `hair_side.png` | 좌우로 흘러내리는 긴 옆머리 |
| 6 | `hair_front.png` | 앞머리·정수리·더블번·발광 밴드 |
| 7 | `foreground.png` | 대리석 바 테이블 (손 제외, 캐릭터 앞) |

파츠는 각자 **자기 rect 안에만** 존재하고, 메시가 그 rect에 1:1로 붙어 변형됩니다. 눈 3상태는 같은 rect를 공유하므로 깜빡임이 텍스처 교체 한 번입니다.

### 변형 방식

- **호흡**: 허리(하단) 고정, 흉곽을 중심으로 한 가로 확장 + 세로 상승. 얼굴은 흉곽 호흡에 연동된 미세 상하 이동만 하고 이목구비는 변형되지 않습니다. 모든 레이어가 같은 변위 장을 공유하므로 레이어 사이가 벌어지지 않습니다.
- **머리카락**: 정수리(고정점)에서 아래로 갈수록 진폭·위상 지연이 커지는 사인파. 파츠별 가중치는 manifest의 `sway` (hair_side 0.9 > hair_front 0.7 > hair_back 0.35 > head 0.08).
- **눈 깜빡임**: `open → half → closed → half → open` 이미지 교체, 2.1~6.5초 불규칙 주기, 24% 확률로 더블 블링크. 스케줄은 결정적(시드 고정)이라 프레임 단위로 재현·분할 캡처가 가능합니다.

## 파츠 다시 만들기

```bash
python3 scripts/wo3/build_parts.py      # assets/wo-0003 → public/parts (무손실 PNG)
python3 scripts/wo3/optimize_parts.py   # pngquant PNG8 — 6.4 MB → 1.4 MB, 품질 미달 파일은 원본 유지
```

필요 패키지: `opencv-python`, `numpy`, `pillow` (+ 선택 `pngquant`). 생성 플레이트(`assets/wo-0003/gen/`)와 파생 마스크는 저장소에 커밋되어 있어 빌드는 네트워크·모델 없이 재현됩니다.

## 검증

`python3 scripts/wo3/check_local.py` — 빌드된 `dist/`를 로컬 서빙해 WebGL2·콘솔·모션·눈 상태·모바일을 확인하고 `work/shots/`에 캡처합니다.
`python3 scripts/wo3/shoot_eyelid.py dist work/render/after` — 데스크톱·눈 밴드 3.9× 확대·모바일을 PNG로 찍습니다(검수 컷).

- 정지 합성 vs 마스터 **평균 1.75/255** (파츠 빌드 스크립트가 매번 출력), 이마·앞머리 박스는 **최대 1/255**
- 1440×900 / 390×844 재생, 콘솔 에러 0, 가로 오버플로 0
- 최대 강도 호흡·머리 흔들림에서 빈 공간·이중 이미지 없음, 앞머리 구분선 없음
- 눈 3상태 전환 시 변화는 눈꺼풀 영역에만 국한(이마·앞머리 변화 0)
- 파츠 총 용량 **1.44 MB** (PNG8+알파), 첫 프레임 0.15–0.34 s

자세한 제작·검증 기록: `docs/wo-0003-b-master-parts.md`, `docs/wo-0002b1-part-first-pipeline.md`(직전 파이프라인), `docs/wo-0002-gate-b-assets.md`.

## 미해결 / 범위 밖

- `main` 머지는 **PO 확인 후**입니다.
- App 권한에 `workflows` 스코프가 없어 `.github/workflows/*`는 이 브랜치에서 수정하지 않았습니다(워크플로는 `docs/ci/deploy-workflow.yml.txt`에 동봉).
- Pages 소스는 저장소 Settings → Pages → Source: GitHub Actions 로 한 번 지정해야 합니다. 배포 주소 `https://hyangdan2.github.io/PKPilot0023/`.
- WebGL2가 없는 브라우저에서는 미리보기 대신 안내 문구만 표시합니다.
- 30초 최종 영상·Idle 튜닝(Gate C)은 PO 승인 후 착수합니다.
