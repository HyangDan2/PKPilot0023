# 향단이 전신 파츠 보완 요청 (fix1)

첨부한 그림 5장 중 `00_fullbody_master.png`가 유일한 기준 그림입니다. 아래 **PNG 4장만** 새로 그려 zip 하나로 묶어 주세요. 나머지 파츠는 이미 완성되어 다시 그리지 않습니다.

`00_fullbody_master.png`가 보이지 않으면 새로 그리지 말고 먼저 알려 주세요.

첨부 파일의 역할:

| 파일 | 역할 |
| --- | --- |
| `00_fullbody_master.png` | 기준 그림. 4장 모두 이 그림을 입력으로 편집 |
| `ref_old_14_sleeve_left.png` | 고칠 그림. 소매 천이 팔 모양대로 갈라져 있음 |
| `ref_old_15_sleeve_right.png` | 고칠 그림. 소매 안에 피부색이 함께 그려져 있음 |
| `ref_old_10_eyes_half.png` | 고칠 그림. 눈이 거의 떠 있고 입 모양도 바뀜 |
| `ref_11_eyes_closed.png` | 참고. 다 감았을 때 눈꺼풀 위치 |

## 1. 받을 zip

파일 이름: `hyangdan-fullbody-fix1.zip`

```text
hyangdan-fullbody-fix1.zip
├── 10_eyes_half.png
├── 14a_sleeve_left_cuff.png
├── 14b_sleeve_left_drape.png
└── 15_sleeve_right.png
```

- zip을 열면 PNG 4개가 바로 보여야 합니다. 하위 폴더와 다른 파일은 넣지 않습니다.
- 파일 이름은 위와 똑같이 씁니다. 실제 PNG 형식이어야 합니다.
- 4장 모두 `00_fullbody_master.png`와 같은 **1664×2496** 픽셀, 배경은 단색 초록 `#00FF00`입니다.
- 만들지 못한 그림은 다른 그림으로 대신하지 말고, 빠진 파일 이름을 알려 주세요.

## 2. 만드는 순서

1. `14b_sleeve_left_drape.png` 한 장을 먼저 보여 주고 확인을 받습니다.
2. 나머지를 한 장씩 만듭니다. 매번 `00_fullbody_master.png`를 입력으로 넣고, 다른 결과물을 다시 편집하지 않습니다.
3. 4장을 zip으로 묶습니다. zip을 만들 수 없으면 한 장씩 원본 크기로 내려받을 수 있게 주세요.

방향은 **그림을 보는 사람 기준**입니다. left는 화면 왼쪽, right는 화면 오른쪽입니다.

## 3. 공통 조건 (4장 모두)

```text
Edit the input image 00_fullbody_master.png. Keep the exact same canvas size
(1664x2496), framing, scale and position. Do not crop, zoom, rotate, re-center or
re-pose. Keep the same line art style, colors and lighting.
Background: perfectly flat solid green #00FF00, with no shadow, glow, gradient,
texture or checkerboard. No text, watermark, sparkle mark or border.
```

소매 3장(14a, 14b, 15)에는 이 조건도 넣습니다.

```text
Show only the requested cloth and replace everything else with the green background.
Remove the arm, hand and all skin completely, as if the sleeve were floating with
nobody inside. No skin color, no arm shape and no arm outline anywhere in the cloth.
Paint the cloth fully opaque in pale lavender with its folds, sparkles and trim: no
transparency, and no green or skin showing through. Transparency is added later.
Paint it as one complete, uninterrupted piece of fabric. Never cut or split it along
the outline of the arm, and leave no holes, notches or gaps where the arm was.
```

## 4. 그림별 지시문

### 14a_sleeve_left_cuff.png — 화면 왼쪽 소매의 윗단
```text
Only the short ruffled cuff around the upper arm on the left side of the image, with
its bead strings and trim. Do not include the long cloth hanging below it.
Fill the inside of the cuff with cloth where the arm was visible through it.
```

### 14b_sleeve_left_drape.png — 화면 왼쪽 소매의 늘어진 천
```text
Only the long cloth that hangs from that cuff, behind the forearm. Paint it as ONE wide
continuous sheet: the left half and the right half must be joined by cloth where the
arm used to cover it, with natural folds running through the middle and one unbroken
bottom hem. Extend the top edge upward under the cuff to the middle of the cuff.
Do not include the ruffled cuff.
```

### 15_sleeve_right.png — 화면 오른쪽의 든 팔 소매
```text
Only the complete sleeve of the raised arm on the right side of the image: upper
ruffle, the cloth around the bent elbow, the wrist ruffle and the long hanging cloth.
Where skin was visible through the fabric, paint plain lavender cloth with folds.
```

### 10_eyes_half.png — 반쯤 감은 눈 (전신 그대로)
```text
Keep the whole character on the green background. Change only the two eyes: lower both
upper eyelids until they cover the top HALF of each iris and hide the pupils' upper
part, exactly midway between 00_fullbody_master.png and ref_11_eyes_closed.png.
Move the thick upper lash line down with the eyelid. Fill the uncovered area above it
with clean skin, and remove the old lash lines and creases completely.
The eyebrows, smiling open mouth with visible teeth, blush, hair and everything else
stay identical to 00_fullbody_master.png.
```

## 5. 보내기 전 확인

- [ ] PNG 4개, 이름 일치, 하위 폴더 없음, 모두 1664×2496
- [ ] 기준 그림 위에 겹쳤을 때 위치가 어긋나지 않음
- [ ] `14b`의 천이 둘로 갈라지지 않고 한 장으로 이어짐
- [ ] 소매 3장에 피부색과 팔 윤곽선이 없음
- [ ] `10`은 눈동자가 절반쯤 가려지고, 입은 기준 그림과 같음
