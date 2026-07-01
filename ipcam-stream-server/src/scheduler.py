# -*- coding: utf-8 -*-
"""주기 스케줄러.

1) data_sync   : 상위 API 서버로부터 현재 요청 상태를 받아 Redis 를 복원하고
                 재기동이 필요한 스트림을 reopen 한다 (서버 부팅 시 1회).
2) file_check  : HLS 산출 파일의 mtime 을 감시해 FFmpeg 가 멈춘 스트림을
                 자동 재기동한다 (INTERVAL 주기 반복).
"""

import time
import json
import asyncio
import os.path
import logging
import subprocess

import cache
import _http
import ffmpeg_helper
import rdb_helper

from constant import REOPEN_POST_URL, HEADERS, SLEEP_TIME, DATA_SYNC_URL
from constant import IPCAM_CONNECT, IPCAM_DISCONNECT

CHK_OFFSET = 10
INTERVAL = 10


def ipcam_connect_chk(cam_ip):
  status, cmd_line = subprocess.getstatusoutput("ping -c 1 " + cam_ip)
  return status


async def data_sync():
  ret_dict = {}
  try:
    resp = await _http.request(_http.GET, DATA_SYNC_URL)
  except Exception:
    logging.exception("request Fail. Can't connect to API server")
    return False

  if resp['status'] == 200:
    _resp = json.loads(resp['body'])
    for cam_ip, client_ids in _resp.items():
      await rdb_helper.del_data(cam_ip)
      if client_ids:
        for c_id in client_ids:
          await rdb_helper.set_client_req_ip_data(cam_ip, c_id)

        stream_data = await rdb_helper.get_ip_to_stream_data(cam_ip)
        if stream_data:
          result = await _reopen_process(cam_ip, stream_data)
          ret_dict[stream_data['gid']] = result
        else:
          logging.warning("%s IPcam has never been opened before.", cam_ip)
      else:
        logging.info("Client requesting %s IPcam does not exist.", cam_ip)
  else:
    logging.warning("GET request Fail. Response Code : %s ", resp['status'])

  if ret_dict:
    ret = {"reopen": ret_dict}
    await asyncio.sleep(SLEEP_TIME)
    await _http.request(_http.POST, REOPEN_POST_URL, HEADERS, json.dumps(ret))
  else:
    logging.info("There is no data to reopen.")
  logging.info("Redis data Synchronization from API server complete")


def file_check_scheduler():
  logging.info("file chk scheduler start")
  asyncio.ensure_future(_file_check_scheduler())


async def _file_check_scheduler():
  ret_dict = {}
  ip_list = await cache.get_ips_for_process_data()
  for cam_ip in ip_list:
    file_path = await ffmpeg_helper.make_convert_format(cam_ip)
    stream_data = await rdb_helper.get_ip_to_stream_data(cam_ip)
    if os.path.exists(file_path):
      modify_time = os.path.getmtime(file_path)
      time_lag = time.time() - modify_time
      if time_lag > CHK_OFFSET:
        result = await _reopen_process(cam_ip, stream_data)
        ret_dict[stream_data['gid']] = result
    else:
      result = await _reopen_process(cam_ip, stream_data)
      ret_dict[stream_data['gid']] = result

  if ret_dict:
    ret = {"reopen": ret_dict}
    await asyncio.sleep(SLEEP_TIME)
    await _http.request(_http.POST, REOPEN_POST_URL, HEADERS, json.dumps(ret))
  else:
    logging.info("All processes are running without error.")
  repeat_time = INTERVAL + SLEEP_TIME
  asyncio.get_event_loop().call_later(repeat_time, file_check_scheduler)


async def _reopen_process(cam_ip, stream_data):
  try:
    connect_chk = ipcam_connect_chk(cam_ip)
    await cache.del_process_cache_data(cam_ip)
    if connect_chk == IPCAM_CONNECT:
      logging.warning("reopen process start")
      process = await ffmpeg_helper.run_process(stream_data['id'],
                                                stream_data['pw'],
                                                cam_ip)
      await cache.set_process_cache_data(cam_ip, process)
      logging.warning("Reopen FFmpeg process. cam_ip : %s", cam_ip)
      stream_urls = {
          'ip': cam_ip,
          'in_addr': stream_data['in_addr'],
          'ex_addr': stream_data['ex_addr']
      }
      return stream_urls
    else:
      return IPCAM_DISCONNECT
  except Exception:
    logging.exception("Fail to run FFmpeg process. cam_ip %s", cam_ip)


def start():
  file_check_scheduler()
