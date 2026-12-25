# 표준 4. Idle에서 다음 액션 만들기

**순서의 핵심: 뼈대 움직임을 PO가 먼저 확인한다. 확인받기 전에는 원화를 의뢰하지 않는다.**

```text
① 뼈대 영상 → PO 확인
   → ② 다음 액션 키 이미지 → PO 확인
   → ③ Idle과 키 이미지를 비교해 파츠 나누기
   → ④ 아트 묶음 2개 (Next Action set, Transient set)
   → ⑤ 전환 패키지 조립: Idle → 액션 → Idle
```

## ① 뼈대 영상

- Idle에서 시작해 액션을 하고 Idle로 돌아오는 전체를 뼈대로 보여 준다.
- 새 파츠 자리에는 임시 그림을 쓰고 `"placeholder": true`로 표시한다. 임시 그림은 공개하지 않는다.
- 도착 자세의 관절 위치, 움직이는 폭, 속도, 전체 길이를 함께 적는다.
- V자로 접힌 팔을 크게 움직일 때는 위팔과 아래팔을 두 파츠로 나누고 `parent`로 잇는다. 한 장짜리 팔을 관절로 크게 굽히면 어깨까지 함께 돌아 떨어진다.
- 고칠 점이 있으면 여기서 고친다. 확인받은 관절 위치가 키 이미지의 포즈 기준이 된다.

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

Idle과 키 이미지를 겹쳐 놓고 레이어마다 하나를 고른다.

| 구분 | 고르는 기준 | 그림 |
| --- | --- | --- |
| **재사용** | 이동·회전·관절만으로 키 자세가 된다 | 새로 받지 않음 |
| **Next Action** | 모양이 달라 Idle 파츠로 만들 수 없다 | 도착 자세의 파츠 |
| **Transient** | Idle 파츠와 도착 파츠의 모양 차이가 커서 바로 바꾸면 튄다 | 중간 파츠 |

그림을 늘이거나 비틀어 새 자세를 흉내 내지 않는다. 결과를 표로 적어 확인받은 뒤 요청한다.

## ④ 아트 묶음

| 묶음 | 내용 | 받을 zip |
| --- | --- | --- |
| **Transient set** | 넘어가는 동안만 보이는 파츠. 예: 반쯤 펴진 팔, 돌아가는 손, 중간 표정 | `<캐릭터>-<액션>-transient.zip` |
| **Next Action set** | 도착 자세에서 쓰는 파츠. 예: 뻗은 팔, 새 손 모양, 물건, 새로 드러난 옷 | `<캐릭터>-<액션>-action.zip` |

- 파일 이름: `t1_<파츠>.png`, `t2_<파츠>.png`(중간 순서), `a_<파츠>.png`(도착)
- 두 묶음 모두 [표준 2](gemini-art-contract.md)의 조건을 지키고 Idle과 같은 캔버스를 쓴다.
- Transient 파츠는 앞뒤 자세와 **관절 위치가 같아야** 한다.
- `art.json`에는 `"set": "transient"` 또는 `"set": "action"`을 함께 적는다.
- Next Action set을 먼저 받아 도착 자세를 조립한 뒤 Transient set의 필요 장수를 확정한다.

## ⑤ 전환 패키지

| 구간 | 내용 |
| --- | --- |
| 들어가기 | Idle의 현재 자세 → Transient → 도착 자세 |
| 유지 | 도착 자세에서 호흡, 깜빡임, 작은 움직임 |
| 돌아오기 | 같은 길을 되짚거나 별도 Transient로 Idle 복귀 |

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
