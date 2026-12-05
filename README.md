# PKPilot0023 — Minimal Idle Animation PoC

WO-0001. 한 장의 2D 일러스트를 투명 PNG 파츠로 분리해, **호흡 / 눈 깜빡임 / 머리카락 흔들림** 세 가지 유휴 모션만 재생하는 최소 PoC입니다.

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
public/parts/      분리된 투명 PNG 파츠 + manifest.json
scripts/           파츠 생성 · 검증 · 캡처 도구 (Python)
assets-src/        원본 일러스트 플레이트 3장
```

### 파츠 (`public/parts/`)

| 파일 | 내용 | 레이어 |
| --- | --- | --- |
| `hair_back.png` | 뒷머리 (몸 뒤로 지나가는 부분) | 0 |
| `body.png` | 상체 · 의상 · 목 · 장신구 | 1 |
| `head.png` | 얼굴 · 앞머리 · 땋은머리 · 옆머리 | 2 |
| `hair_front.png` | 몸 위로 흘러내리는 앞/옆머리 | 3 |
| `eyes_open/half/closed.png` | 눈 밴드 3단계 (픽셀 정렬) | 4 |

각 파츠는 자기 사각형 주변에 **32px 투명 여백**을 두고 잘려 있습니다. 메시가 파츠 사각형에 1:1로 붙기 때문에 변형이 경계 픽셀을 늘려 늘리지 않고, 그래서 파츠 경계가 벌어지거나 늘어난 자국이 생기지 않습니다.

`body.png`는 머리카락이 덮고 있던 부분만 "머리카락을 지운 플레이트"로 대체하고 나머지는 원화 그대로입니다. 그래서 정지 상태의 합성 결과가 원화와 사실상 동일하고(평균 오차 0.66/255), 머리카락이 움직여 몸이 드러나도 재구성된 의상이 자연스럽게 보입니다.

### 변형 방식

- **호흡**: 허리(하단) 고정, 흉곽을 중심으로 한 가로 확장 + 세로 상승. 얼굴은 흉곽 호흡에 연동된 미세 상하 이동만 하고 이목구비는 변형되지 않습니다. 모든 레이어가 같은 변위 장을 공유하므로 레이어 사이가 벌어지지 않습니다.
- **머리카락**: 정수리(고정점)에서 아래로 갈수록 진폭·위상 지연이 커지는 사인파. 파츠별 가중치는 `hairmask.png`에서 정점 단위로 샘플링합니다.
- **눈 깜빡임**: `open → half → closed → half → open` 이미지 교체, 2.1~6.5초 불규칙 주기, 24% 확률로 더블 블링크. 스케줄은 결정적(시드 고정)이라 프레임 단위로 재현·분할 캡처가 가능합니다.

## 검증

`python3 scripts/build_parts.py`가 파츠를 만들면서 정지 상태 재합성 결과를 원화와 비교합니다.

- 평균 절대 오차 **0.66/255**, p99 **4.3**, 16 이상 차이 나는 픽셀 **0.22%** (대부분 머리카락 끝 안티에일리어싱)

브라우저 확인(Playwright Chromium):

- 1440×900 / 390×844 재생, 콘솔 에러 0, 가로 오버플로 0
- 30초(960프레임, 30fps) 연속 재생 캡처 → `downloads/pkpilot0023-idle/idle-30s.mp4`

## 미해결

- 원격 푸시가 막혀 있습니다. `HyangDan2/PKPilot0023`은 2026-12-05 08:17(KST)에 생성된 빈 public 저장소인데, Pickle GitHub App 설치(선택 저장소 25개)에 포함되어 있지 않아 `git push`가 `403 Permission to HyangDan2/PKPilot0023.git denied`로 거부됩니다. https://github.com/settings/installations/179718766 에서 저장소를 추가하면 `git push -u origin main` 한 번으로 올라갑니다.
- 이 App 권한에는 `workflows` 스코프가 없어 `.github/workflows/*`는 푸시할 수 없습니다. 그래서 워크플로를 `docs/ci/deploy-workflow.yml.txt`로 함께 넣어 두었습니다(웹에서 파일 생성 또는 workflows 스코프가 있는 토큰으로 커밋).
- Pages 소스는 저장소 Settings → Pages → Source: GitHub Actions 로 한 번 지정해야 합니다. 배포 주소는 `https://hyangdan2.github.io/PKPilot0023/`.
- WebGL2가 없는 브라우저에서는 미리보기 대신 안내 문구만 표시합니다.
