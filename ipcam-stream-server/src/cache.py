# -*- coding: utf-8 -*-
"""프로세스 내부 캐시.

FFmpeg 프로세스 객체(subprocess.Popen)는 직렬화가 불가하므로 Redis 가 아닌
프로세스 로컬 dict 에 카메라 IP → Popen 으로 보관한다.
로컬/외부 접속 주소(local IP / external URL)도 여기서 1회 판별해 캐싱한다.
"""

import os
import glob
import socket
import logging

from requests import get

from constant import EXTERNAL_URL, ADDR_CHK_IP, ADDR_CHK_PORT, STREAM_FILE_DIR

__LOCAL_IP__ = {}
__IP_TO_PROCESS__ = {}


async def set_process_cache_data(cam_ip, process):
  __IP_TO_PROCESS__[cam_ip] = process
  return True


async def get_process_cache_data(cam_ip):
  ret = None
  if cam_ip in __IP_TO_PROCESS__:
    ret = __IP_TO_PROCESS__[cam_ip]
  return ret


async def del_process_cache_data(cam_ip):
  try:
    proc = __IP_TO_PROCESS__.pop(cam_ip)
    proc.terminate()
    proc.wait()
    await delete_tmp_files(cam_ip)
    logging.info("kill process successfully. cam_ip : %s ", cam_ip)
  except Exception:
    logging.exception("Fail to kill process. cam_ip : %s ", cam_ip)


async def get_ips_for_process_data():
  ret = __IP_TO_PROCESS__.copy()
  return ret.keys()


async def delete_tmp_files(cam_ip):
  key_word = cam_ip.replace(".", "-")
  files = glob.glob(os.path.join(STREAM_FILE_DIR, '{}*.*'.format(key_word)))
  for _file_path in files:
    os.remove(_file_path)
  logging.info("%s IPcam tmp files is deleted", cam_ip)


def set_addrs():
  """내부 접속 IP 는 아웃바운드 소켓으로 판별, 외부 접속 주소는 환경 변수 우선."""
  try:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((ADDR_CHK_IP, ADDR_CHK_PORT))
    __LOCAL_IP__['in_addr'] = s.getsockname()[0]
    s.close()
    if EXTERNAL_URL:
      __LOCAL_IP__['ex_addr'] = EXTERNAL_URL
    else:
      __LOCAL_IP__['ex_addr'] = get('https://api.ipify.org').text
  except Exception:
    logging.exception("Fail to get internal IP address. Check your network status")


async def get_addrs():
  return __LOCAL_IP__
