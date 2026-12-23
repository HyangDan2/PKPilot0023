# 승인 B 원화 · 들고 있는 손과 전완 분리

기준은 Gate B 커밋 `697030a`이다. 화면 오른쪽의 들고 있는 손과 노출된 전완을 기존 body PNG에서 잘라냈다. 컷은 반투명 소매가 시작되는 커프 상단을 따라간다. 피부와 커프가 겹친 부분 및 테이블에 얹은 손은 body 쪽에 남겼다. 승인 마스터와 기존 body PNG는 그대로 사용한다. [분리된 원화 확대](raised-arm-evidence/separated-artwork.png)

## 동작

앱 주소에 `?gesture=1`을 붙이면 기존 WebGL2 렌더러에서 실험을 실행한다. 임시 프레임버퍼에서 두 PNG의 RGBA를 읽어 하나의 body 텍스처에 조립한다. 같은 연속 메시 위에서 움직임을 커프 쪽으로 부드럽게 줄인다. 손가락 별 관절이나 피부와 소매의 별도 움직임은 이 실험의 검증 범위 밖이다.

## 검증

- `python3 scripts/wo3/split_raised_arm.py`에서 원래 body PNG와 파츠 합성의 가시 RGBA 차이 0. 손·전완 파츠에 알파가 있는 픽셀은 22,646개다.
- Chromium WebGL2, Desktop 1440×900, DPR 1에서 호흡과 헤어를 끄고 눈을 고정했다. 정지 화면의 기존 body와 분리 파츠 합성을 비교하니 820×744 렌더 버퍼에서 40픽셀이 달랐고 최대 채널 차이는 2/255였다.
- 손짓 양 끝을 비교해 손의 특징점 이동 중앙값 5.77px를 확인했다. 손·전완 주변의 검사 영역 밖에서 달라진 픽셀은 0이었으며 커프 바로 아래 검사 영역에서는 1픽셀이 달랐다.
- 손목 확대에서 두 방향의 최대 변위와 중립 상태를 비교했다. 눈에 띄는 단절이나 커프 앞의 빈 틈은 관찰되지 않았다. 이 검증은 작은 손짓의 범위에 해당한다.
- TypeScript 및 Production 빌드 PASS. 브라우저 오류 0.

[실제 WebGL2 녹화](raised-arm-evidence/gesture.mp4) · [손목 확대 비교](raised-arm-evidence/webgl-wrist.png) · [측정 JSON](raised-arm-evidence/webgl-check.json)
