# -*- coding: utf-8 -*-
"""FFmpeg 를 이용해 카메라 RTSP 스트림을 HLS(.m3u8 + .ts) 로 변환하는 헬퍼.

각 카메라 IP 당 FFmpeg 프로세스를 하나 띄우고, 산출물은 nginx 가 서빙하는
STREAM_FILE_DIR 에 카메라 IP 기반 파일명으로 떨어뜨린다.
"""

import logging
import subprocess

from constant import HLS_TIME, STREAM_FILE_DIR, HLS_HTTP_PORT, RTSP_STREAM_PATH

FILE_TYPE = '.m3u8'

__CONVERT_FORMAT__ = '{dir}{stream_file}'
__STREAM_FILE__ = '{stream_file_name}live{type}'
__TARGET_URL__ = 'rtsp://{id}:{password}@{cam_ip}{path}'
__STREAM_URL__ = 'http://{ip_addr}:{port}/{stream_file}'


async def run_process(_id, _password, cam_ip):
  """카메라 RTSP → HLS 변환 FFmpeg 프로세스를 기동한다."""
  try:
    log = open('/tmp/ffmpeg_out.log', 'w')
    target_url = __TARGET_URL__.format(id=_id, password=_password,
                                       cam_ip=cam_ip, path=RTSP_STREAM_PATH)
    convert_format = await make_convert_format(cam_ip)
    process = subprocess.Popen(
        ['ffmpeg', '-i', target_url, '-max_delay', '2',
         '-hls_time', str(HLS_TIME), '-hls_list_size', '1',
         '-hls_flags', 'delete_segments',
         '-vcodec', 'copy', '-y', convert_format, '-an'],
        stdout=log, stderr=log)
    logging.info("Start FFmpeg process. cam_ip : %s ", cam_ip)
    return process
  except Exception:
    logging.exception("Fail to start process. cam_ip : %s ", cam_ip)


async def make_stream_file_format(cam_ip):
  # cam_ip 의 '.' 을 '-' 로 치환해 파일명 안전하게 사용
  stream_file = __STREAM_FILE__.format(stream_file_name=cam_ip.replace(".", "-"),
                                       type=FILE_TYPE)
  return stream_file


async def make_convert_format(cam_ip):
  stream_file = await make_stream_file_format(cam_ip)
  convert_format = __CONVERT_FORMAT__.format(dir=STREAM_FILE_DIR,
                                             stream_file=stream_file)
  return convert_format


async def make_stream_url_format(local_ip, cam_ip):
  stream_file = await make_stream_file_format(cam_ip)
  streaming_url = __STREAM_URL__.format(ip_addr=local_ip,
                                        port=HLS_HTTP_PORT,
                                        stream_file=stream_file)
  return streaming_url
