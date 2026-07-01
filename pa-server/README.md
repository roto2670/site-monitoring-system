# PA Server (구내방송 오디오 서버)

네트워크 스피커를 대상으로 실시간 음성/알람 방송과 예약 방송을 처리하는 비동기 오디오 서버입니다. aiohttp 기반 REST API로 알람 파일 업로드, 라이브 스트리밍, 스피커 그룹 관리, 크론 예약 방송을 제공합니다. 통합 사이트 모니터링 시스템의 한 축으로, IP 카메라 스트리밍 백엔드 및 Vue 웹 콘솔과 함께 동작하며, 방송 상태 변화 이벤트를 상위 콘솔로 전달합니다.

## 왜 만들었나

산업 현장/건물의 관제 콘솔에서 "화면 감시"와 "구내방송"을 하나의 웹 UI로 다루기 위해, 방송 도메인을 독립된 서버로 분리했습니다.

- 콘솔(프론트엔드)은 방송의 세부(스피커 IP, 오디오 캐스트 실행, 예약 스케줄)를 몰라도 되도록 REST 뒤로 캡슐화
- 예약 방송은 서버 재시작에도 살아남아야 하므로 스케줄 상태를 Redis에 영속화
- 한 번에 하나의 방송만 송출되도록 스트림 상태를 단일 지점(in-memory + watchdog)에서 관리
- 방송 시작/종료/실패를 상위 콘솔에 실시간 이벤트로 push 하여 UI 동기화

## 요구 사항

- Python 3.8+
- Redis 3.0+ (스피커 그룹/알람/예약/플레이리스트 영속화)
- 의존 패키지: `pip install -r requirements.txt`
  - `aiohttp`, `aiohttp_cors` — 비동기 웹 서버 + CORS
  - `redis` — 영속화
  - `apscheduler` — 크론 예약 방송
  - `requests` — 상위 콘솔로 이벤트 전송
- (선택) 네트워크 스피커로 오디오를 송출하는 네이티브 캐스트 바이너리. 본 포트폴리오 에디션에는 포함되지 않으며, `PA_ALARM_EXE` / `PA_VOICE_EXE` 등 환경 변수로 경로만 주입하는 형태로 남겨 두었습니다.

## 설정 (환경 변수)

모든 설정은 환경 변수로 주입합니다. `.env.example`를 복사해 사용하세요. 실제 `.env`나 개인 키는 절대 커밋하지 않습니다.

| 변수 | 기본값(placeholder) | 설명 |
|---|---|---|
| `PA_ENV_DEV` | `false` | 개발 모드(DEBUG 로깅) 여부 |
| `PA_SERVER_HOST` | `0.0.0.0` | 바인딩 호스트 |
| `PA_SERVER_PORT` | `5561` | 서비스 포트 |
| `PA_API_SERVER` | `https://localhost:5555` | 이벤트를 push 할 상위 콘솔/카메라 백엔드 주소 |
| `PA_REDIS_HOST` | `127.0.0.1` | Redis 호스트 |
| `PA_REDIS_PORT` | `6379` | Redis 포트 |
| `PA_GROUPS_DB` / `PA_ALARM_LIST_DB` / `PA_SPEAKERS_DB` / `PA_PLAY_LIST_DB` / `PA_RESERVE_DB` | `11`~`15` | 도메인별 Redis 논리 DB 번호 |
| `PA_SSL_CERT` / `PA_SSL_KEY` | `ssl/server.crt` / `ssl/server.key` | TLS 인증서/키 경로. 둘 다 존재할 때만 HTTPS로 기동, 없으면 평문 HTTP |
| `PA_BASE_PATH` / `PA_DIST_PATH` | `cwd` / `dist` | 미디어·로그·SSL 파일이 놓이는 기준 경로 |
| `PA_ALARM_EXE` / `PA_VOICE_EXE` | (경로 placeholder) | 네이티브 오디오 캐스트 바이너리 경로 |
| `PA_PLAYER_START_CMD` / `PA_PLAYER_KILL_CMD` | 빈 문자열 | 로컬 플레이어 기동/종료 커맨드 |

## 구조

```
pa-server/
├── README.md
├── requirements.txt
├── .env.example          # 설정 템플릿 (실제 .env는 커밋 금지)
├── .gitignore
├── external_tool/        # 운영 배포에 필요한 서드파티 번들 (아래 참조)
│   ├── Redis-x64-3.0.504.msi   # Redis 3.0 (Windows) 설치기
│   ├── VoicemeeterSetup.exe     # 가상 오디오 라우팅(가상 오디오 케이블) 설치기
│   ├── vcredist_x86.exe         # MS VC++ 재배포 런타임
│   └── start_player.bat         # 기본 미디어 플레이어 기동 배치
└── src/
    ├── run.py            # aiohttp 진입점. 라우팅 + 서버 lifecycle + 알람/음성 스트리밍 핸들러
    ├── apis.py           # 도메인 로직(알람·그룹·예약·플레이리스트) + 상위 콘솔 이벤트 fan-out
    ├── reserve.py        # APScheduler 크론 예약 방송 엔진 (Redis 영속 캐시)
    ├── scheduler.py      # 방송 프로세스 watchdog (5초 주기 생존 확인 → 종료 시 정리·통지)
    ├── rdb_helper.py     # Redis 영속화 헬퍼 (도메인별 논리 DB, JSON 값)
    ├── cache.py          # 현재 활성 방송 상태(프로세스 핸들·메타)를 담는 in-memory 스토어
    ├── constant.py       # 환경 변수 기반 설정 + cast type/상태 enum
    └── _http.py          # aiohttp 기반 얇은 비동기 HTTP 클라이언트 래퍼
```

`external_tool/`은 Windows 현장 PC에 서버를 올릴 때 필요한 런타임 의존성을 함께 번들한 것입니다. 방송 오디오는 **Voicemeeter 가상 오디오 케이블**을 거쳐 네트워크 스피커로 라우팅되고, 상태 저장에는 **Redis**, 네이티브 실행에는 **VC++ 런타임**이 필요합니다. 서드파티 설치기라 코드 자산은 아니지만, 이 시스템이 전제하는 배포 환경을 드러내기 위해 포함해 두었습니다. (모두 각 벤더 공개 배포판이며 개인·회사 정보는 없습니다.)

## 핵심 설계

### 비동기 aiohttp 라이프사이클
`run.py`의 `main()`이 `web.Application`을 만들고 24개 REST 라우트를 등록합니다(알람 업로드/스트림/정지, 그룹 CRUD, 예약 CRUD, 음성 스트림, 플레이리스트, 상태 조회, `/ping`). 부팅 시퀀스는 `_setup_logging → _set_media_dir → pa_data_init(상위 콘솔에서 스피커 목록 초기 로드) → reserve.init(Redis의 예약 복원) → scheduler.start(watchdog 기동) → main()` 순서입니다. 업로드/스트림은 `request.multipart()`로 대용량 오디오를 받고, `client_max_size=1GB`로 상한을 둡니다. CORS는 `aiohttp_cors`로 전 라우트에 일괄 적용합니다.

### Redis 사용
`rdb_helper.RedisStore`가 도메인(스피커 그룹·알람·스피커·플레이리스트·예약)마다 별도 논리 DB를 쓰고, 각 DB 안에서는 잘 알려진 단일 키의 hash로 저장합니다. 값은 JSON 직렬화됩니다. 예약은 Redis에 영속화되므로 서버 재시작 시 `reserve.init()`이 모든 예약 크론 잡을 스케줄러에 다시 등록합니다.

### 예약 방송 스케줄러
`reserve.py`는 APScheduler `BackgroundScheduler`를 감싸고, 예약을 `CronTrigger(hour, minute, 매일)`로 등록합니다. 잡이 발화하면 `_fire_event`가 대상 그룹 → 스피커 목록 → 스피커 IP를 해석한 뒤 네이티브 캐스트 바이너리를 `subprocess`로 실행하고, 상위 콘솔에 방송 시작 이벤트를 보냅니다. Redis 캐시와 in-memory 캐시를 함께 유지해 재현성과 응답 속도를 모두 확보합니다.

### 스트림 상태 + watchdog
동시에 하나의 방송만 허용하기 위해 `cache.py`가 활성 방송의 `proc`(subprocess 핸들)과 메타(cast type/id, uuid, alarm id)를 단일 dict로 들고 있습니다. `scheduler.py`의 watchdog은 5초마다 `proc.poll()`로 생존을 확인하고, 프로세스가 종료되면 종류(녹음/예약/일반)에 따라 정리 루틴을 태운 뒤 상위 콘솔에 "스트리밍 종료" 이벤트를 push 하고 상태를 비웁니다.

### 이벤트 fan-out
`apis.send_request()` / `reserve.send_request()`가 모든 도메인 변경(알람·그룹·예약·플레이리스트·스트리밍 상태)을 `{topic, value, _t}` 형태로 상위 콘솔의 `/paserver/event`에 POST 합니다. 콘솔은 이 이벤트로 UI를 실시간 동기화합니다.

## 원본 대비 변경점

포트폴리오 공개를 위해 민감 정보를 모두 제거/치환했습니다.

- **SSL 개인 키/인증서 제거**: 원본 `src/dist/ssl/`의 개인 키·인증서(`*.key` 5종, `*.crt`, `*.csr` 등)는 일절 복사하지 않았습니다. 서버는 `PA_SSL_CERT`/`PA_SSL_KEY`가 존재할 때만 HTTPS로 기동하고, 없으면 평문 HTTP로 동작하도록 완화했습니다.
- **네이티브 캐스트 바이너리 제외**: 자체 제작 네이티브 오디오 캐스트 실행 파일과 DLL/PDB(`multi-paservice/`, `talksoundcard/`)는 제외하고, 경로만 환경 변수 placeholder로 남겼습니다. 단, `external_tool/`의 서드파티 공개 배포판(Redis MSI·VC++ 재배포·Voicemeeter 설치기)은 배포 환경을 드러내기 위해 그대로 포함했습니다 — 벤더 공개물이라 민감정보가 없습니다.
- **회사 저작권 헤더 제거**: 모든 파일 상단의 회사명 저작권 문구와 ASCII 아트 로고를 제거하고, 기능 설명 중심의 일반 헤더로 교체했습니다.
- **하드코딩된 IP/경로 → 환경 변수**: 내부망 상위 서버 IP, Redis 호스트/포트, 서비스 포트, Windows 절대 경로(사용자/프로젝트 디렉토리 포함)를 모두 `os.environ.get(...)` 기반 설정으로 치환했습니다(`constant.py`). 고객/사이트를 식별할 수 있는 값은 남기지 않았습니다.
- **`.env.example` 추가**: 설정 항목을 placeholder로 문서화하고, `.gitignore`에 `.env`·키·바이너리·`dist/`를 등록했습니다.

## 주의

- 본 에디션은 **아키텍처를 보여주기 위한 핵심 소스 추출본**입니다. 네이티브 캐스트 바이너리가 없으면 실제 스피커 송출은 동작하지 않으며, REST/스케줄러/Redis/이벤트 흐름 검증 용도로 이해하면 됩니다.
- `_http.py`와 이벤트 전송은 사설망 자체 서명 인증서를 전제로 `verify_ssl=False`를 사용합니다. 공개망 배포 시 반드시 인증서 검증을 활성화해야 합니다.
- 오디오 방송은 `subprocess`로 외부 실행 파일을 호출합니다. 입력(스피커 IP, 파일 경로)은 신뢰된 상위 콘솔에서 온다는 가정이므로, 외부 노출 시 커맨드 인젝션 방지를 위한 입력 검증 강화가 필요합니다.
- 동시 방송은 1건으로 제한됩니다(설계상 단일 스트림 상태). 다중 동시 방송이 필요하면 상태 모델 확장이 필요합니다.
- 모든 개인 키/인증서/바이너리는 저장소에 포함되지 않습니다. 실 운영에는 직접 발급/배치해야 합니다.
