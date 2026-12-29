# 표준 1. 에셋 폴더와 Manifest

엔진은 `assets/` 폴더만 보고 캐릭터, 동작, 배경을 찾는다. 새 폴더를 넣고 빌드하면 목록에 들어가며 엔진 코드는 고치지 않는다.

```text
assets/
├── background/<배경>/background.json, images/
└── characters/<캐릭터>/
    ├── character.json
    └── <동작>/manifest.json, motion.json, images/
```

- 폴더 이름은 영문 소문자, 숫자, `-`만 쓰고 JSON의 `id`와 같아야 한다.
- 경로는 모두 그 JSON이 있는 폴더 기준이다. 그림은 PNG만 쓴다.
- 빌드가 폴더를 읽어 `dist/assets/index.json`을 만든다. 직접 고치지 않는다.
- 그림이 없거나, 크기가 `rect`와 다르거나, 형식이 틀리면 **빌드가 실패한다.**
- JSON이 가리키는 파일만 배포된다.

실제 예: [`assets/characters/hyangdani/`](../../assets/characters/hyangdani/)

## character.json (`hd2-character/1`)

| 항목 | 뜻 |
| --- | --- |
| `id`, `label` | 폴더 이름과 화면 이름 |
| `motions`, `defaultMotion` | 다른 사이트로 보낼 반복 동작과 처음 재생할 동작 |
| `actions` | 다른 사이트로 보낼 동작(기본 동작에서 시작해 돌아온다) |
| `background` | 기본 배경. 없으면 배경 없이 그린다 |
| `views` | 배경이 없을 때 보일 영역 `[x, y, w, h]` |
| `placements` | 배경 안의 위치 `{x, y, scale}`. 키는 `bar` 또는 `bar:full` |

## 포즈 폴더

빌드가 캐릭터 폴더 안을 읽어 포즈 목록을 만든다. `character.json`에 적지 않은 폴더도 스튜디오에 나온다. 적은 것만 `export`로 다른 사이트에 간다.

| 폴더에 있는 것 | 종류 |
| --- | --- |
| `manifest.json` (+ `motion.json`) | 혼자 서는 포즈. 자기 그림만으로 그린다. 예: [`cops-cover`](../../assets/characters/hyangdani/cops-cover/) |
| `motion.json`만 | 기본 동작에서 시작해 돌아오는 동작. 예: [`greet`](../../assets/characters/hyangdani/greet/) |

목록에 보이는 모습은 그 폴더의 `motion.json`이 정한다.

| 항목 | 뜻 |
| --- | --- |
| `label` | 화면 이름 |
| `group` | 목록의 묶음 제목. 없으면 **기본** |
| `order` | 0~999, 작을수록 앞. 없으면 맨 뒤. `character.json`에 적은 것이 언제나 먼저다 |

견줄 원화가 따로 없는 포즈는 `reference`에 자기 레이어 그림을 적는다. 그러면 **원화 비교** 단추가 숨는다.

## background.json (`hd2-background/1`)

`stage`(가로·세로)와 `layers`를 적는다. 테이블처럼 캐릭터 **앞**에 오는 레이어에는 `"front": true`를 쓴다.

## manifest.json: 레이어

| 항목 | 뜻 |
| --- | --- |
| `name`, `src`, `rect` | 이름, 그림, 놓일 자리 `[x, y, w, h]`. PNG 크기는 `rect`와 같아야 한다 |
| `z` | 그리는 순서. 클수록 앞 |
| `parent` | 따라 움직일 레이어. 목록에서 **먼저** 적힌 레이어만 쓸 수 있다 |
| `pivot` | 회전 중심 |
| `joints` | 이 그림을 굽히는 관절. 최대 2개, 바깥쪽(손목)부터 |
| `flow` | 천·머리카락의 흔들림 |
| `states` | 눈처럼 그림을 바꿔 끼우는 레이어. 모두 같은 `rect` |
| `motion.breath` | 몸통 호흡을 따르는 정도 |

`parent`, `joints`, `flow`는 `rig.puppet`이 있어야 쓸 수 있다.

**관절** `rig.puppet.joints.<이름>`: `pivot`(굽히는 점), `toward`(움직일 쪽 방향), `soft`(부드럽게 이어지는 폭, 픽셀), `limit`(최대 각도).

**흔들림** `flow`

| 항목 | 뜻 |
| --- | --- |
| `y` | `[고정되는 위, 가장 크게 흔들리는 아래]` |
| `amplitude`, `period`, `phase` | 폭(픽셀), 주기(초), 시작 위상 |
| `ripple` | 가로·세로로 물결이 밀리는 정도 |
| `lag`, `delay` | 부모가 1도 돌 때 끝이 뒤처지는 픽셀과 따라잡는 시간(초) |

**호흡과 깜빡임**은 `rig.breath`, `rig.blink`에 적는다. 엔진이 항상 더하므로 동작 파일에는 쓰지 않는다.

## motion.json (`pkp-action/1`)

`"대상.속성": [[초, 값], …]`로 적는다. 반복 동작은 `"loop": true`이고 **처음과 끝 값이 같아야** 한다.

| 대상 | 속성 |
| --- | --- |
| 레이어 이름 | `x`, `y`(픽셀), `rotate`(도), `scale`, `opacity`, `z` |
| `joint` | 관절 이름. 예: `joint.elbow_left` (도) |
| `rig` | `eyes`: `auto`, `open`, `half`, `closed` |

## 조합 파일 (`hd2-scene/1`)

`assets/scenes/<이름>.json` 하나가 화면의 예시 조합 하나다. 배경, 캐릭터, 자리와 크기를 적는다. 쓰는 법은 [모션 스튜디오](studio.md)에 있다.

## 예전 캐릭터와 배경

`character.json`이나 `background.json`에 `"legacy": true`를 적으면 목록에서 빠진다. 파일과 예전 주소는 그대로 쓸 수 있다.

## 화면에서 확인하기

| 주소 | 화면 |
| --- | --- |
| `/` | 모션 스튜디오. 첫 조합은 바 테이블 뒤의 향단이. 자세한 사용법은 [모션 스튜디오](studio.md) |
| `?character=hyangdani&background=none&view=full` | 배경 없이 전신 |
| `?character=hyangdani&background=bar&placement=full` | 바 안에 선 전신 |
| `?character=hyangdani-bar` | 첫 상반신 향단이 |
| `studio.html?character=hyangdani` | 뼈대와 파츠별 보기 |
| `inspector.html` | 첫 상반신 향단이 전용 파츠 검사 |
