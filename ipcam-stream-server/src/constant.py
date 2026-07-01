# -*- coding: utf-8 -*-
"""전역 설정 상수.

민감한 값(호스트/포트/외부 IP/API 주소)은 모두 환경 변수로 주입한다.
기본값은 로컬 개발용 placeholder이며 운영 값은 커밋하지 않는다.
"""

import os


# 서버 실행 환경
IS_DEV = os.environ.get('IPCAM_ENV', 'dev').lower() != 'prod'
SERVER_PORT = int(os.environ.get('SERVER_PORT', '5557'))

# Redis
REDIS_HOST = os.environ.get('REDIS_HOST', '127.0.0.1')
REDIS_PORT = int(os.environ.get('REDIS_PORT', '6379'))
STREAM_REDIS_DB = int(os.environ.get('STREAM_REDIS_DB', '1'))

# REST 요청 공통
HEADERS = {'Content-Type': 'application/json'}

# 로컬 IP 판별용 아웃바운드 소켓 대상 (공개 DNS 등)
ADDR_CHK_IP = os.environ.get('ADDR_CHK_IP', '8.8.8.8')
ADDR_CHK_PORT = int(os.environ.get('ADDR_CHK_PORT', '80'))

# 공통 타이밍
SLEEP_TIME = int(os.environ.get('SLEEP_TIME', '3'))
HLS_TIME = SLEEP_TIME - 2

# 외부 접속용 호스트/IP. 비어 있으면 cache 에서 공인 IP 조회 서비스로 fallback.
EXTERNAL_URL = os.environ.get('EXTERNAL_URL', '')

# 상위 API 서버 (동기화/reopen 콜백 대상)
API_SERVER_URL = os.environ.get('API_SERVER_URL', 'http://YOUR_API_HOST:PORT')
REOPEN_POST_URL = '{}/ipcams/stream/refresh'.format(API_SERVER_URL)
DATA_SYNC_URL = '{}/ipcams/stream/sync'.format(API_SERVER_URL)

# nginx 가 HLS 산출물을 서빙하는 포트
HLS_HTTP_PORT = int(os.environ.get('HLS_HTTP_PORT', '5560'))

# HLS 세그먼트/플레이리스트 출력 디렉토리 (nginx root 와 일치해야 함)
STREAM_FILE_DIR = os.environ.get('STREAM_FILE_DIR', '/tmp/')

# 카메라 RTSP 경로 (모델별로 상이 — 환경 변수로 재정의)
RTSP_STREAM_PATH = os.environ.get('RTSP_STREAM_PATH', '/media/video2')

# 에러 코드
IPCAM_CONNECT = 0
IPCAM_DISCONNECT = 1
PROCESS_ERR = 2
CLIENT_FULL = 4
