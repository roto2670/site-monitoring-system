# Console Frontend — 통합 현장 관제 시스템 웹 콘솔

터널 굴착 현장의 방송·영상·위치·굴착 진행을 하나의 웹 콘솔에서 통합 관제하는 프론트엔드입니다.
서로 독립 배포되는 **4개의 Vue 2 앱**으로 구성되며, 각 앱은 관제 콘솔(백엔드) 위에 iframe/개별 화면으로 얹혀 실시간 데이터를 시각화합니다.

## 왜 만들었나

터널 현장은 성격이 다른 여러 도메인(구내방송, CCTV/IP캠 영상, 인원·장비 위치, 발파·굴착 진행)을 동시에 감시해야 합니다.
이를 하나의 거대한 SPA로 묶으면 배포·장애 격리·화면 재사용이 어렵기 때문에, **도메인별로 독립된 Vue CLI 앱**으로 쪼개고
공통 스택(maptalks 맵 / WebSocket 실시간 채널 / HLS 영상 / Vuex 상태)을 각 앱이 재사용하는 구조로 만들었습니다.
관제 콘솔 화면에서 필요한 앱만 골라 임베드할 수 있고, 한 앱이 죽어도 나머지는 살아 있습니다.

## 요구 사항

- 현장 이벤트(방송 On-Air, 장비 이동, 발파 상태, 작업 진행)를 **폴링이 아닌 push(WebSocket)** 로 실시간 반영
- 지도 위에 base point / 터널 / 발파 / 작업 / 스피커 / 비콘을 좌표 기반으로 시각화 (maptalks ImageLayer + 커스텀 오버레이)
- IP 카메라 라이브 영상을 브라우저에서 재생 (HLS.js) 하고 그리드/풀스크린 전환
- 운영자가 화면 배치를 직접 바꾸는 draggable 대시보드
- 콘솔/WebSocket 호스트는 배포 환경마다 다르므로 **설정으로 분리** (하드코딩 금지)

## 구조

`component/<name>/` 형태로 4개 앱을 나란히 둡니다. 각 앱은 `src/`(main·router·store·App·services·components/views) + `package.json`로 자기완결적입니다.

| 앱 | 도메인 | 핵심 역할 | 주 스택 |
|---|---|---|---|
| `pasystem` | PA / 구내방송 | 존(zone)·그룹 편성, 예약 방송, On-Air 제어, 재생목록 | Vuex, WebSocket, maptalks |
| `map` | 맵 시각화 | 현장 지도 위 base point·터널·발파·스피커·비콘 오버레이, 비콘 위치 탐지 | maptalks, WebSocket, HLS.js |
| `moisystem` | MOI / 영상 | IP캠 라이브 영상 그리드, 풀스크린/그리드 전환, draggable 배치 | HLS.js, vuedraggable, WebSocket |
| `progress` | 굴착 진행 관제 | base point·터널·발파·작업 등록/조회, 실시간 진행 상태, 지도 연동 (**캐노니컬 컴포넌트**) | maptalks, WebSocket, Vuex |

공통 스택은 4개 앱에 걸쳐 반복됩니다.
- **maptalks** — `pasystem` / `map` / `progress`가 동일 패턴의 ImageLayer + 커스텀 마커/오버레이로 현장 좌표를 그림
- **WebSocket** — 모든 앱이 `services/websocket.js`의 `SocketClient`(subscribe/이벤트 라우팅)로 실시간 리스트 갱신
- **HLS.js** — `map` / `moisystem`이 IP캠 스트림을 `<video>`에 물려 재생

## 핵심 설계

- **실시간 채널 추상화** — `services/websocket.js`의 `SocketClient`가 요청 큐잉, request-id 기반 응답 매칭(`_handleResponse`), 이벤트 타입별 구독 핸들러 라우팅(`_handleEvent` → `updateXxxList`)을 캡슐화. 앱은 이벤트 타입만 등록하면 되고 소켓 재연결/큐 관리는 신경 쓰지 않습니다.
- **정규화된 상태 계층** — Vuex store가 도메인 리스트(base point / tunnel / blast / work / ipcam 등)를 보관하고, WebSocket 이벤트가 오면 mutation으로 갱신 → 화면은 getter를 구독해 반응형 렌더.
- **맵 시각화** — maptalks `ImageLayer`에 현장 도면을 깔고 좌표계를 맞춘 뒤, 도메인 객체를 커스텀 심볼/오버레이로 렌더. 클릭 시 InfoWindow(BasePointInfo·TunnelInfo·BlastInfo·WorkInfo)로 상세를 띄웁니다.
- **HLS 영상 임베딩** — IP캠 스트림 URL을 HLS.js로 attach, 브라우저 네이티브 미지원 시 MSE 폴백. 그리드↔풀스크린 전환 시 인스턴스를 정리해 메모리 누수 방지.
- **draggable 관제 UI** — `moisystem`은 vuedraggable로 운영자가 카메라 타일 위치를 직접 재배치.
- **환경 분리** — 콘솔 URL·WebSocket 호스트는 `window.CONSTANTS`(services/constants.js)에 모으고 배포 환경 값으로 주입. 소스에는 placeholder만 남깁니다.

## 원본 대비 변경점

이 디렉토리는 사내 통합 관제 시스템 프론트엔드에서 **아키텍처와 기술을 보여줄 대표 코어만** 추출·정제한 포트폴리오 버전입니다.

- `node_modules/`, `dist/`, 빌드 산출물 **전부 제외**
- 하드코딩된 사설 IP·호스트·포트(콘솔 URL, WebSocket 호스트, PA/클라우드 엔드포인트 등)를 모두 **placeholder**(`YOUR_CONSOLE_HOST:PORT`, `ws://YOUR_WS_HOST:PORT/ws` 등)로 치환
- mock/sample 데이터의 계정 해시·비밀번호·UUID·MAC 등 **자격증명성 값 전부 REDACTED**
- 회사명·고객사·현장 식별자 및 author 필드 **제네릭화**
- `public/`, `assets/imgs/**`, 벤더링된 `map/src/maptalks/**`(라이브러리 원본+바이너리) 등 **대용량/바이너리 에셋 미포함** (컴포넌트 코드의 import 경로는 구조 파악용으로 그대로 둠)
- 각 앱에서 18~19개 컴포넌트 전체가 아닌 **대표 4~6개**(Main 뷰 + 핵심 도메인 컴포넌트 + services 계층)만 발췌
- 별도 저장소로 존재하던 standalone `progress` 스냅샷(활성 이력 있는 캐노니컬 버전과 ~95% 동일한 구버전)은 중복이라 여기 `progress/`로 **일원화**

## 주의

- 이 스냅샷은 **빌드/실행용이 아니라 코드 열람용**입니다. 에셋 바이너리·벤더 라이브러리·일부 컴포넌트가 빠져 있어 그대로 `npm run serve`가 되지 않습니다.
- 실제 구동에는 각 앱이 기대하는 관제 콘솔(백엔드)·WebSocket 서버가 필요하며, `services/constants.js`의 placeholder를 배포 환경 값으로 채워야 합니다.
- 남아 있는 `127.0.0.1` 값은 명백한 개발용 기본값(`IS_DEV`)일 때만 유지했습니다.
