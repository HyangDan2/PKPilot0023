# 향단이 Idle 원화 전체 제작 요청 (v2)

> **사용 중지:** 상반신 기준 이전 버전입니다. 전신 파츠 요청은 [gemini-fullbody-parts-request.md](gemini-fullbody-parts-request.md)를 사용합니다.

첨부한 `master.png`는 캐릭터 기준 그림입니다. 같은 캐릭터와 같은 장면으로, 2D 애니메이션용 그림 **12장**을 새로 만들고 아래 규격의 zip 파일 하나로 묶어 주세요.

## 1. 받을 zip

파일 이름: `hyangdan-idle-v2.zip`

```text
hyangdan-idle-v2.zip
├── 00_master.png
├── 01_background.png
├── 02_table.png
├── 03_hair_back.png
├── 04_body.png
├── 05_arm_raised.png
├── 06_head_blank.png
├── 07_headphones.png
├── 08_eyes_half.png
├── 09_eyes_closed.png
├── 10_hair_side.png
└── 11_hair_front.png
```

- zip을 열면 PNG 12개가 바로 보여야 합니다. 하위 폴더와 다른 파일은 넣지 않습니다.
- 파일 이름은 위와 한 글자도 다르지 않게 합니다. 모두 소문자이고 확장자는 `.png`입니다.
- 실제 PNG 형식이어야 합니다. JPG나 WebP의 이름만 바꾸지 않습니다.
- 12장의 가로·세로 픽셀 수가 모두 같아야 합니다. 비율은 세로형 3:4, 크기는 1086×1448 이상입니다.
- 만들지 못한 그림은 비슷한 그림으로 대신하지 말고, 빠진 파일 이름을 알려 주세요.

## 2. 만드는 순서

1. 첨부한 `master.png`로 `00_master.png`를 먼저 만듭니다.
2. **여기서 멈추고 `00_master.png`를 보여 준 뒤 확인을 받습니다.**
3. 확인을 받으면 01–11번을 한 장씩 만듭니다. 매번 `00_master.png`를 입력으로 넣어 편집합니다. 다른 결과물을 다시 편집하지 않습니다.
4. 12장을 zip으로 묶습니다.

## 3. 모든 그림의 공통 조건

```text
Edit the input image. Keep the exact same canvas, camera, framing, scale and
position. Every remaining element must stay at the same pixel position as in
00_master.png. Do not crop, zoom, rotate, re-center or re-pose anything.
Keep the same character identity, line art, colors and lighting.
No text, no watermark, no border.
```

초록 배경 그림(02–07, 10, 11)에는 아래 조건을 더합니다.

```text
Replace everything that is not requested with perfectly flat solid green
#00FF00. No gradient, shadow, glow or texture in the green area.
No green tint or green reflection on the subject. Paint translucent fabric in
its own pale lavender color, without green showing through.
Do not output a checkerboard pattern in place of transparency.
```

### 가장 중요한 조건: 자르지 말고 겹치게 그리기

앞뒤 순서와 가림 처리는 받은 쪽에서 합니다. 각 그림은 **다른 레이어가 없다고 생각하고 통째로** 그려 주세요. 예를 들어 머리카락 일부가 옷 사이나 뒤로 들어가 있어도, 옷 모양대로 파내지 말고 머리카락 전체를 이어서 그립니다.

초록 배경 그림(02–07, 10, 11)에는 이 조건도 항상 넣습니다.

```text
Paint this layer as one complete, uninterrupted object, as if no other layer
existed. Never cut it along the outline of another layer, and leave no holes,
notches or gaps where hair, clothes, skin, headphones or the table overlapped it.
Where it meets or goes under another layer, do not stop at the visible edge:
continue painting well past it, by at least 8% of the image width (about 90 px
at 1086 px wide), with finished line art and color, no fade-out or blur.
Overlap between layers is required. Too much overlap is fine; a gap is not.
Parts visible in 00_master.png must still stay at the same position and shape.
```

| 겹치는 곳 | 겹치게 그리는 방법 |
| --- | --- |
| 얼굴 ↔ 몸 | 얼굴의 목은 쇄골까지 내리고, 몸의 목은 턱 위까지 올린다 |
| 든 팔 ↔ 몸 | 팔은 어깨 안쪽까지, 몸은 팔에 가렸던 어깨와 옆구리까지 그린다 |
| 앞머리 ↔ 옆머리 | 옆머리는 정수리 쪽으로 올리고, 앞머리는 광대 아래까지 내린다 |
| 뒷머리 ↔ 얼굴·몸 | 얼굴과 목 뒤까지 빈 곳 없이 채운다 |
| 머리카락 ↔ 옷·헤드폰 | 옷이나 헤드폰에 가린 가닥도 끝까지 이어 그린다 |
| 몸 ↔ 테이블 | 드레스를 그림 맨 아래까지 이어 그린다 |

방향은 모두 **그림을 보는 사람 기준**입니다. "right side"는 화면 오른쪽입니다.

## 4. 그림별 지시문

### 00_master.png — 완성 그림
```text
Redraw the attached reference as a clean, high-resolution master illustration.
Same young adult woman, face, smile, head tilt, silver-lavender hair with two
buns, glowing hair bands, neck headphones, lavender halter dress, sheer sleeves,
pose, bar interior and marble table. Eyes open, looking at the viewer.
Exactly five fingers on each hand, with no extra or fused fingers.
```

### 01_background.png — 배경
```text
Remove the woman and everything she wears, and remove the foreground marble
table. Repaint the bar interior, chairs, floor and windows behind them.
No people. Full scene, no green.
```

### 02_table.png — 앞쪽 테이블
```text
Keep only the foreground marble table at the bottom of the image.
Remove the hand resting on it and repaint the marble under the hand.
```

### 03_hair_back.png — 뒷머리
```text
Keep only the back layer of the hair: the hair that sits behind the head, neck
and shoulders. Same length, head tilt and color as the master. Complete the area
hidden by the head. No buns, no hair bands, no face, no front bangs.
```

### 04_body.png — 몸
```text
Keep only the neck, shoulders, torso, dress, and the arm on the left side of the
image with its sleeve and the hand resting on the table. Remove the head, all
hair, the headphones, the table, and the entire raised arm with its sleeve on the
right side. Complete the neck, collar, right shoulder, waist and dress that were
hidden. Extend the neck up past the chin line. Continue the dress down to the bottom edge of the canvas.
```

### 05_arm_raised.png — 든 팔
```text
Keep only the raised arm on the right side of the image: shoulder joint, upper
arm, elbow, forearm, wrist, hand and its sheer sleeve. Complete the upper arm and
shoulder joint hidden by the dress, and extend the shoulder well into the torso
area. Exactly five fingers.
```

### 06_head_blank.png — 민얼굴
```text
Keep only the head and neck, with no hair at all: complete bald head shape, both
ears, nose, blush and face outline. Erase the eyes, eyelashes, eyebrows and mouth
completely and leave clean smooth skin. Extend the neck down to the collarbones.
No headphones, no collar, no clothes.
```

### 07_headphones.png — 목의 헤드폰
```text
Keep only the headphones worn around the neck, with their blue lights.
Complete the parts hidden by the hair, neck and collar. Do not include the hair bands.
```

### 08_eyes_half.png — 반쯤 감은 눈
```text
Full scene, no green. Change only the eyes: lower both eyelids halfway, with the
irises still partly visible. Completely remove the original upper lash lines and
eyelid creases. Eyebrows, mouth, skin and hair stay identical.
```

### 09_eyes_closed.png — 감은 눈
```text
Full scene, no green. Change only the eyes: close both eyes gently.
Completely remove the open-eye lash lines, eyelid creases and irises.
Eyebrows, mouth, skin and hair stay identical.
```

### 10_hair_side.png — 옆머리
```text
Keep only the side hair that falls beside both cheeks and in front of the
shoulders. Draw every strand whole from root to tip, including strands hidden by
the dress, collar or headphones. Continue the strands upward under the bangs and
buns, close to the top of the head. No buns, no hair bands, no skin, no headphones.
```

### 11_hair_front.png — 앞머리
```text
Keep only the front hair: the crown, bangs, both hair buns and the glowing hair
bands on the buns. Continue the outer bangs down to just below the cheekbones so
they overlap the side hair. No skin, no face, no long side hair below that.
```

## 5. 보내기 전 확인

- [ ] PNG 12개, 이름 일치, 하위 폴더 없음
- [ ] 12장의 픽셀 크기가 모두 같음
- [ ] `00_master.png` 위에 겹쳤을 때 위치가 어긋나지 않음
- [ ] 다른 레이어 모양대로 파이거나 잘린 곳이 없고, 맞닿는 곳이 넉넉히 겹침
- [ ] 초록 배경이 `#00FF00` 단색
- [ ] 08, 09번은 눈만 바뀜
- [ ] 양손의 손가락이 5개씩
