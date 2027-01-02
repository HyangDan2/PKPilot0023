# 배포 가이드: 다른 사이트에서 향단이 쓰기

실제 적용 예는 AGPilot0009(Forest)이다.

## 1. 내보내기

PKPilot0023에서 변경을 커밋한 뒤 실행한다. 커밋하지 않은 변경이 있으면 멈춘다.

```bash
npm run export -- --character hyangdani --to ../AGPilot0009
```

대상 사이트에 `src/hyangdan/` 폴더가 있어야 한다. 들어가는 것:

| 위치 | 내용 |
| --- | --- |
| `src/hyangdan/engine/` | 엔진 |
| `public/hyangdan/` | 목록과 캐릭터 파일 |
| `src/hyangdan/SOURCE.json` | 원본 커밋과 파일 해시 |

**받은 쪽 사본은 고치지 않는다.** 필요한 변경은 여기서 하고 다시 내보낸다. 배경은 내보내지 않는다.

## 2. 화면에 붙이기

```js
import { openLibrary } from './engine/library.ts';
import { IdleScene } from './engine/renderer.ts';
import { createBlink } from './engine/blink.ts';

const library = await openLibrary(new URL('/my-site/hyangdan/', location.origin)); // '/'로 끝나야 한다
const { artwork, action } = await library.load({ character: 'hyangdani', background: null });
const scene = IdleScene.create(canvas, artwork, { action });
scene.view = [280, 90, 1160, 2000];   // 캔버스와 같은 비율
scene.breath = scene.hair = 1;
if (action) scene.actionTime = 0;
const blink = createBlink(scene, artwork.manifest.rig.blink);
scene.onFrame = (t) => blink.update(t);
new ResizeObserver(() => scene.resize()).observe(canvas);
scene.resize();
scene.start();
```

- 닫을 때는 `scene.stop()`, 다시 열 때는 `resize()`와 `start()`. 장면은 한 번만 만들어 다시 쓴다.
- 같은 캔버스에 다른 장면을 만들 때는 기존 장면의 `scene.release()`를 먼저 호출한다. 해당 장면의 GPU 자원을 해제하고 WebGL 컨텍스트는 유지한다. 해제한 장면을 다시 시작하지 않는다.
- 완전히 버릴 때만 `scene.dispose()`. 그 캔버스는 다시 쓸 수 없다.
- WebGL2가 없거나 그림이 없으면 오류를 던진다. 받아서 대체 그림을 보여 준다.
- TypeScript를 처리하는 번들러(Vite 등)가 필요하다.

**화면 틀:** 캔버스 비율과 `scene.view` 비율을 맞춘다. 틀 가장자리가 화면 안에 보이면 옷이 일자로 잘려 보인다. 아래쪽은 화면이나 입력칸 밖까지 내린다.

## 3. Forest 업데이트

1. 이 저장소에서 수정, [확대 확인](standard/asset-pipeline.md#4-확인-배포-전에-반드시), 커밋
2. 내보내기
3. Forest에서 `npm test`와 `npm run build`. 해시 시험이 사본의 변경을 잡는다
4. PC, 휴대폰, 태블릿 크기에서 대화 화면 확인
5. 커밋, push, **배포 승인**
6. 서버에서 현재 `dist/`와 커밋을 보관하고, 새 커밋으로 바꾼 뒤 빌드. 화면 파일만 바뀌면 서비스를 재시작하지 않는다
7. 운영 주소에서 직접 입장해 대화 화면을 확대해 확인

## 4. 되돌리기

보관한 `dist/`를 제자리에 놓고 이전 커밋으로 돌린다. 저장소에서는 해당 커밋을 revert한다. 서버 데이터는 바뀌지 않는다.

## 5. 이 저장소의 공개 페이지

`main`에 병합하면 GitHub Pages에 자동으로 배포된다. 병합 전에 승인을 받는다.
