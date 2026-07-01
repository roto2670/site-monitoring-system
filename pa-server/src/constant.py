# -*- coding: utf-8 -*-
#
# PA (Public Address / 구내방송) audio server — part of an integrated
# site-monitoring system.
#
# Portfolio edition: all configuration that was previously hardcoded
# (internal IPs, Windows paths, SSL file names, ports) is now read from
# environment variables with safe placeholder defaults.

import os


def _env_bool(name, default='false'):
  return os.environ.get(name, default).lower() in ('1', 'true', 'yes')


def _env_int(name, default):
  return int(os.environ.get(name, default))


# --- Runtime -----------------------------------------------------------------
IS_DEV = _env_bool('PA_ENV_DEV', 'false')
SERVER_HOST = os.environ.get('PA_SERVER_HOST', '0.0.0.0')
SERVER_PORT = _env_int('PA_SERVER_PORT', '5561')

# --- Upstream console / API server ------------------------------------------
# The web console + camera-streaming backend that receives PA events
# (streaming/reserve/group changes). Replace with your own host.
API_SERVER = os.environ.get('PA_API_SERVER', 'https://localhost:5555')

# --- Redis -------------------------------------------------------------------
REDIS_HOST = os.environ.get('PA_REDIS_HOST', '127.0.0.1')
REDIS_PORT = _env_int('PA_REDIS_PORT', '6379')
PA_GROUPS_DB = _env_int('PA_GROUPS_DB', '11')
ALARM_LIST_DB = _env_int('PA_ALARM_LIST_DB', '12')
PA_SPEAKERS_DB = _env_int('PA_SPEAKERS_DB', '13')
PLAY_LIST_DB = _env_int('PA_PLAY_LIST_DB', '14')
RESERVE_DB = _env_int('PA_RESERVE_DB', '15')

# --- SSL ---------------------------------------------------------------------
# Never commit real private keys. Point these at your own cert/key.
SSL_CERT = os.environ.get('PA_SSL_CERT', 'ssl/server.crt')
SSL_KEY = os.environ.get('PA_SSL_KEY', 'ssl/server.key')

# --- Paths & external cast binaries -----------------------------------------
# The original deployment ran on Windows and shelled out to native audio-cast
# binaries (multicast player / voice card driver). Those binaries are excluded
# from this portfolio edition; configure their paths via env if you have them.
BASE_PATH = os.environ.get('PA_BASE_PATH', os.getcwd())
DIR_PATH = os.environ.get('PA_DIST_PATH', os.path.join(BASE_PATH, 'dist'))
WAVE_FILE = os.path.join(DIR_PATH, 'media', 'tmp', '{}_output.wav')
RING = os.path.join(DIR_PATH, 'media', 'Ring.wav')

ALARM_EXE = os.environ.get('PA_ALARM_EXE',
                           os.path.join(BASE_PATH, 'multi-paservice', 'multi-paservice'))
VOICE_EXE = os.environ.get('PA_VOICE_EXE',
                           os.path.join(BASE_PATH, 'talksoundcard', 'voiceapp'))
PLAYER_START_CMD = os.environ.get('PA_PLAYER_START_CMD', '')
PLAYER_KILL_CMD = os.environ.get('PA_PLAYER_KILL_CMD', '')

# --- Cast type enums ---------------------------------------------------------
UNI = '''0'''      # single speaker
GROUP = '''1'''    # speaker group
ST_UNI = '''2'''   # streaming, single speaker
ST_GRP = '''3'''   # streaming, group
RES = '''4'''      # reservation (scheduled broadcast)

VOICE_STOP = '''0'''
VOICE_PLAY = '''1'''

TYPE_NON_REPEAT = 0
TYPE_REPEAT = 1

TYPE_NORMAL = 0
TYPE_BLASTING = 1

TYPE_PLAY = 0
TYPE_PAUSE = 1
