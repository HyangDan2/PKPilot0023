# 향단이 전신 파츠 제작 요청 (전신 v1)

첨부한 `fullbody_master.png`가 유일한 기준 그림입니다. 이 그림을 2D 애니메이션용 파츠로 나눠 그리고, zip 파일 하나로 묶어 주세요. 이전 상반신 요청서(`gemini-idle-v2-request.md`)는 사용하지 않습니다.

`fullbody_master.png`가 첨부되어 있지 않으면 새로 그리지 말고 먼저 알려 주세요.

## 1. 받을 zip

파일 이름: `hyangdan-fullbody-v1.zip`

```text
hyangdan-fullbody-v1.zip
├── 00_fullbody_master.png
├── 01_hair_back.png
├── 02_arm_left.png
├── 03_leg_left.png
├── 04_leg_right.png
├── 05_torso.png
├── 06_skirt.png
├── 07_arm_right.png
├── 08_head_blank.png
├── 09_headphones.png
├── 10_eyes_half.png
├── 11_eyes_closed.png
├── 12_hair_side.png
└── 13_hair_front.png
```

- zip을 열면 PNG 14개가 바로 보여야 합니다. 하위 폴더와 다른 파일은 넣지 않습니다.
- 파일 이름은 위와 똑같이 씁니다. 실제 PNG 형식이어야 합니다.
- 14장의 가로·세로 픽셀 수는 모두 `fullbody_master.png`와 같습니다.
- 14장 모두 배경은 단색 초록 `#00FF00`입니다.
- `00_fullbody_master.png`는 첨부한 그림을 고치지 않고 이름만 바꾼 것입니다.
- 만들지 못한 그림은 다른 그림으로 대신하지 말고, 빠진 파일 이름을 알려 주세요.

## 2. 만드는 순서

1. `05_torso.png` 한 장을 먼저 만들어 보여 주고 확인을 받습니다.
2. 확인을 받으면 나머지를 한 장씩 만듭니다. 매번 `fullbody_master.png`를 입력으로 넣고, 다른 결과물을 다시 편집하지 않습니다.
3. 14장을 zip으로 묶습니다. zip을 만들 수 없으면 한 장씩 원본 크기로 내려받을 수 있게 주세요.

방향은 모두 **그림을 보는 사람 기준**입니다. left는 화면 왼쪽, right는 화면 오른쪽입니다.

## 3. 공통 조건

모든 그림에 넣습니다.

```text
Edit the input image fullbody_master.png. Keep the exact same canvas size, framing,
scale and position. Everything visible in the input must stay at the same pixel
position and shape. Do not crop, zoom, rotate, re-center or re-pose.
Keep the same line art, colors and lighting.
Background: perfectly flat solid green #00FF00, with no shadow, glow, gradient,
texture or checkerboard. No green tint on the subject, and no green showing
through sheer fabric. No text, watermark or border.
```

파츠 그림(01–09, 12, 13)에는 이 조건도 넣습니다. **가장 중요한 조건입니다.** 앞뒤 순서와 가림 처리는 받은 쪽에서 합니다.

```text
Show only the requested part and replace everything else with the green background.
Paint the part as one complete, uninterrupted object, as if no other layer existed.
Never cut it along the outline of another layer, and leave no holes, notches or gaps
where hair, clothes, skin or accessories overlapped it.
Where it meets or goes under another part, do not stop at the visible edge: continue
well past it, by at least 8% of the image width, with finished line art and color,
no fade-out or blur. Overlap is required. Too much is fine; a gap is not.
```

| 겹치는 곳 | 겹치게 그리는 방법 |
| --- | --- |
| 얼굴 ↔ 몸통 | 얼굴의 목은 쇄골까지, 몸통의 목은 턱 위까지 |
| 팔 ↔ 몸통 | 팔은 어깨 안쪽까지, 몸통은 가려진 어깨와 옆구리까지 |
| 치마 ↔ 몸통 | 치마는 허리 위까지, 몸통은 엉덩이 아래까지 |
| 다리 ↔ 치마 | 다리는 치마 속 골반 높이까지 |
| 앞머리 ↔ 옆머리 | 옆머리는 정수리 쪽까지, 앞머리는 광대 아래까지 |
| 머리카락 ↔ 옷·헤드폰 | 가려진 가닥도 뿌리부터 끝까지 |

## 4. 그림별 지시문

### 01_hair_back.png — 뒷머리
```text
Only the back layer of the hair behind the head, neck and shoulders. Fill in the area
hidden by the head and neck. No buns, hair bands, bangs or face.
```

### 02_arm_left.png — 화면 왼쪽 팔
```text
Only the arm on the left side of the image: shoulder joint, upper arm, forearm, hand
and its complete sheer sleeve. Extend the shoulder into the torso area.
Exactly five fingers.
```

### 03_leg_left.png — 화면 왼쪽 다리
```text
Only the leg on the left side of the image, with its shoe. Extend it up to hip height
under the skirt; the hidden top section wears plain opaque lavender shorts.
```

### 04_leg_right.png — 화면 오른쪽 다리
```text
Only the leg on the right side of the image, with its shoe. Extend it up to hip height
under the skirt; the hidden top section wears plain opaque lavender shorts.
```

### 05_torso.png — 몸통
```text
Only the neck, both shoulders, torso and the upper dress with its collar, brooch, lace
and bead chains. Remove the head, hair, headphones, both arms with sleeves, skirt and
legs. Extend the neck up past the chin line, complete both shoulders and sides, and
continue the body below the hips in plain opaque lavender shorts.
```

### 06_skirt.png — 치마
```text
Only the mini skirt with all its layers, trim and ornaments. Extend the waistband
upward past the waist. Complete the areas hidden by hands, sleeves or hair.
No legs, no torso.
```

### 07_arm_right.png — 화면 오른쪽의 든 팔
```text
Only the raised arm on the right side of the image: shoulder joint, upper arm, elbow,
forearm, hand and its complete sheer sleeve. Extend the shoulder into the torso area.
Exactly five fingers.
```

### 08_head_blank.png — 민얼굴
```text
Only the head and neck with no hair: complete bald head shape, both ears, nose, blush
and face outline. Erase the eyes, eyelashes, eyebrows and mouth completely, leaving
clean smooth skin. Extend the neck down to the collarbones. No headphones or clothes.
```

### 09_headphones.png — 목의 헤드폰
```text
Only the headphones worn around the neck, with their blue lights. Complete the parts
hidden by hair, neck and collar. Do not include the hair bands.
```

### 10_eyes_half.png — 반쯤 감은 눈 (전신 그대로)
```text
Keep the whole character. Change only the eyes: lower both eyelids halfway, irises
still partly visible. Completely remove the original upper lash lines and eyelid
creases. Everything else stays identical.
```

### 11_eyes_closed.png — 감은 눈 (전신 그대로)
```text
Keep the whole character. Change only the eyes: close both eyes gently. Completely
remove the open-eye lash lines, eyelid creases and irises. Everything else stays
identical.
```

### 12_hair_side.png — 옆머리
```text
Only the side hair that falls beside both cheeks and in front of the shoulders. Draw
every strand whole from root to tip, including strands hidden by clothes or headphones.
Continue upward under the bangs and buns, close to the top of the head.
No buns, hair bands, skin or headphones.
```

### 13_hair_front.png — 앞머리
```text
Only the front hair: crown, bangs, both buns and the glowing hair bands on the buns.
Continue the outer bangs down to just below the cheekbones. No skin, face or long side
hair below that.
```

## 5. 보내기 전 확인

- [ ] PNG 14개, 이름 일치, 하위 폴더 없음, 픽셀 크기 모두 같음
- [ ] `00_fullbody_master.png` 위에 겹쳤을 때 위치가 어긋나지 않음
- [ ] 다른 파츠 모양대로 파인 곳이 없고, 맞닿는 곳이 넉넉히 겹침
- [ ] 초록 배경이 `#00FF00` 단색
- [ ] 10, 11번은 눈만 바뀜
- [ ] 양손의 손가락이 5개씩
