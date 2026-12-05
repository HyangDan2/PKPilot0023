# GitHub Pages 배포 — 남은 사용자 작업

PKPilot0023은 정적 빌드(`dist/`, `base: './'`)라 GitHub Pages 하위 경로에서 그대로 동작합니다.
다만 이 저장소를 푸시·배포하려면 아래 두 가지가 사용자 계정 쪽에서 먼저 되어 있어야 합니다.

## 1. 저장소를 Pickle GitHub App 설치 범위에 추가

`HyangDan2/PKPilot0023`은 2026-12-05 08:17(KST)에 생성되어, 현재 Pickle GitHub App 설치
(installation id `179718766`, 선택 저장소 25개)에 포함되어 있지 않습니다. 그래서 푸시가
`403 ... denied to HyangDan2` / `Resource not accessible by integration`으로 거부됩니다.

- https://github.com/settings/installations/179718766 → **Configure** → Repository access 에서
  `PKPilot0023` 추가 → Save
- 또는 https://github.com/apps/pickle/installations/new 에서 저장소 선택

추가 후 이 저장소에서:

```bash
git push -u origin main
```

## 2. 워크플로 파일 올리기 (workflows 권한)

이 App 설치 권한에는 `workflows` 스코프가 없어 `.github/workflows/*`를 푸시할 수 없습니다.
그래서 커밋에는 워크플로를 `docs/ci/deploy-workflow.yml.txt`로 넣어 두었습니다. 저장소에
Actions로 Pages를 배포하려면 아래 중 하나를 하면 됩니다.

- GitHub 웹에서 **Add file → Create new file** 로 `.github/workflows/deploy.yml`을 만들고
  `docs/ci/deploy-workflow.yml.txt` 내용을 그대로 붙여넣기 (권장)
- 또는 `workflows` 스코프가 있는 토큰으로 `git add .github/workflows/deploy.yml && git commit && git push`

## 3. Pages 소스 설정

저장소 **Settings → Pages → Build and deployment → Source: GitHub Actions** 로 한 번 지정하면,
이후 `main` 푸시마다 `deploy.yml`이 빌드·배포합니다. 배포 주소는
`https://hyangdan2.github.io/PKPilot0023/` 입니다.
