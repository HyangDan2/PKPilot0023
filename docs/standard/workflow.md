# 표준 0. 새 동작 작업 순서

새 동작 하나를 처음부터 배포까지 만드는 순서다. 처음 온 엔지니어(Claude, Codex 등)는 이 문서를 먼저 읽는다. 자세한 규칙은 각 단계의 링크에 있다. 끝까지 해 본 예는 "꽈당"이다: [`parts-fall.json`](../../sources/hyangdani/parts-fall.json), [`build_hyangdani_fall.py`](../../scripts/characters/build_hyangdani_fall.py)

## 맡은 일

| 누가 | 하는 일 |
| --- | --- |
| PO | 뼈대, 키 이미지, 완성 영상을 확인하고 병합과 배포를 승인한다 |
| 담당 엔지니어 | 계획, 뼈대, 원화 의뢰, 받은 그림 검사, 조립, 확인, 보고 |
| 제미나이 | 그림만 그린다 |

동작 하나는 엔지니어 한 명이 브랜치 하나(`feature/<액션>-action`)에서 맡는다. 두 명이 같은 `art.json`이나 같은 가공 스크립트를 동시에 고치지 않는다.

## 한눈에

| # | 단계 | 나오는 것 | 다음으로 가는 조건 |
| --- | --- | --- | --- |
| 1 | 계획 | 시간표와 포즈 설명 | PO 확인 |
| 2 | 뼈대 | 뼈대 영상 | **PO 확인** |
| 3 | 키 이미지 | `key_<액션>.png` | **PO 확인** |
| 4 | 파츠 나누기 | `parts-<액션>.json`, `art.json`의 `pending` | `check_art.py` 문제 0 |
| 5 | 원화 의뢰 | 그림 한 장 | 받은 그림 검사 합격. 한 장씩 반복 |
| 6 | 조립 | 가공 스크립트, `motion.json`, `images/` | `npm run build` 통과 |
| 7 | 확인 | 확대 시트, 영상 | 어색한 곳 없음 |
| 8 | 보고 | 영상, 초안 PR | **PO 확인.** 반려면 원인이 있는 단계로 돌아간다 |
| 9 | 병합과 배포 | 공개 페이지 | **PO 승인** |

확인받기 전에 다음 단계의 그림을 의뢰하거나 조립하지 않는다.

## 준비

```bash
npm install
python3 -m venv .venv
.venv/bin/pip install -r scripts/motion/requirements.txt
.venv/bin/playwright install chromium
```

아래 `python`은 `.venv/bin/python`이다. 임시 결과는 Git에 들어가지 않는 `work/<액션>/`에 둔다.

**원본 원화는 Git에 없다.** `sources/<캐릭터>/gemini-*/`는 PO의 Mac에만 있다(약 230MB). 새로 clone한 곳에서는 엔진, 화면, 이미 만든 동작은 되지만 `build_hyangdani*.py`는 돌지 않는다. 필요하면 PO에게 폴더를 요청한다. 다른 그림으로 대신하지 않는다.

## 1. 계획

- 구간을 나눠 시간을 적는다: 시작, 각 포즈의 HOLD, 전환, 돌아오기
- 구간마다 포즈, 표정, 손 위치를 한 줄씩 적는다.
- 여러 표정과 옷 그림을 자주 바꾸지 않는다. 꽈당은 처음에 그림이 너무 많아 반려됐다.
- **중요한 포즈는 잠깐 멈추고(HOLD), 그 사이 전환은 빠르게** 한다. 꽈당은 앉기 0.11초, 일어서기 0.21초다.
- 어디에 쓰는 동작인지 확인한다. 다른 사이트에 아직 보내지 않을 동작은 `character.json`에 적지 않는다. 스튜디오에는 저절로 나온다.

## 2. 뼈대

관절과 막대만으로 전체 영상을 1배속으로 만들고 전환은 느리게도 보여 준다. 부위마다 늦게 따라오게 한다. 예: 골반 → 상체 → 치마 → 머리 → 손. 상태 구조와 규칙은 [표준 4](next-action.md)를 따른다.

## 3. 키 이미지

가장 중요한 자세의 전신 한 장이다. 엔진에는 넣지 않지만(`reference`) 이후 모든 파츠의 위치, 크기, 모양의 기준이 된다. 바꿀 것이 있으면 여기서 바꾸는 것이 가장 싸다.

## 4. 파츠 나누기

1. Idle 파츠를 새 자세에 겹쳐 보고 그대로 쓸 수 있는 것은 의뢰하지 않는다.
2. **보는 각도가 달라진 팔다리는 새로 받는다.** Idle 그림을 크게 돌리거나 휘어 쓰지 않는다. 꽈당의 든 팔은 휘어 썼다가 "어깨가 안 맞는다", "가냘프다", "저품질"로 세 번 고쳤고, 새 그림 한 장으로 끝났다. 휘기(`morph`)는 0.1초 남짓한 전환에만 쓴다.
3. `parts-<액션>.json`에 구간별로 나눠 적고, 받을 그림을 `art.json`의 `pending`에 `file`, `use`, `set`, `group`, `layers`, `crop`, `note`로 적는다.
4. `python scripts/characters/check_art.py`

## 5. 원화 의뢰: 한 번에 한 장

조건과 지시문은 [표준 2](gemini-art-contract.md)에 있다. 한 장마다 다음을 되풀이한다.

1. **입력 그림 만들기.** 승인된 키 이미지(없으면 `key_idle.png`)에서 필요한 곳을 2:3 비율로 잘라 832×1248로 저장한다. 자른 자리 `[x, y, w, h]`는 `art.json`의 `crop`에 적는다. 파츠가 오른쪽 아래에 오지 않게 자른다(워터마크 자리).
2. **기록 남기기.** 드라이브 `messages`에 `<번호>_<보내는 쪽>_REQUEST_<이름>`으로 파일, 용도, 실제로 쓰는 부분을 적는다.
3. **보내기.** 제미나이 왼쪽 메뉴의 **이미지** 화면에서 새 대화를 열고 입력 그림 한 장과 지시문을 보낸다. 크롬을 쓸 수 없는 엔지니어는 입력 그림 zip과 지시문을 PO에게 준다([형식](../../AGENTS.md#그림을-요청할-때)).
4. **기다리기.** 보통 2분, 최대 10분. 중간에 끊지 않는다. 한도 안내가 나오면 멈추고 PO에게 알린다.
5. **받기.** 그림 아래 `…` 메뉴의 **이미지 다운로드**를 누른다. **공유는 누르지 않는다**(공개 링크가 생긴다). `sources/<캐릭터>/gemini-<액션>/<구간>/`에 정한 이름으로 넣는다.
6. **검사하기.**

   ```bash
   python scripts/motion/received.py <입력 그림> <받은 그림> work/<액션>/compare.png
   ```

   비교 그림을 열어 위치와 크기, 가려졌던 곳까지 온전한지, 손가락 수, 선 굵기, 워터마크를 본다. 위치가 밀렸거나 빠진 곳이 있으면 결과를 고쳐 쓰지 말고 처음 입력으로 다시 의뢰한다.

   **손은 4배로 확대해 색을 본다.** 손등과 손가락 색이 마디에서 갈리면 불합격이다. 꽈당의 무릎 위 두 손은 이 확인을 빠뜨려 공개한 뒤에 다시 받았다. 입력 그림에 그 경계가 있으면 제미나이가 그대로 따라 그리므로, **입력 그림의 피부색을 먼저 고르게** 만들고 지시문에 "손가락은 손등과 같은 색"이라고 적는다. 고른 입력 그림은 의뢰에만 쓰고 엔진에는 넣지 않는다.
7. **등록하기.** `pending`에서 `art`로 옮기고 `check_art.py`를 다시 돌린다. 그다음 장으로 간다.

### 실제로 잘 된 지시문

꽈당의 든 팔 `sit_upper_wipe`다. 한 번에 합격했다. 부위 이름, 지울 것, 이어 그릴 곳만 바꿔 쓴다.

```text
Edit the input image. Keep the exact same canvas size, framing, scale and position.
Do not crop, zoom, rotate, re-center or re-pose. Keep the same line art style, line
thickness, colors and lighting.
Isolate ONE body part as a clean animation cel: the raised arm on the right side of the
picture, only its rounded shoulder, its upper arm, and the short ruffled chiffon sleeve
band with bead chains around it. REMOVE everything else and replace it with green: the
forearm, the hand, the face, hair, headphones, neck, chest, dress and the other body parts.
Paint the shoulder, upper arm and sleeve as one complete, uninterrupted object, as if no
other layer existed: finish the parts that were hidden behind the forearm and behind the
dress. The round shoulder keeps its dark outline on top and continues about 80 pixels to
the left into the body with plain skin. The upper arm keeps the same natural thickness,
runs through the sleeve and ends in a simple rounded elbow stump at the same place as the
elbow in the input. The sleeve is a complete ruffled band all the way around the arm, with
its upper frill and its lower flared frill in the same place, shape and size as in the input.
Paint the chiffon fully opaque in pale lavender white, no green showing through it.
Leave no holes, notches or cut edges.
Background: perfectly flat solid green #00FF00, with no shadow, glow, gradient or texture.
No text, watermark, sparkle mark or border.
```

불투명하게 그려 달라고 해도 레이스 밑단에는 초록이 비칠 수 있다. 이때는 초록의 비율만큼 투명하게 풀어낸다. 예: `build_hyangdani_fall.py`의 `wiping_arm()`

## 6. 조립

가공은 `scripts/characters/build_<캐릭터>_<액션>.py`로만 한다. PNG를 손으로 고치지 않는다. 처리 순서는 [표준 3](asset-pipeline.md), `motion.json` 항목은 [표준 4](next-action.md#파일)에 있다.

```bash
python scripts/characters/build_hyangdani_fall.py
npm run build
```

자주 틀린 곳:

| 문제 | 해결 |
| --- | --- |
| 비치는 소매가 동작 중에만 몸 앞으로 나온다 | Idle과 같은 앞뒤 순서를 지킨다 |
| 다리나 피부색이 동작 중에 바뀐다 | 모든 그림을 Idle의 음영에 맞추고, 음영을 서서히 바꾸지 않는다 |
| 그림마다 팔다리 굵기와 길이가 다르다 | 선 자세의 폭을 재서 맞춘다 |
| 어깨가 떨어진다 | 둥근 어깨는 몸에 고정하고 그 아래만 움직인다 |
| 새 그림의 어깨선이 몸보다 높다 | 몸통 윗선과의 차이를 재서 맞춘다 |
| 그림을 바꾸는 순간 팔꿈치에 빈틈이 생긴다 | 앞 레이어에 가려질 부분을 자르지 않고 남긴다 |
| 몸을 숙이거나 앉을 때 치마 옆으로 허벅지가 나온다 | 치마 끝을 허벅지 위에 걸치고, 앉은 치마는 상체만큼 기울이지 않는다. `thigh.py`로 모든 프레임을 센다 |
| 다리가 치마 가운데에서 튀어나온 듯 보인다 | 키 이미지처럼 단이 허벅지를 가로질러 덮게 하고, 치마 끝은 허벅지 앞이 아니라 두 허벅지 사이로 내린다. **한쪽 다리를 고치면 반대쪽도 키 이미지와 나란히 본다** |
| 접은 종아리만 어두워 허벅지와 다른 색으로 보인다 | 접은 다리는 허벅지에 가까운 밝기로, 전환 그림은 그 중간으로 맞춘다 |
| 치마가 뚝 바뀐다 | 두 그림을 서로의 모양으로 휘어 같은 모양이 된 순간에 넘긴다 |

## 7. 확인

미리보기를 띄우고 확대 시트와 영상을 만든다.

```bash
npm run preview
```

```bash
# 전환의 모든 프레임
python scripts/motion/sheet.py fall work/fall/raise.png --from 1.0 --to 1.13 --crop .48,.52,.22,.18
# 움직임이 가장 큰 순간을 확대
python scripts/motion/sheet.py fall work/fall/arm.png --times 1.12,1.3,1.45 --crop .47,.52,.2,.16 --columns 3 --width 640
# PO에게 보낼 영상: 보통 속도 3번, 그다음 고른 구간을 5배 느리게
python scripts/motion/video.py fall work/fall/fall.mp4 --slow 0-0.25 --slow 0.86-1.36
```

- 영상이나 시트를 만드는 동안 `npm run build`나 `npm run export`를 돌리지 않는다. `dist/`를 비워서 실패한다.
- **치마와 다리가 나오는 동작은 허벅지 검사를 한다.** 치마 옆으로 다리가 나온 프레임이 0이어야 한다.

  ```bash
  python scripts/motion/thigh.py fall --skirt fall_skirt fall_skirt_seated --legs leg_left leg_right fall_legs_2 fall_leg_back fall_leg_front --step 0.016667 --allow 0
  ```
- **제작 화면의 뼈대와 파츠 보기를 Idle만이 아니라 모든 동작에서 휴대폰 크기로 본다.** 뼈대는 머리, 몸, 두 팔, 두 다리가 모두 이어져야 한다. 파츠에는 빈 칸이 없고, 이름이 한글로 나오고, 그림이 잘리지 않아야 한다.
- 어두운 배경도 본다: `--back "#281e3c"`
- [확대 확인 목록](asset-pipeline.md#4-확인-배포-전에-반드시)을 모두 본다.
- 엔진을 고쳤으면 Idle과 기존 동작이 공개 페이지와 같은지 비교한다.
- `character.json`에 적지 않은 동작이면 `npm run export` 결과에 그 파일이 없는지 본다. 커밋한 뒤에만 돌고, 대상에 `src/hyangdan/` 폴더가 있어야 한다.

## 8. 보고

브랜치를 올리고 **초안 PR**을 만든다. 영상과 이전 모습 비교 그림을 보내고, [대시보드 형식](../../AGENTS.md#그림을-요청할-때)으로 보고한다.

- 실패한 시험, 어색한 곳, 하지 않은 확인(실제 휴대폰 등)을 그대로 적는다.
- 자체 확인은 독립 QA가 아니라고 적는다.
- 반려되면 원인이 있는 단계로 돌아간다. 그림 문제를 조립으로 덮지 않는다.

## 9. 병합과 배포

PO가 승인하면 `main`에 병합한다. GitHub Pages에 자동으로 올라간다. 배포가 성공했는지, 공개 주소에서 동작이 나오는지 확인한다. 되돌릴 때는 병합 커밋을 revert한다. 다른 사이트에 넣는 일은 따로 승인받고 [배포 가이드](../deployment-guide.md)를 따른다.

끝나면 새로 배운 규칙을 이 문서나 해당 표준에 더한다.
