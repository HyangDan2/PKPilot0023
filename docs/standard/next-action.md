# 표준 4. Idle에서 다음 액션 만들기

## 상태 구조 (FSM, 니케 스타일)

```text
T0 Main(Idle) → T1 Transient → T2 Next → T1' Reverse Transient → T0
```

| 상태 | 그림 | 움직임 |
| --- | --- | --- |
| **T0** | Idle 파츠 | Idle 반복 |
| **T1** | **따로 그린 전환 포즈 6컷** | 컷1 → … → 6. 전체 0.15초. 6컷 0.6초는 늘어졌고, 0.3초와 0.23초를 거쳐 줄였다(PO 2026-12-26). 컷은 갈아 끼우되, 팔은 엔진이 `limbs` 자세 사이로 이어서 옮긴다 |
| **T2** | **자기 파츠와 자기 뼈대** | 액션 전체를 이 안에서 수행한다 |
| **T1'** | **새로 그리지 않는다** | 엔진이 T1을 거꾸로 되감는다. 올라올 때만 어울리는 뒤쪽 컷은 `returnFrom`으로 뺀다. 손 인사는 주먹을 다시 모으지 않도록 T2 → 컷4 → … → 1로 간다 |

- Idle의 파츠를 관절로 계속 돌려 T2까지 끌고 가지 않는다. 설계도 T1과 T2에 대해서만 한다.
- **T1은 거꾸로 틀어도 자연스럽게 설계한다.** 컷1은 Idle에, 마지막 컷은 T2의 시작과 끝 자세에 가깝게 잡는다. 날리는 천처럼 한 방향으로만 말이 되는 표현은 넣지 않는다.
- 원화는 **T1과 T2만** 의뢰한다.
- **컷만 갈아 끼우면 뚝뚝 끊긴다(PO 2026-12-26).** 움직이는 팔마다 `limbs`에 Idle, 각 컷, T2의 자세를 적는다. 손은 **손바닥 중심**으로 맞춰야 컷이 바뀔 때 튀지 않는다. 컷을 투명하게 겹치면 손이 두 개로 보이므로 겹치지 않는다.
- **내려간 아래팔은 소매 밑에서 나오고, 접어 올린 아래팔은 통째로 소매 앞에 둔다.** 소매는 위팔에 끼워져 있어서 접은 아래팔이 소매를 가린다. 밑단이라도 아래팔 위에 걸치면 천을 관통해 보인다(PO 반려 2026-12-26).
- **전환은 60fps로 모든 프레임을 펼쳐 보고 QA한다.** 컷의 대표 장면만 보면 놓친다.
- **Idle에서 입고 있던 것이 T1에서 갑자기 사라지지 않게 한다.** 예: 손목까지 감은 쉬폰은 컷1 손목 → 컷2 팔 중간 → 컷3 팔꿈치로 내려간다. 같은 천이 나오는 컷들은 한 장에 모아 받아야 질감이 같다.
- 되감기로 도저히 안 되는 액션만 T1' 파츠를 따로 만든다(`"state": "T1R"`). 있으면 엔진이 그 그림을 쓴다.

## 순서

**뼈대를 PO가 먼저 확인한다. 확인받기 전에는 원화를 의뢰하지 않는다.**

```text
① T1 6컷과 T2의 뼈대 → PO 확인
   → ② T2 키 이미지 → PO 확인
   → ③ 파츠 나누기
   → ④ 아트 묶음 2개 (Next Action set, Transient set)
   → ⑤ 조립
```

## ① 뼈대

- T1의 컷과 T2를 색과 이름으로 구분한다.
- 영상은 T0 → T1 → T2 → T1' → T0 전체를 1배속으로, 전환은 느리게도 보여 준다.
- T2의 움직이는 폭, 속도, 길이를 함께 적는다.
- V자로 접힌 팔을 크게 움직일 때는 위팔과 아래팔을 두 파츠로 나누고 `parent`로 잇는다. 한 장짜리 팔을 관절로 크게 굽히면 어깨까지 함께 돌아 떨어진다.
- 확인받은 뼈대가 키 이미지와 전환 그림의 포즈 기준이 된다.

## ② 키 이미지

다음 액션의 **완성 자세 전신 한 장**이다. Idle 기준 그림(`key_idle.png`)을 입력으로 편집한다. 엔진에는 들어가지 않는다(`use: reference`).

- 파일 이름: `key_<액션>.png`
- 얼굴, 머리, 의상, 크기, 발 위치는 Idle과 같게 하고 바뀌는 부위만 다르게 그린다.
- PO가 키 이미지를 확인한 뒤에 다음 단계로 간다. 여기서 바꾸는 것이 가장 싸다.

```text
Edit key_idle.png. Same character, outfit, face, canvas size, scale and foot
position. Change only the pose: <POSE>. Everything not involved in the pose stays at
the same pixel position. Exactly five fingers on each hand.
```

## ③ 파츠 나누기

키 이미지를 T2의 **독립된 파츠 묶음**으로 나눈다. **옷, 몸통, 머리, 다리는 Idle 파츠를 다시 쓴다.** 새로 그리면 옷매무새와 색이 달라진다. 모양이 바뀐 파츠(팔, 손, 소매, 표정 등)만 새로 받는다. 그림을 늘이거나 비틀어 새 자세를 흉내 내지 않는다. 결과를 표로 적어 확인받은 뒤 요청한다.

## ④ 아트 묶음

| 묶음 | 내용 | 원화 폴더 |
| --- | --- | --- |
| **Transient set** | T1의 6컷. **바뀐 부위(아래팔, 손 등)만** 컷마다 받는다. 옷과 몸은 Idle 파츠를 쓴다 | `sources/<캐릭터>/gemini-<액션>/` |
| **Next Action set** | T2의 파츠. 예: 두 팔, 새 손 모양, 소매, 몸통, 물건 | `sources/<캐릭터>/gemini-<액션>/` |

- 파일 이름: `t1_1.png` ~ `t1_6.png`(T1), `t2_<파츠>.png`(T2)
- 두 묶음 모두 [표준 2](gemini-art-contract.md)의 조건을 지키고 Idle과 같은 캔버스를 쓴다.
- `art.json`에는 `"set": "transient"` 또는 `"set": "action"`을 함께 적는다.
- 의뢰하기 전에 Idle 파츠를 새 자세로 돌려 겹쳐 보고, **다시 쓸 수 있는 파츠는 의뢰에서 뺀다.** 예: 손 인사는 위팔과 소매를 Idle에서 가져오고 아래팔, 손, 표정만 새로 받는다.
- Next Action set을 먼저 받아 조립하고, 그 시작 자세와 Idle 사이에 맞춰 T1 6컷을 받는다.

### 파츠가 많은 액션: 섞이지 않게 나누기

구간이 여럿인 액션은 `sources/<캐릭터>/parts-<액션>.json`에 파츠를 먼저 나눠 적는다. 예: [`parts-fall.json`](../../sources/hyangdani/parts-fall.json)

- **그림 한 장에 부위 하나, 레이어 하나.** 팔과 다리를 한 장에 같이 받지 않는다. 짧은 컷의 하체처럼 떨어지지 않는 것만 한 부위로 본다.
- 폴더, 파일, 레이어 이름은 구간 이름으로 시작한다: `gemini-fall/sit/sit_skirt.png` → `sit_skirt`
- 다른 구간의 그림을 가져다 쓰지 않는다. Idle이나 다른 액션 파츠를 다시 쓸 때는 `reuse`에 적고 그림을 의뢰하지 않는다.
- `art.json`에는 `"set": "<액션>"`, `"group": "<액션>/<구간>"`을 적는다. `set`이 `action`이면 손 인사 빌드가 가져간다.
- 의뢰하기 전과 그림을 받은 뒤에 `python scripts/characters/check_art.py`를 돌린다. 섞이면 멈춘다.

## ⑤ 조립

확인할 것:
- T0 → T1, T1 → T2, T2 → T1', T1' → T0의 네 경계에서 얼굴 위치, 발 위치, 크기가 튀지 않는다.
- Idle의 여러 순간에서 시작해 본다. 돌아온 뒤에는 Idle이 처음부터 다시 시작한다.
- [표준 3](asset-pipeline.md)의 확대 확인을 전환 프레임마다 한다.

### 파일

```text
assets/characters/<캐릭터>/
├── character.json          "actions": ["<액션>"]
└── <액션>/motion.json, images/
```

아직 공개하지 않을 액션은 `actions` 대신 `"drafts": ["<액션>"]`에 적는다. **제작** 화면에만 나오고, 보기 화면에서는 불러오지 않으며, 다른 사이트로 보내는 `export`에서도 빠진다. 단, 이 저장소의 Pages에는 파일이 올라간다. 예: 꽈당([`build_hyangdani_fall.py`](../../scripts/characters/build_hyangdani_fall.py))

`motion.json`은 Idle과 같은 `pkp-action/1`이며 다음이 다르다.

```json
{ "id": "greet", "duration": 2.5,
  "states": { "T1": 0.15, "T2": 2.2, "T1R": 0.15 },
  "returnFrom": 4,
  "keep": ["shadow", "torso", "head", "skirt"],
  "parts": [
    { "name": "t1_1", "state": "T1", "cut": 1 },
    { "name": "t2_body", "state": "T2" } ],
  "tracks": { "t2_body.rotate": [[0, 0], [1.1, 2], [2.2, 0]] } }
```

(`parts`의 `src`, `rect`, `z`, `pivot`은 줄였다.)

| 항목 | 뜻 |
| --- | --- |
| `states` | 상태별 길이(초). `T1R`은 T1'이다. 합이 `duration`과 같아야 한다 |
| `returnFrom` | T1'이 T2에서 바로 이어질 T1 컷 번호. 그 뒤 컷은 올라올 때만 나온다. 없으면 모든 컷을 되감는다 |
| `parts[].state`, `cut` | 그 파츠가 보이는 상태와 컷 번호. 컷은 상태의 시간을 똑같이 나눈다 |
| `keep` | 모든 상태에서 계속 보일 Idle 레이어. 예: 그림자, 몸통, 머리, 치마, 다리. Idle의 움직임은 T1 동안 스르르 멈춘다 |
| `tracks` | **T2의 파츠와 관절, `keep` 레이어.** 시간은 T2가 시작된 때부터 센다. `keep` 레이어는 `x`, `y`, `rotate`, `scale`만 쓰고 처음과 끝이 원래 자리여야 한다 |
| `limbs` | 팔의 뼈 자세 목록(Idle, 컷1…n, T2). `anchor`는 길을 따라가는 점(0 뿌리, 1 끝), `stretch`는 길이를 따라 커지는 정도, `from`은 출발 자세를 줄 Idle 레이어. 파츠는 `limb`로 고른다 |
| `parts[].replaces` | 그 상태 내내 이 Idle 레이어나 T1 파츠를 대신한다. 컷마다 바꾸면 깜빡이는 비치는 소매에 쓴다 |
| `joints` | 이 액션 전용 관절. Idle의 관절 이름과 겹치면 안 된다 |
| `windows` | **몸 전체가 움직이는 액션용** (예: 넘어지기). 파츠와 Idle 레이어마다 보이는 시간 `[[시작, 끝], …]`을 액션 시작부터 초로 적는다. 이때 파츠에는 `state`와 `cut`을 쓰지 않고, `tracks`의 시간도 액션 시작부터 센다. `keep` 레이어는 어느 상태에서나 움직일 수 있다. `limbs`, `returnFrom`과 함께 쓸 수 없다 |
| `floor`, `<이름>.stretch` | `windows` 액션에서 바닥 높이와, 바닥을 고정한 채 키를 늘이고 줄이는 비율. 발이나 무릎이 바닥에 붙은 채 허리 높이를 몸통에 맞춘다 |
| `parts[].morph`, `<이름>.morph` | 그림을 다른 모양으로 휜다. `columns`×`rows` 점마다 옮길 거리 `[dx, dy]`를 적고, 트랙은 0(그린 그대로)에서 1(다른 모양)로 간다. **옷 그림이 바뀔 때 쓴다:** 두 그림의 같은 곳(허리, 주름, 레이스, 밑단)을 짝지어 서로의 모양으로 휘고, 같은 모양이 된 순간에 3프레임쯤 겹쳐 넘기면 끊겨 보이지 않는다 |
| `skeleton` | 새 파츠의 뼈대. manifest의 `skeleton`과 같은 형식. 숨긴 Idle 파츠의 뼈대는 함께 사라지므로 새 팔, 다리, 몸통에 모두 적는다. 없으면 파츠의 회전축만 점으로 나온다 |
| `parts[].label` | 제작 화면의 파츠 보기에 나오는 이름 |

T1, T2 동안 배경과 `keep`에 적은 Idle 레이어만 남고 나머지는 숨는다. `parent`는 `keep` 레이어나 같은 상태의 파츠만 쓸 수 있다. 팔을 `torso`에 달면 몸과 함께 움직인다.

Idle 그림의 일부만 쓰거나 돌려서 쓸 때(예: 팔꿈치 위쪽만 남긴 위팔, 좌우를 뒤집은 소매)는 가공 스크립트로 새 파츠를 만들고, 원래 레이어는 `keep`에서 뺀다. 예: [`build_hyangdani_greet.py`](../../scripts/characters/build_hyangdani_greet.py)

```js
const { artwork, action, moves } = await library.load({ character: 'hyangdani' });
const scene = IdleScene.create(canvas, artwork, { action, moves });
scene.play('greet');                     // T0이 아니면 false
scene.onState = (state, action) => {};   // 'T1', 'T2', 'T1R', 'T0'
```
