# 표준 2. 제미나이 원화 의뢰 계약

그림은 제미나이가 그리고, 자르기·마스크·앞뒤 순서·투명도는 조립하는 쪽에서 한다.

## 1. 요청 묶음

의뢰 글과 그림은 따로 간다.

| 무엇 | 어디로 | 누가 |
| --- | --- | --- |
| 의뢰 글(REQUEST) | 드라이브 `messages` | Claude가 쓰고 제미나이가 직접 읽는다 |
| 입력 그림 | 세션에 올린 `<캐릭터>-inputs.zip`. 작업마다 폴더 하나 | Human Office가 풀어서 제미나이 대화창에 첨부한다 |
| 전달문 | 세션. 대시보드의 `이미지`와 `제미나이 전달 프롬프트`(두세 줄) | Human Office가 그대로 붙여 넣는다 |
| 완성 그림 | 드라이브 `<작업>_output`. 의뢰 글과 똑같은 파일 이름 | 제미나이가 저장한다 |

전달문의 형식은 [AGENTS.md](../../AGENTS.md)를 따른다. 그림이 여러 장이면 파일 이름 앞에 첨부 순서를 붙인다(`1_base_key.png`).

요청서의 파일 표에는 이름, **용도**(참고용 / 엔진 파츠), **실제로 쓰는 부분**을 적는다.

## 2. 모든 그림의 조건

- 기준 그림과 같은 픽셀 크기, 같은 위치와 비율
- 일부만 필요하면 기준 그림에서 그 구역을 **832×1248로 원본 배율 그대로 잘라** 보낸다. 결과가 832×1248로 나와도 화질이 줄지 않는다. 자른 위치는 `art.json`의 `crop`에 적는다
- 제미나이 워터마크(오른쪽 아래 스파클)는 **받은 뒤 Claude가 잘라 낸다.** 파츠와 겹치면 다시 받는다
- 단색 초록 `#00FF00` 배경. 그림자, 번짐, 글자, 워터마크 없음
- 매번 기준 그림을 입력으로 편집한다. 결과물을 다시 편집하지 않는다
- left / right는 **보는 사람 기준**

```text
Edit the input image 00_fullbody_master.png. Keep the exact same canvas size,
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
2. 나머지를 한 장씩 만든다. 한 장마다 드라이브에 저장하고 완료 글(DELIVERY)을 남긴다.
3. 못 만든 그림은 대신하지 말고 완료 글에 이름과 이유를 적는다.

지금까지의 요청서: [전신 v1](../gemini-fullbody-parts-request.md), [보완 fix1](../gemini-fullbody-fix1-request.md)

다음 액션의 그림은 뼈대 영상을 확인받은 뒤에 [표준 4](next-action.md)의 순서로 요청한다.
