# site-monitoring-system

건설·터널 현장을 하나의 웹 콘솔에서 통합 관제하는 시스템. **IP 카메라 실시간 스트리밍 · 구내방송(PA) · 굴착 진행 관제**를 맵 기반 UI로 묶었다. 백엔드 2종(Python/aiohttp)과 프론트엔드 1종(Vue 2 멀티앱)으로 구성된 실제 운영 시스템을 포트폴리오용으로 추출·정리한 것이다.

> 원본은 여러 사설 저장소로 나뉘어 동작하던 4개 레포(백엔드 2 + 프론트 1 + 프론트의 옛 스냅샷 1)였다. 여기서는 동작 관계가 드러나도록 하나의 시스템으로 묶고, 민감정보(인증서·시크릿·사설 IP·고객/회사 식별자)를 **전부 제거**한 뒤 핵심 소스만 추렸다.

## 구성 한눈에

폴더는 서비스 경계로 나뉘어 있지만, 하나의 관제 시스템이다. 각 폴더를 열지 않아도 아래로 전체가 파악된다.

- 🎥 **[`ipcam-stream-server`](./ipcam-stream-server)** — Python/aiohttp. IP 카메라 RTSP를 **FFmpeg로 HLS 변환**해 브라우저에서 볼 수 있게 중계.
- 📢 **[`pa-server`](./pa-server)** — Python/aiohttp. **구내방송(PA)** 예약·그룹·온에어 관리 + 방송 프로세스 watchdog. 상태는 Redis 영속화.
- 🗺️ **[`console-frontend`](./console-frontend)** — Vue 2 멀티앱(pasystem·map·moisystem·progress). **maptalks 맵 위에서 영상·방송·굴착 진행을 WebSocket 실시간**으로 통합 관제.

**핵심 역량**: 멀티서비스 아키텍처 설계 · RTSP→HLS 실시간 트랜스코딩 · WebSocket 실시간 동기화 · 맵 기반 대시보드(maptalks) · Redis 상태 관리 · 비동기(aiohttp) 백엔드.

> 💡 화면 캡처를 넣으면 어필이 크게 올라간다. `docs/` 폴더를 만들어 맵 관제·방송·진행 화면 스크린샷(또는 짧은 GIF)을 추가하고 이 자리에서 참조하는 것을 권장.

## 시스템 구성

```
                          ┌──────────────────────────────┐
                          │   console-frontend (Vue 2)    │
                          │   하나의 웹 관제 콘솔 = 4개 앱   │
                          │                               │
      HLS 영상 ────────────▶  pasystem   구내방송 제어      │
   (IP캠 스트림)            │  map        맵 시각화(maptalks)│
                          │  moisystem  영상 그리드/플레이어 │
      WebSocket 실시간 ─────▶  progress   굴착 진행 관제      │
                          └───────▲───────────────▲────────┘
                                  │               │
                    HLS(m3u8/ts)  │   REST/WS      │  REST/WS
                                  │               │
              ┌───────────────────┴──┐    ┌───────┴──────────────────┐
              │  ipcam-stream-server  │    │       pa-server          │
              │  Python · aiohttp     │    │  Python · aiohttp        │
              │  RTSP ─FFmpeg▶ HLS     │    │  구내방송·예약·스케줄러     │
              │  + Redis 스트림 캐시    │    │  + Redis 상태 저장         │
              └───────────┬───────────┘    └───────────┬──────────────┘
                          │                            │
                    IP 카메라(RTSP)              방송 장비 / 스피커
```

## 왜 만들었나

현장 관제에 필요한 세 가지 — **영상(누가 어디 있나)**, **음성(현장에 방송)**, **진척(굴착이 어디까지)** — 은 보통 서로 다른 벤더 장비와 프로토콜로 흩어져 있다. 이 시스템은 그 셋을 하나의 맵 위에 올려 한 화면에서 보고 조작할 수 있게 통합했다.

- RTSP 카메라는 브라우저에서 직접 못 트니 **HLS로 트랜스코딩**하는 중계 서버가 필요했고,
- 방송 장비는 예약·그룹·온에어 상태를 **서버가 관리**해야 했으며,
- 굴착 진행은 발파/작업/터널 구간을 **실시간(WebSocket)으로 맵에 반영**해야 했다.

각 백엔드는 독립적으로 동작하되, 프론트 콘솔이 이들을 하나의 운영 화면으로 통합한다.

## 구성 요소

| 구성 요소 | 스택 | 역할 | 상세 |
|---|---|---|---|
| [`pa-server`](./pa-server) | Python · aiohttp · Redis · APScheduler | 구내방송(PA) 서버 — 방송 예약·그룹·온에어·플레이리스트, 방송 프로세스 감시 | [README](./pa-server/README.md) |
| [`ipcam-stream-server`](./ipcam-stream-server) | Python · aiohttp · FFmpeg · Redis · nginx | IP캠 RTSP→HLS 트랜스코딩 중계, 스트림 세션·클라이언트 관리 | [README](./ipcam-stream-server/README.md) |
| [`console-frontend`](./console-frontend) | Vue 2 · Vuex · maptalks · HLS.js · WebSocket | 통합 웹 콘솔 = 4개 Vue 앱(pasystem·map·moisystem·progress) | [README](./console-frontend/README.md) |

> **progress 중복 정리**: 원본에는 굴착 진행 관제 프론트가 독립 레포로도 존재했으나, `console-frontend/progress`(git 이력이 살아있는 정본)와 약 95% 동일한 옛 스냅샷이었다. 여기서는 정본만 남기고 스냅샷은 제외했다.

## 데이터 흐름

1. **영상**: IP 카메라(RTSP) → `ipcam-stream-server`가 FFmpeg로 HLS(m3u8/ts) 변환 → nginx가 정적 서빙 → 프론트 `moisystem`/`map`이 HLS.js로 재생.
2. **음성**: 프론트 `pasystem`에서 방송 요청 → `pa-server`가 대상 그룹/스피커로 방송 프로세스 실행 → 스케줄러가 방송 종료를 감시하고 상태를 되돌림. 예약 방송은 APScheduler 크론으로 실행.
3. **진척**: 현장 이벤트(발파·작업·구간 갱신)가 WebSocket으로 `progress`에 push → maptalks 맵과 Vuex 상태에 실시간 반영.
4. **상태 저장**: 두 백엔드 모두 Redis를 세션/상태 저장소로 사용(도메인별 논리 DB 분리, JSON 직렬화).

## 기술 스택

- **백엔드**: Python 3, aiohttp(비동기 웹서버), Redis, APScheduler, FFmpeg, nginx
- **프론트엔드**: Vue 2.6, Vue Router, Vuex, Axios, maptalks(맵), HLS.js(영상), WebSocket, SweetAlert2
- **실시간**: WebSocket(진행/상태 push), HLS(영상 스트리밍)

## 원본 대비 변경점

포트폴리오 공개를 위해 민감정보를 전부 제거하고 핵심 구조만 남겼다.

- **인증서/키 제거**: `pa-server`의 SSL 개인키·인증서(`*.key`/`*.crt`/`*.csr` 6종)와 관련 파일 전부 미포함. HTTPS는 env로 지정된 인증서가 있을 때만 활성화되도록 코드 변경.
- **바이너리 제거(단, 서드파티 배포판은 유지)**: 자체 제작 네이티브 방송 실행 바이너리(`*.dll`/`*.pdb`), 미디어 blob, `map`에 벤더링돼 있던 maptalks 라이브러리 사본, 프론트 이미지 에셋(`node_modules`/`dist` 포함)은 제외. 다만 `pa-server/external_tool/`의 서드파티 공개 설치기(Redis·Voicemeeter·VC++ 재배포)는 배포 환경을 드러내기 위해 그대로 포함(벤더 공개물, 민감정보 없음).
- **사설 IP/URL → env·placeholder**: 하드코딩된 외부/내부 IP, 포트, API·WS·콘솔 호스트, RTSP 경로, HLS 출력 경로를 모두 환경 변수 또는 `YOUR_*` placeholder로 치환. `nginx.conf`의 서빙 경로도 placeholder화.
- **고객/회사 식별자 제거**: 소스 헤더의 회사 저작권/로고 배너 제거, 제품·현장 식별 코드(예: 고객 전용 제품 kind)를 범용 명칭(`SITE_BEACON` 등)으로 익명화, 내부 git 원격·내부 제품명 삭제.
- **모의 자격증명 제거**: 프론트 예시 데이터의 계정/UUID/hub/MAC/비밀번호 등은 `REDACTED`/`mock-*`/`YOUR_*`로 대체.
- **핵심 소스만 추출**: 프론트는 앱별로 스캐폴딩 + 서비스 계층 + 대표 컴포넌트 5~8개만 남겨 경량화(전체 30여 개 컴포넌트의 롱테일은 제외). 백엔드는 RTSP→HLS·방송·예약·스케줄러 핵심 모듈만.

## 주의

- **실행 가능한 완성본이 아니다.** 아키텍처와 구현 패턴을 보여주기 위한 추출본으로, 실제 구동에는 인증서·환경 변수·장비(카메라/방송 하드웨어)·벤더 라이브러리 설치가 추가로 필요하다.
- 각 구성 요소의 실행 요건과 환경 변수는 하위 README를 참조.
- 남아있는 `127.0.0.1`/`0.0.0.0`/`8.8.8.8`은 각각 로컬 개발 기본값·바인드 주소·공개 DNS로, 민감정보가 아니며 env로 override 가능하다.
