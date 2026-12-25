# 표준 4. Idle에서 다음 액션 만들기

## 상태 구조 (니케 스타일)

```text
Main State(Idle) → T1 → T2 → Next State(끝까지 수행) → T2 → T1 → Main State(Idle)
```

| 상태 | 그림 | 움직임 |
| --- | --- | --- |
| **Main** | Idle 파츠 | Idle 반복 |
| **Transient (T1, T2)** | **따로 그린 전환 포즈** | 한 장당 약 0.1초. 관절로 움직이지 않는다 |
| **Next** | **자기 파츠와 자기 뼈대** | 액션 전체를 이 안에서 수행하고, 시작한 자세로 끝난다 |

**Main의 파츠를 관절로 계속 돌려 Next까지 끌고 가지 않는다.** 중간 과정은 T1과 T2가 맡고, 설계도 T1, T2, Next에 대해서만 한다. 돌아올 때는 같은 T2, T1을 거꾸로 쓴다.

## 순서

**뼈대를 PO가 먼저 확인한다. 확인받기 전에는 원화를 의뢰하지 않는다.**

```text
① T1, T2, Next의 뼈대 → PO 확인
   → ② Next 키 이미지 → PO 확인
   → ③ 파츠 나누기
   → ④ 아트 묶음 2개 (Next Action set, Transient set)
   → ⑤ 조립
```

## ① 뼈대

- T1, T2, Next를 서로 다른 뼈대로 그린다. 어느 상태인지 색과 이름으로 구분한다.
- 영상은 Main → T1 → T2 → Next → T2 → T1 → Main 전체를 1배속으로, 전환 부분은 느리게도 보여 준다.
- Next 안의 움직이는 폭, 속도, 길이를 함께 적는다.
- V자로 접힌 팔을 크게 움직일 때는 위팔과 아래팔을 두 파츠로 나누고 `parent`로 잇는다. 한 장짜리 팔을 관절로 크게 굽히면 어깨까지 함께 돌아 떨어진다.
- 확인받은 뼈대가 키 이미지와 전환 그림의 포즈 기준이 된다.

## ② 키 이미지

다음 액션의 **완성 자세 전신 한 장**이다. Idle 기준 그림을 입력으로 편집한다. 엔진에는 들어가지 않는다(`use: reference`).

- 파일 이름: `key_<액션>.png`
- 얼굴, 머리, 의상, 크기, 발 위치는 Idle과 같게 하고 바뀌는 부위만 다르게 그린다.
- PO가 키 이미지를 확인한 뒤에 다음 단계로 간다. 여기서 바꾸는 것이 가장 싸다.

```text
Edit 00_fullbody_master.png. Same character, outfit, face, canvas size, scale and foot
position. Change only the pose: <POSE>. Everything not involved in the pose stays at
the same pixel position. Exactly five fingers on each hand.
```

## ③ 파츠 나누기

키 이미지를 Next State의 **독립된 파츠 묶음**으로 나눈다. 얼굴, 머리카락처럼 Idle과 모양과 각도가 같은 파츠만 다시 쓰고, 자세가 달라진 파츠는 새로 받는다. 그림을 늘이거나 비틀어 새 자세를 흉내 내지 않는다. 결과를 표로 적어 확인받은 뒤 요청한다.

## ④ 아트 묶음

| 묶음 | 내용 | 받을 zip |
| --- | --- | --- |
| **Transient set** | T1, T2 포즈를 그린 전신 그림. 앞뒤 순서와 자르기는 조립하는 쪽에서 한다 | `<캐릭터>-<액션>-transient.zip` |
| **Next Action set** | Next State의 파츠. 예: 두 팔, 새 손 모양, 소매, 몸통, 물건 | `<캐릭터>-<액션>-action.zip` |

- 파일 이름: `t1_fullbody.png`, `t2_fullbody.png`(전환), `a_<파츠>.png`(Next)
- 두 묶음 모두 [표준 2](gemini-art-contract.md)의 조건을 지키고 Idle과 같은 캔버스를 쓴다.
- `art.json`에는 `"set": "transient"` 또는 `"set": "action"`을 함께 적는다.
- Next Action set을 먼저 받아 조립하고, 그 시작 자세에 맞춰 T2를, Idle에 맞춰 T1을 받는다.

## ⑤ 조립

확인할 것:
- Idle의 어느 순간에 시작해도 튀지 않는다.
- 파츠가 바뀌는 앞뒤 프레임의 윤곽이 이어진다. 가려진 순간이나 빠르게 움직이는 순간에 바꾼다.
- 물건은 가려진 동안에만 나타나고 사라진다.
- [표준 3](asset-pipeline.md)의 확대 확인을 전환 프레임마다 한다.

### 파일

```text
assets/characters/<캐릭터>/
├── character.json          "actions": ["<액션>"]
└── <액션>/motion.json, images/
```

`motion.json`은 Idle과 같은 `pkp-action/1`이며 다음이 다르다.

| 항목 | 뜻 |
| --- | --- |
| `enter`, `exit` | Idle에서 섞여 들어오고 빠지는 시간(초). 둘 다 필요하고 `loop`는 쓰지 않는다 |
| `parts` | 이 액션 동안만 나오는 파츠. `joints`, `flow`, `parent`를 쓸 수 있다 |
| `joints` | 새 파츠 전용 관절. Idle의 관절 이름과 겹치면 안 된다 |
| `skeleton` | 새 파츠의 뼈대. manifest의 `skeleton`과 같은 형식 |

- Idle은 멈추지 않는다. 기존 레이어의 움직임은 Idle 값과 섞이고, 트랙에 없는 부위는 Idle 그대로 움직인다.
- 새 파츠의 움직임, `opacity`, `z`는 섞지 않고 적은 값 그대로 쓴다. 새 파츠의 `opacity`는 0에서 시작해 0으로, 기존 레이어는 1에서 시작해 1로 끝나야 한다.

```js
const { artwork, action, moves } = await library.load({ character: 'hyangdani' });
const scene = IdleScene.create(canvas, artwork, { action, moves });
scene.play('greet');            // 이미 재생 중이면 false
scene.onMoveEnd = (id) => {};   // Idle로 돌아온 뒤
```
