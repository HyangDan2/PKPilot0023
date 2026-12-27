# 표준 2. 제미나이 원화 의뢰 계약

그림은 제미나이가 그리고, 자르기·마스크·앞뒤 순서·투명도는 조립하는 쪽에서 한다.

## 1. 요청 묶음

담당 엔지니어(Claude, Codex 등)가 PO의 허락을 받은 크롬 창에서 제미나이에 직접 보낸다. 크롬을 쓸 수 없을 때만 Human Office가 대신 붙여 넣는다.

| 무엇 | 어디로 |
| --- | --- |
| 의뢰 글(REQUEST) | 드라이브 `messages`. 무엇을 왜 받는지 남기는 기록 |
| 입력 그림과 전달문 | 제미나이 왼쪽 메뉴의 **이미지** 화면. 일반 대화보다 훨씬 빨랐다(약 2분). 그림 한 장에 대화 하나 |
| 완성 그림 | 대화창에서 원본 크기로 내려받아 `sources/<캐릭터>/`에 넣는다 |

- **그리기만 시킨다.** 드라이브 저장과 글쓰기를 함께 시키면 자주 멈춘다.
- 입력 그림은 되도록 **한 장**. 팔이면 초록 배경에 위팔과 자세 선만 둔 그림이 가장 잘 됐다.
- 내려받을 때는 그림의 `…` 메뉴에서 **다운로드** 항목을 확인하고 누른다. 같은 메뉴의 **공유**를 누르면 공개 링크가 바로 생긴다. 잘못 만들었으면 `gemini.google.com/sharing`에서 그 링크만 지운다.
- 5분 넘게 걸리기도 한다. 중지 버튼을 누르면 작업이 버려지니 **10분까지는 끊지 않는다.** 화면이 멈춘 듯하면 다른 대화로 옮겼다가 대화 목록에서 다시 연다. 10분이 지나면 새 대화에서 다시 보낸다.
- 사용량 한도 안내가 나오면 멈추고 PO에게 알린다.

Human Office가 전달할 때의 형식은 [AGENTS.md](../../AGENTS.md)를 따른다. 그림이 여러 장이면 파일 이름 앞에 첨부 순서를 붙인다(`1_base_key.png`).

요청서의 파일 표에는 이름, **용도**(참고용 / 엔진 파츠), **실제로 쓰는 부분**을 적는다.

## 2. 모든 그림의 조건

- 기준 그림과 같은 픽셀 크기, 같은 위치와 비율
- 일부만 필요하면 기준 그림에서 그 구역을 **832×1248로 원본 배율 그대로 잘라** 보낸다. 결과가 832×1248로 나와도 화질이 줄지 않는다. 자른 위치는 `art.json`의 `crop`에 적는다
- 제미나이 워터마크(오른쪽 아래 스파클)는 **받은 뒤 담당 엔지니어가 잘라 낸다.** 파츠와 겹치면 다시 받는다
- 단색 초록 `#00FF00` 배경. 그림자, 번짐, 글자, 워터마크 없음
- **기준 그림은 `sources/<캐릭터>/key_idle.png` 한 장이다.** 지금 화면에 나오는 Idle과 같다. 옛 원화(`00_fullbody_master.png` 등)를 붙이면 옛 소매가 섞이므로 붙이지 않는다(PO 2026-12-26)
- 승인된 키 이미지가 있는 자세는 그 키 이미지(`key_<액션>.png`)에서 자른 그림을 입력으로 쓴다
- 매번 기준 그림을 입력으로 편집한다. 결과물을 다시 편집하지 않는다
- left / right는 **보는 사람 기준**

```text
Edit the input image key_idle.png. Keep the exact same canvas size,
framing, scale and position. Do not crop, zoom, rotate, re-center or re-pose.
Keep the same line art style, colors and lighting.
Background: perfectly flat solid green #00FF00, with no shadow, glow, gradient,
texture or checkerboard. No text, watermark, sparkle mark or border.
```

## 3. 파츠의 조건

- 다른 파츠에 가려진 곳까지 **온전하게** 그린다. 다른 파츠 모양대로 파거나 가르지 않는다.
- 맞닿는 곳은 그림 폭의 8% 이상 넉넉히 겹친다.
- 비치는 천은 **불투명하게** 받는다. 비치게 그리면 초록이나 피부색이 섞인다.
- 소매처럼 팔의 앞뒤로 지나가는 천은 앞쪽과 뒤쪽을 **두 장**으로 받는다.
- 헤드폰처럼 목을 감는 물건은 뒤로 가는 부분과 앞에 오는 부분을 나눌 수 있게 전체를 받는다.

```text
Show only the requested part and replace everything else with the green background.
Paint it as one complete, uninterrupted object, as if no other layer existed. Never
cut it along the outline of another layer, and leave no holes, notches or gaps.
Where it goes under another part, continue well past the visible edge by at least 8%
of the image width, with finished line art and color. Too much is fine; a gap is not.
```

천에는 다음을 더한다.

```text
Remove all skin and any arm outline. Paint the cloth fully opaque: no transparency and
nothing showing through. Transparency is added later.
```

## 4. 표정

눈 그림은 `use: part`에 `region`을 적는다. 위치를 맞추려고 전신으로 받아도 눈만 쓴다. 눈동자가 가려지는 정도가 중요하면 얼굴 확대본을 기준으로 요청하고, 잘라 낸 자리를 `art.json`의 `note`에 적는다.

## 5. 받는 순서

1. 가장 어려운 파츠 한 장을 먼저 보고 확인한다.
2. 나머지를 한 장씩 만든다. 한 장을 받아 검사한 뒤 다음 장을 보낸다.
3. 못 받은 그림은 다른 그림으로 몰래 대신하지 않는다. `art.json`의 `pending`에 남기고 PO에게 알린다.

지금까지의 요청서: [전신 v1](../gemini-fullbody-parts-request.md), [보완 fix1](../gemini-fullbody-fix1-request.md)

다음 액션의 그림은 뼈대 영상을 확인받은 뒤에 [표준 4](next-action.md)의 순서로 요청한다.
