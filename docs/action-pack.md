# 동작 zip 만들기

> 첫 상반신 향단이(`hyangdani-bar`)용 안내다. 전신 향단이의 다음 액션은 [표준 4](standard/next-action.md)를 따른다. `public/parts/`로 적힌 파일은 `assets/characters/hyangdani-bar/idle/`로, `assets/wo-0003/`은 `sources/hyangdani-bar/wo-0003/`으로 옮겼다.

동작을 설계하는 에이전트(또는 사람)를 위한 안내. 엔진 코드는 고치지 않는다. 동작 폴더 하나를 만들어 zip으로 올리면 `studio.html`이 렌더링한다.

## 순서

1. **동작 설계** — `samples/idle/`을 복사해 `action.json`을 고친다. 현재 Idle의 관절 움직임이 그대로 들어 있다.
2. **뼈대로 움직임 확인** — `studio.html`에서 뼈대를 켜고 관절의 움직임을 본다. 새 파츠의 원화가 없으면 도형 PNG를 넣고 `"placeholder": true`로 표시한다. 화면에 "임시 그림 N장"이 뜬다.
3. **렌더링 확인** — `render.py`가 만든 `sheet.jpg`를 직접 보고 고친다.
4. **원화 준비** — 아래 [원화 생성](#원화-생성) 규칙으로 만든 PNG로 교체하고 `rect`와 `pivot`을 맞춘 뒤 `placeholder`를 지운다.
5. **zip 전달** — 사람이 `studio.html`에서 열어 판단한다. 임시 그림이 남아 있으면 완성으로 보고하지 않는다.

```bash
npm run build && npx vite preview   # http://127.0.0.1:4183/studio.html
python scripts/action_pack/render.py samples/greet work/greet --fps 30 --skeleton
python scripts/action_pack/pack.py samples/greet work/greet.zip
```

`render.py`는 형식이 틀리면 이유를 출력하고 1로 끝난다. 시작·끝 프레임이 Idle과 같은지도 출력한다. Python 패키지 `pillow`, `playwright`, `imageio-ffmpeg`와 Google Chrome이 필요하다.

## zip 두 종류

| 종류 | 구성 | 용도 |
| --- | --- | --- |
| 동작만 | 맨 위에 `action.json`, 그 옆에 PNG | 현재 캐릭터에 동작 추가 |
| 캐릭터 전체 | `parts/manifest.json`, `parts/…`, `master/…`, `actions/<id>/action.json` | 원화까지 바꿀 때. 동작 경로를 manifest의 `"actions"` 목록에 적는다 |

캐릭터 전체 zip은 `pack.py --character <out.zip> <동작 폴더…>`로 만든다. 필요한 파일이 zip에 하나라도 없으면 거부하며, 사이트 파일로 대신 채우지 않는다. 폴더째 압축해도 열린다. 한도는 256파일, zip 64MB, 풀었을 때 160MB.

## action.json

```json
{
  "format": "pkp-action/1",
  "id": "offer-bottle",
  "characterId": "hyangdan",
  "label": "병 건네기",
  "duration": 10.4,
  "loop": false,
  "parts": [
    { "name": "arm_upper", "src": "arm_upper.png", "rect": [677, 735, 90, 480], "z": 2.5, "pivot": [722, 775] },
    { "name": "arm_fore", "src": "arm_fore.png", "rect": [677, 1135, 90, 370], "z": 2.51, "pivot": [722, 1175], "parent": "arm_upper" }
  ],
  "tracks": {
    "arm_upper.rotate": [[0, 0], [1.4, -20], [10.4, 0]],
    "body.opacity": [[0, 0]],
    "rig.eyes": [[0, "auto"], [0.6, "half"], [2.6, "auto"]]
  }
}
```

좌표는 스테이지 픽셀(1086×1448, 왼쪽 위가 원점)이다.

**parts** — 이 동작 동안만 나오는 그림. PNG 크기는 `rect`의 너비·높이와 정확히 같아야 한다. `pivot`은 회전·확대 중심이며 `rect` 배치 기준으로 적는다. `parent`를 쓰면 부모의 이동·회전·확대를 따라간다(부모를 먼저 적는다). `breath: 1`이면 몸통 호흡을 따른다.

**tracks** — `"대상.속성": [[초, 값, 이징?], …]`. 이징은 그 키에 **도착할 때** 적용하며 `smooth`(기본)·`linear`·`step`(도착 순간 바뀜)이다.

| 대상 | 속성 | 단위와 한도 |
| --- | --- | --- |
| part, 기존 레이어 | `x` `y` | 픽셀, 아래가 + |
| | `rotate` | 도, 시계 방향이 + |
| | `scale` | 0.05–5, 기본 1 |
| | `opacity` | 0–1, 기본 1 |
| | `z` | 그리는 순서. 가림을 바꿀 때 `step`으로 |
| `rig` | `headTilt` | 고개 기울임, ±8도 |
| | `elbow` `wrist` `finger` | 들고 있는 팔의 미세 움직임, ±4.1 / ±3.5 / ±3.8도 |
| | `gazeX` `gazeY` | 홍채 이동, ±5픽셀 (눈을 뜬 상태에서만 보임) |
| | `eyes` | `auto`(평소 깜빡임) `open` `half` `closed` |

기존 레이어 z: background 0, hair_back 1, body 2, head 3, eyes 4, mouth 5, hair_side 6, hair_front 7, foreground(테이블) 8. 테이블 뒤는 8보다 작게, 앞은 8보다 크게 준다.

## 뼈대

캐릭터의 관절 위치는 `public/parts/manifest.json`의 `skeleton`에 있다. `joints`는 원화 위의 좌표, `bones`는 어느 레이어와 함께 움직이는 선인지를 적는다. 선은 그 레이어의 그림과 같은 변형으로 그리므로 화면의 뼈대가 실제 움직임이다. 동작의 `parts`는 따로 적지 않아도 `pivot`이 관절로, 부모와의 연결이 선으로 나온다.

뼈대는 보기용이다. 선이 있다고 모든 관절을 움직일 수 있는 것은 아니며, 현재 원화로 움직이는 것은 위 `rig` 항목뿐이다. 왼팔·어깨·허리는 호흡만 따라간다.

## 헤어 엔진

머리카락은 관절이 아니라 헤어 엔진이 움직이며 `action.json`에 적지 않는다. 두 움직임을 더한다.

- **흔들림** — 정수리에서 0, 끝으로 갈수록 커지는 잔물결. 항상 돈다.
- **따라오기** — `rig.headTilt`로 고개가 움직이면 스프링처럼 늦게 따라오고, 동작이 끝나기 0.4초 전에 멈춘다.

머리카락 그림은 세 장으로 나뉘어 있다. 뼈대에는 표시하지 않는다. "파츠별로 보기"를 켜면 움직이는 파츠를 하나씩 떼어 각자의 동작을 재생한다. 머리카락의 실제 흔들림은 1–2픽셀이라 이 화면에서만 5배로 키우고, 그 사실을 칸에 적는다.

| 파츠 | `rect` | 그리는 순서 |
| --- | --- | --- |
| `hair_back` 뒷머리 | 321, 121, 509×825 | 몸 뒤 (z 1) |
| `hair_side` 옆머리 | 281, 350, 610×604 | 얼굴 앞 (z 6) |
| `hair_front` 앞머리 | 262, 121, 627×354 | 맨 앞 (z 7) |

옆머리와 뒷머리의 그림은 y 700 근처에서 끝난다. 틀의 그 아래 약 250픽셀은 비어 있다. 뒷머리는 정지 상태에서 다른 층에 완전히 가려지며, 고개를 기울일 때 뒤가 비지 않게 하는 그림이다.

## 원화 생성

- **베이스** — 반드시 `assets/wo-0003/master.png`(1086×1448)를 입력으로 넣어 편집한다. 글만으로 새로 그린 그림은 얼굴과 화풍이 달라지므로 쓰지 않는다. 결과도 1086×1448 전체 화면으로 받아 좌표를 유지한다.
- **바꾸지 않는 것** — 얼굴, 머리, 의상, 왼손, 테이블, 배경, 조명, 카메라.
- **파츠로 자르기** — 받은 전체 화면 그림을 zip에 그대로 넣지 않는다. 움직일 부분만 투명 배경으로 오려 `rect` 크기의 PNG로 저장하고 `rect`에 원래 위치를 적는다. 둘레에 투명 여백 32픽셀을 둔다.
- **관절 겹침** — 팔은 위팔·아래팔·손으로 나누고, 관절 너머까지 그려 회전해도 틈이 없게 한다. 물건을 쥔 손은 손바닥과 손가락 두 장으로 나눈다.
- **가려졌던 곳** — 팔을 떼어 내면 뒤의 옷과 배경이 드러난다. 그 부분을 복원한 몸통 그림이 따로 필요하다.
- **받기 전 확인** — 손가락 5개, 물건의 모양과 라벨이 모든 장에서 같음, 마스터와 겹쳐 얼굴이 그대로임, 잘린 자국 없음.

병 건네기에 필요한 그림과 편집 지시문은 [b03/wo-b03-offer-bottle-phase-a.md](b03/wo-b03-offer-bottle-phase-a.md) 3절에 있다.

## 규칙

- `rig`와 기존 레이어의 움직임은 시작과 끝이 기본값이어야 한다. 아니면 Idle로 돌아올 때 튀므로 거부한다.
- 기존 레이어를 숨기고 대체 그림을 쓰는 경우(`body.opacity: 0`)에는 자동 검사가 없다. 첫 그림과 끝 그림이 Idle과 이어지는지 `render.py` 출력으로 확인한다.
- 물건은 완전히 가려진 동안에만 나타나고 사라지게 한다.
- 앞뒤 전환(`z`)은 테이블과 겹치지 않는 순간에 한다.
- 쥔 물건은 손의 자식으로 두고, 손가락(물건 앞)과 손바닥(물건 뒤)을 나눈다.
- 그림을 늘이거나 비트는 기능은 없다. 팔이 앞으로 나오는 원근은 자세별 그림을 따로 넣고 `opacity`로 바꾼다.

## 샘플

| 샘플 | 내용 |
| --- | --- |
| `samples/idle` | 현재 자연 Idle(24초 반복). manifest의 `naturalProfile`에서 `idle_sample.py`가 만들며 `?idle=natural`과 같은 화면이 나온다 |
| `samples/greet` | 현재 원화만 쓰는 1회 동작. 고개 기울임, 눈웃음, 작은 손 흔들기 |

호흡, 머리카락, 눈 깜빡임은 엔진이 항상 더하므로 적지 않는다.

검사: `python scripts/action_pack/check.py` (잘못된 zip 거부, 파츠 연결과 테이블 가림, 재생·정지·1회 종료, 화면 폭).
