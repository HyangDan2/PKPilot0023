# 표준 4. Idle에서 다음 액션 만들기

**상태: 순서와 묶음 규격만 정했다. 새 캐릭터에서 Idle → 액션 → Idle로 넘어가는 재생은 아직 엔진에 없다.** 첫 액션을 만들 때 함께 구현한다.

```text
Idle 기준 그림 + 포즈 설명
   → ① 다음 액션 키 이미지
   → ② Idle과 키 이미지를 비교해 파츠 나누기
   → ③ 아트 묶음 2개 (Transient set, Next Action set)
   → ④ 전환 패키지 조립: Idle → 액션 → Idle
```

## ① 키 이미지

다음 액션의 **완성 자세 전신 한 장**이다. Idle 기준 그림을 입력으로 편집한다. 엔진에는 들어가지 않는다(`use: reference`).

- 파일 이름: `key_<액션>.png`
- 얼굴, 머리, 의상, 크기, 발 위치는 Idle과 같게 하고 바뀌는 부위만 다르게 그린다.
- PO가 키 이미지를 확인한 뒤에 다음 단계로 간다. 여기서 바꾸는 것이 가장 싸다.

```text
Edit 00_fullbody_master.png. Same character, outfit, face, canvas size, scale and foot
position. Change only the pose: <POSE>. Everything not involved in the pose stays at
the same pixel position. Exactly five fingers on each hand.
```

## ② 파츠 나누기

Idle과 키 이미지를 겹쳐 놓고 레이어마다 하나를 고른다.

| 구분 | 고르는 기준 | 그림 |
| --- | --- | --- |
| **재사용** | 이동·회전·관절만으로 키 자세가 된다 | 새로 받지 않음 |
| **Next Action** | 모양이 달라 Idle 파츠로 만들 수 없다 | 도착 자세의 파츠 |
| **Transient** | Idle 파츠와 도착 파츠의 모양 차이가 커서 바로 바꾸면 튄다 | 중간 파츠 |

그림을 늘이거나 비틀어 새 자세를 흉내 내지 않는다. 결과를 표로 적어 확인받은 뒤 요청한다.

## ③ 아트 묶음

| 묶음 | 내용 | 받을 zip |
| --- | --- | --- |
| **Transient set** | 넘어가는 동안만 보이는 파츠. 예: 반쯤 펴진 팔, 돌아가는 손, 중간 표정 | `<캐릭터>-<액션>-transient.zip` |
| **Next Action set** | 도착 자세에서 쓰는 파츠. 예: 뻗은 팔, 새 손 모양, 물건, 새로 드러난 옷 | `<캐릭터>-<액션>-action.zip` |

- 파일 이름: `t1_<파츠>.png`, `t2_<파츠>.png`(중간 순서), `a_<파츠>.png`(도착)
- 두 묶음 모두 [표준 2](gemini-art-contract.md)의 조건을 지키고 Idle과 같은 캔버스를 쓴다.
- Transient 파츠는 앞뒤 자세와 **관절 위치가 같아야** 한다.
- `art.json`에는 `"set": "transient"` 또는 `"set": "action"`을 함께 적는다.
- Next Action set을 먼저 받아 도착 자세를 조립한 뒤 Transient set의 필요 장수를 확정한다.

## ④ 전환 패키지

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
