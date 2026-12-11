# WO-B02-0002 REV.00 — Gate B

승인 Gate A 기준 `aa52a7de8954fb8e926b6980c6177a6cbf1cfed4`. 작업 전 로컬·원격 `beta`가 일치했고 작업 트리는 깨끗했다. Profile C, Head Tilt ±4°, Arm/Wrist 1.5×, HF01 및 팔 복원 배경을 기준으로 사용했다. [Gate A 보고서](wo-b02-0001-rev01-report.md) · [기준 해시](gate-b-evidence/baseline-assets.sha256)

## 손가락 원화 감사 및 PoC

기존 Body PNG에는 손바닥, 손톱, 앞쪽 손가락 마디가 한 텍스처 안에 있다. 위쪽의 맞닿은 두 손가락과 뒤쪽 접힌 손가락은 서로 가려져 있고, 가려진 관절·손톱의 단독 픽셀은 확보돼 있지 않다. 가시성이 높은 앞쪽 손가락의 끝마디로 범위를 제한했다. 관절은 스테이지 (989,831)이며, 그림의 황색 띠가 가중치 영역, 청록 점이 피벗이다. 커프와 손목은 기존 Arm/Wrist에 연결되며 손가락 웨이트는 손바닥까지 닿지 않는다. [원화·관절 표시](gate-b-evidence/finger-audit.png)

| 옵션 | 검토 결과 |
| --- | --- |
| A · 끝부분 단순 워프 | 이동은 가능하지만 관절 중심과 거리 보존 조건을 직접 제공하지 않아 채택하지 않았다. |
| B · 가중 관절 회전 | 채택. 기존 메시의 일부 셀만 촘촘하게 나누고 이웃 셀과 같은 경계를 사용했다. 피벗 위에서 최대 0.065rad(약 3.72°) 회전한다. 기존 손목·팔꿈치 변환 전에 적용해 손짓을 따라간다. |
| C · 별도 분리와 큰 관절 운동 | **BLOCKED**. 맞닿은 손가락이 분리될 때 드러나는 원화가 없다. 현행 PoC에서는 해부학적 구조와 손가락 개수를 그대로 보존했다. |

통제된 같은 카메라의 손가락 단독 검사에서 끝마디 ROI는 225픽셀이 변했고 손바닥 표본은 0이었다. 중립으로 돌아온 뒤 같은 검수 모드의 시작 프레임과 픽셀이 일치했다. 확대에서 손톱과 겹친 경계를 검토했다. 이 데모는 작은 굽힘 범위만 검증했고, 큰 개폐나 숨은 손가락의 움직임은 평가하지 않았다. [정지 확대·픽셀 검사](gate-b-evidence/finger-pose.png)

## 헤어 후행

승인된 Head Tilt 각도를 목표값으로 사용한다. 감쇠 스프링의 지연 각도와 현재 머리 각도의 차이만 끝부분에 더한다. 뿌리의 기존 머리 변환 및 Idle Hair Sway를 유지하고, 파츠별 위치 가중치로 후행량을 늘린다. 앞머리 0.42, 옆머리 1.00, 뒷머리 0.78이다. 두상 장식이 있는 뿌리 구간, 목 헤드폰과 HF01 가닥은 후행 변형에서 보호한다. [두 물리 후보 감쇠 곡선](gate-b-evidence/spring-curves.png) · [원시 브라우저 샘플](gate-b-evidence/spring-trace.json)

| 프리셋 | 강성 / 감쇠 | 레이어 Weight 이전 최대 변위 | 머리 정지(7.00초) 이후 0.15px 초과 마지막 표본 |
| --- | ---: | ---: | ---: |
| Damped | 42 / 9 | 5.5px | 7.66초 |
| Quick | 77 / 15 | 4.5px | 7.27초 |

고개 시작은 2.80초이며, 두 후보의 후행 성분이 0.15px를 넘은 시각은 2.85초였다. 짧은 정지 뒤에도 반응이 읽히는 Damped를 검토 기본값으로 선정했다. 각 샘플은 렌더 FPS와 독립적인 1/240초 고정 간격으로 적분하며, 같은 시각은 같은 커브를 읽는다. 10초 루프 경계에서 후행 오프셋은 0으로 돌아간다. 중첩 시험의 격리 렌더에서 뿌리 표본은 0픽셀, 끝부분은 4,794픽셀이 바뀌었다.

소매 후행은 **DEFERRED**다. 현재 얇은 반투명 커프와 피부가 동일 Body PNG의 픽셀에 겹쳐 있다. 소매만 지연시키려면 커프 아래 피부와 분리된 천이 필요하고, 이번 검증에는 승인된 손목 경계를 유지했다.

## Production 검증

- **G01–G02, G15–G16 PASS.** Production Build 성공. Gate B OFF에서 Desktop과 Mobile 에뮬레이션의 Idle, Head, Arm, Both 및 B0.1 복귀를 기준 앱과 같은 시각·강도·눈 상태로 비교했다. 40쌍 모두 픽셀 차이 0. 전 모드 Mobile 에뮬레이션에서 가로 오버플로 0.
- **G03–G06 기술 검증.** 가시 손끝의 특징점은 원화 기준 최대 2.17px 움직였고 피벗까지 추정 반경은 최대 0.45% 달랐다. 손목과 함께 움직일 때도 관절에 부착됐다. 확대 영상에서 손가락의 보이는 개수와 겹침은 유지됐고 새 틈은 관찰되지 않았다. 같은 세분화 메시의 중립 포즈는 픽셀 차이 0으로 돌아왔다. Gate A OFF에서는 기준 메시를 사용한다. [실제 손가락 확대](gate-b-evidence/finger.mp4) · [팔과 함께 굽히기](gate-b-evidence/arm-finger.mp4) · [손끝 궤적](gate-b-evidence/finger-trajectory.json)
- **G07–G12 기술 검증.** 머리가 움직이기 시작한 2.80초에는 끝부분 포즈 비교에서 채널 차이 2 초과 픽셀 0, 2.85초에는 512였다. 7.20초에도 후행이 남았다. 좌우 최대 머리 자세의 OPEN/HALF/CLOSED에서 HF01 가닥과 목 헤드폰 표본은 Gate A와 픽셀 차이 0이었다. 승인 팔 복원 배경의 SHA도 동일했다. [두 헤어 후보 실렌더 프레임](gate-b-evidence/spring-comparison.png) · [Gate A와 헤어 후행 확대 영상](gate-b-evidence/hair-follow.mp4) · [보호 영역 측정](gate-b-evidence/hair-protection.json)
- **G13–G14, G18 PASS.** 다섯 실험 모드에서 배경·테이블과 테이블에 닿은 반대쪽 손의 비교는 모두 0픽셀이었다. 같은 시각의 세 번째 루프와 첫 번째 루프 포즈도 차이 0이었다. Combined 영상은 실제 WebGL2 **33.42초**(장면 시간 33.62초)이며 완전한 자동 블링크 9회를 확인했다. [장시간 실렌더](gate-b-evidence/combined.mp4) · [Gate A와 Gate B 나란히 비교](gate-b-evidence/gate-a-vs-gate-b.mp4) · [QA JSON](gate-b-evidence/qa.json)

### G17 성능 비교

| 녹화 OFF | 평균 FPS | P95 프레임 시간 | 텍스처 / 예상 메모리 |
| --- | ---: | ---: | ---: |
| baseline | 34.34 | 50.00 ms | 11 / 20.87 MiB |
| gate-b-off | 34.53 | 50.00 ms | 11 / 20.87 MiB |
| gate-b-combined | 34.40 | 50.04 ms | 11 / 20.87 MiB |

동일 Desktop Chromium/SwiftShader로 녹화 없이 6초씩 두 번, 두 번째는 순서를 뒤집었다. 표는 중앙값이며 텍스처 수·예상 GPU 메모리의 증가와 유의미한 저하는 관찰되지 않았다. 이전 Gate A 실험 성능 기록은 원본 보고서에 보존했다. [성능 원자료](gate-b-evidence/performance.json)


## UAT

기존 `?articulation=both`가 Gate A 비교이며, Gate B 플래그는 모두 선택 사항이다.

| 모드 | URL 쿼리 |
| --- | --- |
| Finger Only | `?gateb=finger` |
| Hair Follow-through Only | `?gateb=hair` |
| Head + Hair | `?gateb=head-hair` |
| Arm + Wrist + Finger | `?gateb=arm-finger` |
| Gate B Combined | `?gateb=combined` |

헤어 모드에 `&spring=quick`을 붙이면 비교 프리셋을 로드한다. [패키지 manifest](../../public/parts/manifest.json)에 관절·메시 박스·타이밍·가중치·스프링을 넣었다. 기존 원화·PNG 등 비-manifest 파일 38개의 SHA가 일치했다. 재현은 두 Production 빌드를 각 포트에 띄우고 `PYTHONPATH=work/python python3 scripts/wo3/check_b02_gateb.py <baseline> <current>`를 실행한다. 녹화와 성능은 `--record`와 `--performance`를 별도로 사용한다.

**보류 항목.** Head Nod는 기존 **BLOCKED**, 소매는 **DEFERRED**, 하드웨어 GPU와 물리 모바일은 **NOT RUN**, G19 최종 시각 품질과 Gate C는 PO 승인 대기다.
