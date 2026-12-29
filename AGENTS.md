# PKPilot0023 에이전트 가이드

**새 동작을 만들거나 고칠 때는 [작업 순서](docs/standard/workflow.md)를 먼저 읽고 그 순서대로 한다.** Claude, Codex 등 모든 에이전트에 똑같이 적용한다.

## 원화 표기: 참고용인지 엔진 파츠인지

받은 그림은 모두 `sources/<캐릭터>/art.json`에 적는다. 예: [`sources/hyangdani/art.json`](sources/hyangdani/art.json)

| `use` | 뜻 |
| --- | --- |
| `reference` | 위치·색·모양을 맞추는 참고용. 엔진에 들어가지 않는다 |
| `part` | 엔진 레이어가 되는 그림 |
| `both` | 기준 그림이면서 일부를 잘라 엔진에도 쓴다 |

- `layers`: 이 그림으로 만드는 엔진 레이어 이름. `reference`는 빈 목록이다.
- `region`: 그림 전체가 아니라 일부만 쓸 때 레이어별 영역 `[x, y, w, h]`. 예: 눈 그림은 전신으로 받아 위치를 맞추고 눈만 쓴다.
- `note`: 어디에 쓰는지 한 줄.
- `pending`: 요청했지만 아직 받지 않은 그림. 받으면 `art`로 옮기고, 대신하는 옛 그림은 `reference`로 바꾸거나 뺀다.

`use`가 `reference`인 그림을 레이어로 만들거나 `layers`가 실제 결과와 다르면 가공 스크립트가 멈춘다.

## 새 동작은 뼈대부터

새 동작은 **뼈대 영상을 먼저 만들어 PO의 확인을 받는다.** 확인받기 전에는 원화를 의뢰하거나 조립하지 않는다. 순서는 [다음 액션](docs/standard/next-action.md)을 따른다.

## 그림을 요청할 때

1. 요청서를 쓰기 전에 `art.json`의 `pending`에 파일명, `use`, `layers`, `region`을 적는다.
2. 요청서의 파일 표에 **용도**(참고용 / 엔진 파츠)와 **실제로 쓰는 부분**을 적는다. 전신으로 받는 이유가 위치 맞추기면 그렇게 쓴다.
3. 함께 올리는 참고 그림은 파일명을 `ref_`로 시작한다.
4. 파츠는 다른 레이어 모양대로 자르지 않고 온전히, 넉넉히 겹치게 받는다. 앞뒤 순서와 마스크는 이쪽에서 처리한다. 비치는 천은 불투명하게 받고 투명도는 조립할 때 넣는다.
5. 의뢰 글은 드라이브 `messages`에 남기고, 입력 그림과 지시문은 담당 엔지니어가 크롬에서 제미나이에 직접 보낸다. 방법은 [원화 의뢰](docs/standard/gemini-art-contract.md)를 따른다. 크롬을 쓸 수 없으면 입력 그림을 zip으로 **세션에서** Human Office(PO)에게 준다.
6. **한 번에 한 장 작업만** 전달하고, 검사가 끝나면 다음 작업을 준다. 세션에서는 매번 아래 대시보드로 보고한다.

   ```text
   업무 리스트
   1. 이번 턴 업무
   2. 잔여 리스트

   유저가 할 일
   1. 이미지: zip의 <폴더> / <파일 이름, 첨부 순서대로>
   2. 제미나이 전달 프롬프트: (두세 줄) 첨부 순서, 읽을 의뢰 번호, 만들 파일 하나, 저장할 폴더, 끝나고 할 일
   ```

7. 파츠가 많은 액션은 `parts-<액션>.json`에 구간별로 나눠 적고, 의뢰 전과 받은 뒤에 `python scripts/characters/check_art.py`로 섞임을 검사한다.

## 표준 문서

**화면으로 확인하거나 조합을 만들 때는 [모션 스튜디오](docs/standard/studio.md)를 먼저 읽는다.**

[작업 순서](docs/standard/workflow.md) · [Manifest](docs/standard/manifest.md) · [원화 의뢰](docs/standard/gemini-art-contract.md) · [원화 처리와 확인](docs/standard/asset-pipeline.md) · [다음 액션](docs/standard/next-action.md) · [배포](docs/deployment-guide.md)

배포 전에는 원화 처리 문서의 **확대 확인**을 빠짐없이 한다.

## 폴더

- `engine/`: 구동 엔진. 캐릭터 이름이나 그림 경로를 넣지 않는다.
- `assets/characters/<캐릭터>/<동작>/`: 엔진이 읽는 완성 파츠와 manifest. 폴더를 넣으면 스튜디오 포즈 목록에 저절로 나온다. 여기 `layers`는 모두 엔진 파츠이고, `reference`만 검사용 참고 그림이다.
- `assets/background/<배경>/`: 배경
- `assets/scenes/<조합>.json`: 배경, 캐릭터, 자리와 크기를 묶은 예시 조합
- `scripts/motion/`: 받은 그림 비교, 확대 시트, 확인용 영상
- `sources/<캐릭터>/`: 원화와 `art.json`. 제미나이 원본 PNG는 용량 때문에 Git에 넣지 않는다.
- 다른 사이트에는 `npm run export -- --character <이름> --to <경로>`로만 보낸다. 받은 쪽 사본은 고치지 않는다.

`main`에 병합하면 GitHub Pages에 공개된다. 병합과 배포는 승인을 받고 한다.
