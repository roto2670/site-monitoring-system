# -*- coding: utf-8 -*-
"""aiohttp 진입점.

콘솔/프론트엔드가 요청한 카메라 목록을 받아 RTSP→HLS 스트림을 열고 닫는다.
- POST /ipcams/stream/open  : 카메라별 FFmpeg 기동 후 HLS URL 반환
- POST /ipcams/stream/close : 클라이언트 해제, 마지막 클라이언트면 프로세스 종료
"""

import os
import json
import asyncio
import logging
import subprocess
import logging.handlers

import cache
import constant
import scheduler
import rdb_helper
import ffmpeg_helper

from aiohttp import web
from constant import IPCAM_CONNECT, IPCAM_DISCONNECT, PROCESS_ERR, CLIENT_FULL
from constant import SLEEP_TIME

# 카메라 1대당 동시 클라이언트 상한
LIMIT_COUNT = 20


async def open_handler(request):
  data = await request.json()
  client_id = request.query['client_id']
  is_internal = request.query['internal']
  _is_internal = int(is_internal)
  _ret = await _open_stream(data, client_id, _is_internal)
  return web.Response(body=json.dumps(_ret))


async def _open_stream(data, client_id, is_internal):
  ret_list = []
  proc_datas = {}
  for cam_data in data:
    ret = {}
    cam_ip = cam_data['ip']
    gid = cam_data['gid']
    streaming_url = await _url_formatting(cam_data, is_internal)
    proc_data = await cache.get_process_cache_data(cam_ip)
    logging.info("%s requested %s stream", client_id, cam_ip)

    if not proc_data:
      _id = cam_data['id']
      _password = cam_data['pw']
      try:
        # 카메라 네트워크 도달성 확인 후에만 FFmpeg 기동
        status, cmd_line = subprocess.getstatusoutput("ping -c 1 " + cam_ip)
        if status == IPCAM_CONNECT:
          process = await ffmpeg_helper.run_process(_id, _password, cam_ip)
          proc_datas[cam_ip] = process
          _ret = await _set_client_id_handler(cam_ip, client_id, streaming_url)
          logging.info("Start FFmpeg converting process")
          ret[gid] = _ret
        else:
          ret[gid] = IPCAM_DISCONNECT
          logging.warning("{} ipcam is disconnected in network".format(cam_ip))
      except Exception:
        msg = "Fail to run FFmpeg process. cam_ip : {} ".format(cam_ip)
        logging.exception(msg)
        ret[gid] = PROCESS_ERR
      finally:
        ret_list.append(ret)
    else:
      # 이미 변환 중인 스트림 — 클라이언트만 추가 등록
      _ret = await _set_client_id_handler(cam_ip, client_id, streaming_url)
      ret[gid] = _ret
      ret_list.append(ret)

  await asyncio.sleep(SLEEP_TIME)
  await _set_process_cache(proc_datas)
  return ret_list


async def _set_client_id_handler(cam_ip, client_id, streaming_url):
  clients = await rdb_helper.get_client_req_ip_data(cam_ip)
  if client_id in clients or len(clients) < LIMIT_COUNT:
    await rdb_helper.set_client_req_ip_data(cam_ip, client_id)
    return streaming_url
  else:
    logging.warning("{} ipcam can't get more clients. ".format(cam_ip))
    return CLIENT_FULL


async def _set_process_cache(proc_datas):
  for cam_ip in proc_datas:
    await cache.set_process_cache_data(cam_ip, proc_datas[cam_ip])


async def close_handler(request):
  client_id = request.query['client_id']
  data = await request.json()
  ret = await _close_stream(data, client_id)
  return web.Response(body=json.dumps(ret))


async def _close_stream(data, client_id):
  result_list = []
  for _cam_info in data:
    try:
      ip_addr = _cam_info['ip']
      del_result = await rdb_helper.del_client_req_ip_data(ip_addr, client_id)
      if del_result:
        data_exist = await rdb_helper.get_client_req_ip_data(ip_addr)
        # 마지막 클라이언트가 나가면 FFmpeg 프로세스 종료
        if not data_exist:
          await cache.del_process_cache_data(ip_addr)
          logging.info(" %s cam process was terminated", ip_addr)
      else:
        raise Exception("{} did not opened streaming.".format(ip_addr))
    except Exception:
      logging.exception("Raise error while delete stream. client_id : %s , "
                        "Cam ip : %s ", client_id, _cam_info['ip'])
      result_list.append({_cam_info['gid']: False})
  return result_list


async def _url_formatting(cam_data, is_internal):
  proc_data = await cache.get_process_cache_data(cam_data['ip'])
  if proc_data:
    streaming_data = await rdb_helper.get_ip_to_stream_data(cam_data['ip'])
    if is_internal:
      streaming_url = streaming_data['in_addr']
    else:
      streaming_url = streaming_data['ex_addr']
  else:
    local_address = await cache.get_addrs()
    for _addr_type, _addr in local_address.items():
      addr_form = await ffmpeg_helper.make_stream_url_format(_addr,
                                                             cam_data['ip'])
      cam_data[_addr_type] = addr_form
    await rdb_helper.set_ip_to_stream_data(cam_data['ip'], cam_data)
    if is_internal:
      streaming_url = cam_data['in_addr']
    else:
      streaming_url = cam_data['ex_addr']
  return streaming_url


def data_sync():
  logging.info("Redis data Synchronization from API server start")
  asyncio.ensure_future(scheduler.data_sync())


def _setup_logging(log_dirpath, log_filename):
  """로테이팅 파일 로거 설정."""
  _logger = logging.getLogger()
  if _logger.handlers:
    _logger.removeHandler(_logger.handlers[0])

  level = logging.DEBUG if constant.IS_DEV else logging.INFO
  _logger.setLevel(level)

  # Some optimizations
  logging.logThreads = 0
  logging.logProcesses = 0

  formatter = logging.Formatter("%(levelname)s\t%(created)f\t"
                                "%(lineno)d\t%(module)s\t"
                                "%(funcName)s\t%(message)s")

  if not os.path.exists(log_dirpath):
    os.makedirs(log_dirpath)
  log_filepath = os.path.join(log_dirpath, log_filename)
  max_bytes = 10485760   # 10MB
  backup_count = 5
  handler = logging.handlers.RotatingFileHandler(log_filepath,
                                                 maxBytes=max_bytes,
                                                 backupCount=backup_count)
  handler.setFormatter(formatter)
  logging.getLogger().addHandler(handler)


def main():
  loop = asyncio.get_event_loop()
  app = web.Application(loop=loop)
  app.router.add_post("/ipcams/stream/open", open_handler)
  app.router.add_post("/ipcams/stream/close", close_handler)
  web.run_app(app, port=constant.SERVER_PORT)


if __name__ == '__main__':
  file_name = 'streaming_server.log'
  if constant.IS_DEV:
    base_dir = '/tmp'
  else:
    base_dir = os.path.join(os.path.expanduser('~'), 'log')
  _setup_logging(base_dir, file_name)
  cache.set_addrs()
  data_sync()
  scheduler.start()
  main()
