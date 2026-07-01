# IP Camera Stream Server (RTSP → HLS)

IP 카메라의 RTSP 스트림을 FFmpeg 로 HLS(.m3u8 + .ts) 로 실시간 변환하고,
nginx 로 서빙해 웹 브라우저에서 재생 가능하게 하는 비동기 스트리밍 서버.
통합 현장 모니터링 시스템(PA 오디오 백엔드 + Vue 관제 콘솔)의 영상 스트림 파트를 담당한다.

## 왜 만들었나

- IP 카메라의 RTSP 는 브라우저에서 바로 재생할 수 없어, 관제 콘솔에서 다수의 카메라를
  실시간으로 보려면 브라우저 친화 포맷(HLS)으로의 변환 계층이 필요했다.
- 카메라 1대당 FFmpeg 프로세스를 띄우고, 여러 클라이언트가 같은 카메라를 요청할 때는
  프로세스를 공유해 리소스를 아끼는 구조가 요구되었다.
- FFmpeg 프로세스가 죽거나 스트림이 끊기는 상황을 스스로 감지하고 자동 복구해야 했다.

## 요구 사항

- Python 3.6+
- FFmpeg 4.x (RTSP 입력 → HLS 출력, `-vcodec copy` 무재인코딩)
- Redis (스트림 메타데이터 / 클라이언트 집합 저장)
- nginx (HLS 정적 파일 서빙 + CORS)
- Python 패키지: `aiohttp`, `redis`, `requests` (`requirements.txt`)

## 설정 (환경 변수)

`.env.example` 참고. 모든 호스트/포트/외부 주소는 환경 변수로 주입한다.

| 변수 | 설명 | 예시(placeholder) |
|---|---|---|
| `IPCAM_ENV` | 실행 환경 (`dev`/`prod`) | `dev` |
| `SERVER_PORT` | aiohttp 스트림 제어 API 포트 | `5557` |
| `REDIS_HOST` / `REDIS_PORT` | Redis 접속 | `127.0.0.1` / `6379` |
| `STREAM_REDIS_DB` | Redis DB 인덱스 | `1` |
| `ADDR_CHK_IP` / `ADDR_CHK_PORT` | 로컬 IP 판별용 아웃바운드 대상 | `8.8.8.8` / `80` |
| `EXTERNAL_URL` | 외부 접속용 공인 호스트/IP (비우면 공인 IP 조회로 fallback) | (비움) |
| `API_SERVER_URL` | 상위 API 서버 (동기화/reopen 콜백) | `http://YOUR_API_HOST:PORT` |
| `HLS_HTTP_PORT` | nginx HLS 서빙 포트 (nginx.conf listen 과 일치) | `5560` |
| `STREAM_FILE_DIR` | FFmpeg HLS 산출 디렉토리 (nginx root 와 일치) | `/path/to/hls/output/` |
| `RTSP_STREAM_PATH` | 카메라 RTSP 경로 (모델별 상이) | `/media/video2` |

## 구조

```
ipcam-stream-server/
├── src/
│   ├── app.py            # aiohttp 진입점, /ipcams/stream/open|close 핸들러
│   ├── ffmpeg_helper.py  # RTSP → HLS FFmpeg 프로세스 기동 / URL·파일명 포맷
│   ├── rdb_helper.py     # Redis 접근 계층 (IP→URL, 카메라→클라이언트 집합)
│   ├── cache.py          # 프로세스 로컬 캐시 (FFmpeg Popen, 로컬/외부 주소)
│   ├── scheduler.py      # data_sync(부팅 복원) + file_check(자동 재기동)
│   ├── _http.py          # aiohttp 비동기 HTTP 클라이언트 래퍼
│   └── constant.py       # 환경 변수 기반 설정 상수
├── nginx.conf            # HLS 정적 서빙 + CORS (placeholder)
├── requirements.txt
├── .env.example
└── .gitignore
```

## 핵심 설계

- **RTSP → HLS 변환 (FFmpeg 프로세스 스포닝)**
  카메라 1대당 `subprocess.Popen` 으로 FFmpeg 를 띄운다. `-vcodec copy` 로 재인코딩 없이
  컨테이너만 HLS 로 바꿔 CPU 부하를 최소화하고, `-hls_flags delete_segments` 로 오래된
  세그먼트를 자동 삭제해 디스크 누적을 막는다. 산출 파일명은 카메라 IP 기반으로 생성한다.

- **클라이언트 연결 관리 (Redis + 프로세스 공유)**
  같은 카메라를 여러 클라이언트가 요청하면 FFmpeg 프로세스를 새로 만들지 않고 공유한다.
  Redis set 으로 카메라별 요청 클라이언트를 추적하며, 카메라당 동시 클라이언트 상한
  (`LIMIT_COUNT`)을 둔다. `close` 시 마지막 클라이언트가 나가면 프로세스를 종료하고
  HLS 임시 파일을 정리한다.

- **상태 저장 분리**
  직렬화 불가능한 FFmpeg `Popen` 객체는 프로세스 로컬 dict(`cache.py`)에 두고,
  복원 가능한 메타데이터(IP→스트리밍 URL, 클라이언트 집합)만 Redis 에 둔다.
  서버 재기동 시 상위 API 서버와 `data_sync` 로 상태를 복원한다.

- **자동 복구 스케줄러**
  `file_check_scheduler` 가 HLS 산출 파일의 mtime 을 주기적으로 확인해, 갱신이 멈춘
  (FFmpeg 가 죽거나 스트림이 끊긴) 스트림을 감지하면 카메라 도달성을 ping 으로 재확인한
  뒤 프로세스를 재기동한다.

- **nginx HLS 서빙**
  FFmpeg 산출 디렉토리를 nginx `root` 로 노출해 `.m3u8`/`.ts` 를 정적 서빙하고,
  브라우저 `<video>` 로드를 위한 CORS 헤더와 캐시 비활성화를 설정한다.

## 원본 대비 변경점

- **하드코딩된 외부 IP / 내부 IP / API 주소 → 환경 변수화**
  원본 `constant.py` 의 외부 공인 IP, 내부 API 서버 주소를 모두 제거하고
  `os.environ.get(...)` + placeholder(`http://YOUR_API_HOST:PORT`)로 대체했다.
- **하드코딩된 포트/경로 → 환경 변수화**
  HLS 서빙 포트, RTSP 경로, 산출 디렉토리를 환경 변수로 분리했다.
- **회사/제품 식별자 제거**
  모든 소스의 회사 저작권 배너 및 제품명, 내부 git 원격 주소(README/설치 가이드)를 제거하고
  일반화했다.
- **nginx.conf**: 실제 산출 경로를 `/path/to/hls/output/` placeholder 로 대체했다.
- 코드 자체는 대표성 있는 **핵심 모듈만** 발췌했다(제어 API, FFmpeg 변환, Redis 계층,
  스케줄러). 예외 처리 스타일 등 사소한 정리만 가했고 동작 로직은 원본과 동일하다.

## 주의

- 자격증명·시크릿·실제 호스트는 커밋하지 않는다. `.env` 는 `.gitignore` 처리되며
  `.env.example` 만 템플릿으로 제공한다.
- 카메라 RTSP URL 은 계정/비밀번호를 포함하므로 요청 페이로드는 로그에 남기지 않는다.
- `HLS_HTTP_PORT`(constant.py) 와 nginx `listen`, `STREAM_FILE_DIR` 와 nginx `root`
  는 반드시 동일하게 맞춰야 스트림이 정상 서빙된다.
- 포트폴리오 공개용 발췌본으로, 통합 시스템의 상위 API 서버/콘솔 없이는 단독 실행되지 않는다.
