# 향단이 손 인사: 키 이미지 요청

첨부한 그림 2장을 보고 **PNG 1장**을 만들어 주세요. 인사하는 완성 자세의 전신 그림입니다. 이 그림을 확인한 뒤에 파츠와 전환 그림을 따로 요청합니다.

첨부가 하나라도 보이지 않으면 새로 그리지 말고 먼저 알려 주세요.

| 파일 | 용도 | 실제로 쓰는 부분 |
| --- | --- | --- |
| `00_fullbody_master.png` | **편집할 입력 그림**. 얼굴, 의상, 크기, 위치의 유일한 기준 | 두 팔, 소매, 눈, 입을 뺀 전부를 그대로 유지 |
| `ref_pose_t2.png` | 포즈 참고. 같은 좌표에 새 팔 위치를 선으로 표시 | 어깨, 팔꿈치, 손목, 손의 위치만. 회색 배경과 색선은 그리지 않음 |

## 1. 받을 파일

파일 이름: `hyangdani-greet-key.zip`

```text
hyangdani-greet-key.zip
└── key_greet.png
```

- 하위 폴더 없이 PNG 1개. **1664×2496** 픽셀, 배경은 단색 초록 `#00FF00`.
- zip을 만들 수 없으면 PNG를 원본 크기로 내려받게 해 주세요.
- 용도: 다음 작업의 **참고용**입니다. 엔진에는 직접 들어가지 않습니다.

## 2. 자세

방향은 **그림을 보는 사람 기준**입니다.

- 두 팔을 모두 접어 **두 손을 가슴 위쪽, 옷깃 양옆에** 모읍니다.
- 두 손바닥을 앞으로 펴고 손가락을 가볍게 벌려 "안녕" 하고 귀엽게 인사합니다.
- **사랑스럽게 활짝 웃습니다.** 눈은 초승달처럼 휘어 감은 눈웃음, 입은 기분 좋게 벌린 미소, 볼은 살짝 더 발그레하게 합니다.
- 팔꿈치는 몸 가까이 붙입니다. 두 손은 서로 겹치지 않고, 얼굴과 턱을 가리지 않습니다.

| 관절 | 화면 왼쪽 팔 | 화면 오른쪽 팔 |
| --- | --- | --- |
| 어깨 (그대로) | 657, 665 | 985, 700 |
| 팔꿈치 | 588, 968 | 1082, 975 |
| 손목 | 708, 828 | 966, 832 |
| 손 가운데 | 730, 700 | 946, 706 |

## 3. 지시문

```text
Edit the input image 00_fullbody_master.png. Keep the exact same canvas size
(1664x2496), framing, scale and position. Do not crop, zoom, rotate or re-center.
Keep the same line art style, colors and lighting.

Change ONLY these: the two arms, hands and sleeves, and the smile (eyes, mouth, blush).
Follow the arm positions drawn in
ref_pose_t2.png: orange lines are the arm on the left side of the image, blue lines
are the arm on the right side. Dots mark shoulder, elbow, wrist and hand.
Both arms are bent, elbows close to the body. Both hands are raised in front of the
upper chest beside the collar, palms open toward the viewer, fingers relaxed and
slightly spread, as in a small, cute, cheerful two-handed "hello" wave.
The hands do not touch or overlap each other and do not cover the face or chin.
Forearms pass in front of the dress. Exactly five fingers on each hand, natural size,
matching the hands in the input image.

Give her a lovely, warm, adorable smile: both eyes happily closed in soft upward curves
with neat upper lashes, a cheerful open-mouth smile with rounded corners, and slightly
rosier cheeks. Sweet and natural, not exaggerated. Keep the same eye and mouth positions,
eyebrow style, face shape and head tilt, and keep the bangs in front of the eyes unchanged.

Keep each sleeve's own design from the input image: the sheer lavender ruffled cuff
with bead strings on the upper arm, and the long sheer cloth hanging from it. Let the
long cloth hang straight down from the bent arms, outside the body.
Where the old arms were removed, show the green background or the complete dress.
Leave no trace of the old arms, hands or sleeves.

The face shape, nose, ears, head tilt, hair, headphones, collar, brooch, dress, skirt, legs,
shoes and feet must stay at exactly the same pixels as in the input image. Do not redraw
or restyle the dress: same folds, lace, beads, jewels and colors.

Do not draw the guide lines, dots or gray background of ref_pose_t2.png.
Take ONLY the arm positions from ref_pose_t2.png. Its hair looks longer and its shoulders
are cut off: ignore that and keep the hair and shoulders of 00_fullbody_master.png.
Background: perfectly flat solid green #00FF00, with no shadow, glow, gradient,
texture or checkerboard. No text, watermark, sparkle mark or border.
```

## 4. 보내기 전 확인

- [ ] 기준 그림 위에 겹쳤을 때 얼굴, 머리, 치마, 다리, 발이 어긋나지 않음
- [ ] 두 손 모두 손바닥이 보이고 손가락이 5개
- [ ] 눈웃음과 벌린 입의 미소가 사랑스럽고, 얼굴형과 고개 각도는 기준 그림과 같음
- [ ] 드레스의 주름, 레이스, 구슬 장식이 기준 그림과 같음
- [ ] 손이 턱과 얼굴을 가리지 않고, 두 손이 서로 떨어져 있음
- [ ] 예전 팔과 소매의 흔적, 안내선, 워터마크가 없음
- [ ] 1664×2496, 단색 초록 배경

자세가 맞지 않으면 결과물을 다시 편집하지 말고 `00_fullbody_master.png`에서 새로 시작해 주세요.
