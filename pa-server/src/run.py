# -*- coding: utf-8 -*-
#
# PA (Public Address / 구내방송) audio server — HTTP entrypoint.
#
# An aiohttp async web server that exposes REST endpoints for uploading alarm
# audio, live-streaming voice/alarm to networked speakers, managing speaker
# groups, and scheduling reserved broadcasts. Part of a larger integrated
# site-monitoring system (paired with an IP-camera streaming backend and a Vue
# web console).

import os
import json
import uuid
import time
import shutil
import asyncio
import logging
import subprocess
import logging.handlers

import rdb_helper
import scheduler
import constant
import reserve
import cache
import _http
import apis

import aiohttp_cors
from aiohttp import web
from constant import API_SERVER, WAVE_FILE, RING, ALARM_EXE, VOICE_EXE
from constant import UNI, GROUP, ST_UNI, ST_GRP, DIR_PATH
from constant import PLAYER_KILL_CMD, PLAYER_START_CMD
from constant import SERVER_HOST, SERVER_PORT, SSL_CERT, SSL_KEY
import ssl


ADD_TOPIC = '''added'''
UPDATE_TOPIC = '''updated'''
REMOVE_TOPIC = '''removed'''
ALARM_ADD = '''alarm.added'''
FILE_NOT_EXIST = '''1'''
ALREADY_RESERVED = '''1'''
RESERVED_FILE_NOT_EXIST = '''2'''

HEADERS = {}
REQ_HEADERS = {'Content-Type': 'application/json'}


async def set_alarm(request):
  file_name = request.query['file']
  file_name = file_name.replace(" ", "_")

  try:
    file_path = os.path.join(DIR_PATH, 'media', file_name)
    binfile = open(file_path, 'wb')
    _req = await request.multipart()
    _multi_part = await _req.next()
    assert _multi_part.name == 'file'
    data = await _multi_part.read()
    binfile.write(data)
    binfile.close()
    pa_id = uuid.uuid4().hex
    alarm_value = {
      'id': pa_id,
      'name': file_name,
      'file_path': file_path
    }
    rdb_helper.set_alarm_list_data(pa_id, alarm_value)
    await apis.send_request(ALARM_ADD, [alarm_value])
    return web.Response(headers=HEADERS, body=json.dumps(True))
  except:
    logging.exception("Fail to save alarm File. file : %s", file_name)
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def stream_alarm(request):
  try:
    _data = await request.json()
    stream_data = cache.get_all_stream_data()

    if 'uuid' in stream_data:
      logging.error("already streaming on request.")
      raise Exception("Failed Stream alarm")
    else:
      ret = await _stream_alarm(_data)
      return web.Response(headers=HEADERS, body=json.dumps(ret))
  except:
    logging.exception("Fail to start process.")
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def _stream_alarm(data):
  log = open(DIR_PATH + r'/log/PA_alarm.log', 'a+')
  failed_list = []
  _ret = None
  try:
    _ips = []
    ids = []
    _file_path = None
    volume = data['volume']
    cast_type = data['type']
    cast_id = data['id']
    alarm_id = data['alarm_id']
    _uuid = data['uuid']
    if alarm_id == 'record':
      _file_path = RING
      cache.set_stream_data(cast_type, cast_id, _uuid, alarm_id)
    else:
      alarm_data = rdb_helper.get_alarm_list_data(alarm_id)
      _file_path = alarm_data['file_path']
      if not os.path.exists(_file_path):
        _ret = FILE_NOT_EXIST
        raise Exception("Alarm File doesn't exist")
      else:
        cache.set_stream_data(cast_type, cast_id, _uuid, alarm_id)

    if cast_type == UNI or cast_type == ST_UNI:
      speaker = rdb_helper.get_pa_data(cast_id)
      if 'ip' in speaker['custom']:
        _ips.append(speaker['custom']['ip'])
      else:
        failed_list.append(speaker['name'])
        logging.warning("Speaker doesn't have IP. speaker : %s",
                        speaker['id'], exc_info=True)
        raise Exception("Failed Stream alarm")
    elif cast_type == GROUP or cast_type == ST_GRP:
      for group_id in cast_id:
        cast_data = rdb_helper.get_pa_groups_data(group_id)
        ids += json.loads(cast_data['speaker_id_list'])
      for _id in ids:
        speaker = rdb_helper.get_pa_data(_id)
        if speaker:
          if 'custom' in speaker and 'ip' in speaker['custom']:
            _ips.append(speaker['custom']['ip'])
          else:
            failed_list.append(speaker['name'])
            logging.warning("Speaker doesn't have IP. speaker : %s",
                            speaker['id'], exc_info=True)
      if failed_list:
        raise Exception("Failed Stream alarm")
    else:
      logging.error("Invalid cast_type requested. cast type : %s", cast_type)
      raise Exception("Failed Stream alarm")

    ips = ' '.join(_ips)
    cmd_line = '{run_file} {file_path} {volume} {ips}'.format(run_file=ALARM_EXE,
                                                              file_path=_file_path,
                                                              volume=volume,
                                                              ips=ips)
    proc = subprocess.Popen(cmd_line, stdout=log, stderr=log)
    cache.set_send(True)
    cache.set_stream_data_proc(proc)
    if alarm_id == 'record':
      _set_voice_tmp_dir()
      subprocess.Popen(PLAYER_START_CMD)
      proc.wait()
      cmd_line = '{run_file} {volume} {ips}'.format(run_file=VOICE_EXE,
                                                    volume=volume,
                                                    ips=ips)
      rec_proc = subprocess.Popen(cmd_line, stdout=log, stderr=log)
      cache.set_send(True)
      cache.set_stream_data_proc(rec_proc)
    await apis.send_streaming_update(True, cast_type, cast_id)
    _ret = True
  except:
    cache.del_all_stream_data()
    logging.exception("fail to run PA execution file.")
    if _ret != FILE_NOT_EXIST:
      _ret = False
  finally:
    if failed_list:
      await apis.send_failed_list(failed_list)
    log.close()
    return _ret


async def delete_alarm(request):
  _data = await request.json()
  id_list = _data['id_list']
  _ret = await apis.delete_alarm(id_list)
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def get_alarm_list(request):
  _ret = await apis.get_alarm_list()
  return web.Response(headers=HEADERS, body=json.dumps(_ret, default=default))


async def create_group(request):
  _data = await request.json()
  _ret = await apis.create_group(_data['name'])
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def update_group_name(request):
  _data = await request.json()
  pa_group_id = _data['id']
  pa_group_name = _data['name']

  _ret = await apis.update_group_name(pa_group_id, pa_group_name)
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def update_group_speaker(request):
  _data = await request.json()
  pa_group_id = _data['id']
  pa_speaker_id_list = _data['speaker_id_list']

  _ret = await apis.update_group_speaker(pa_group_id, pa_speaker_id_list)
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def delete_group(request):
  _data = await request.json()
  pa_group_id_list = _data['id_list']
  _ret = await apis.delete_group(pa_group_id_list)
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def get_group_list(request):
  _ret = await apis.get_group_list()
  return web.Response(headers=HEADERS, body=json.dumps(_ret, default=default))


async def create_reserve(request):
  _req = await request.json()
  _ret = None
  try:
    alarm_data = rdb_helper.get_alarm_list_data(_req['alarm_id'])
    _file_path = alarm_data['file_path']
    if not os.path.exists(_file_path):
      _ret = RESERVED_FILE_NOT_EXIST
      raise Exception("Alarm File doesn't exist")
    res_list = await reserve.get_reserve_list()
    if res_list:
      for reserved in res_list:
        if _req['hour'] == reserved['hour'] and _req['minute'] == reserved['minute']:
          _ret = ALREADY_RESERVED
          break
      if _ret:
        logging.warning("There is pre-scheduled broadcast at requested time")
      else:
        _ret = await apis.create_reserve(_req)
    else:
      _ret = await apis.create_reserve(_req)
    return web.Response(headers=HEADERS, body=json.dumps(_ret, default=default))
  except:
    if _ret != RESERVED_FILE_NOT_EXIST:
      _ret = False
    logging.exception("Failed to reserve")
    return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def get_reserve_list(request):
  _ret = await apis.get_reserve_list()
  return web.Response(headers=HEADERS, body=json.dumps(_ret, default=default))


async def delete_reserve(request):
  _req = await request.json()
  id_list = _req['id_list']
  _ret = await apis.delete_reserve(id_list)
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def clear_reserve(request):
  _ret = await apis.clear_reserve()
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def pause_reserve(request):
  _req = await request.json()
  job_id = _req['id']
  is_pause = _req['pause']
  _ret = await apis.pause_reserve(job_id, int(is_pause))
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def get_stream_status(request):
  stream_data = cache.get_all_stream_data()
  _ret = stream_data.copy()
  if _ret:
    del _ret['proc']
  return web.Response(headers=HEADERS, body=json.dumps(_ret))


async def stream_voice(req):
  try:
    _uuid = req.query['id']
    _req = await req.multipart()
    _multi_part = await _req.next()
    assert _multi_part.name == 'data'
    _data = await _multi_part.read()
    _multi_part = await _req.next()
    assert _multi_part.name == 'volume'
    volume = await _multi_part.read()
    _volume = volume.decode("utf-8")

    stream_data = cache.get_all_stream_data()
    if 'uuid' in stream_data:
      if stream_data['uuid'] == _uuid:
        ret = await _stream_voice(_data)
        return web.Response(headers=HEADERS, body=json.dumps(ret))
      else:
        logging.error("already streaming on request.")
        raise Exception("Failed Stream voice")
    else:
      ret = await _stream_voice(_data)
      return web.Response(headers=HEADERS, body=json.dumps(ret))
  except:
    logging.exception("Voice streaming Failed")
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def _stream_voice(data):
  _ips = []
  cur_time = str(int(time.time_ns()))
  file_name = WAVE_FILE.format(cur_time)
  wave_file = open(file_name, 'wb')
  log = open(DIR_PATH + r'/log/PA_voice.log', 'a+')
  try:
    wave_file.write(data)
    wave_file.close()
    subprocess.Popen(file_name, stdout=log, stderr=log, shell=True)
    _ret = True
  except:
    cache.del_all_stream_data()
    logging.exception("Voice stream failed. check your stream process.")
    _ret = False
  finally:
    log.close()
    return _ret


async def stop_voice(request):
  try:
    log = open(DIR_PATH + r'/log/PA_voice.log', 'a+')
    stream_data = cache.get_all_stream_data()
    proc = stream_data['proc']
    time.sleep(1)
    proc.terminate()
    proc.wait()
    subprocess.Popen(PLAYER_KILL_CMD, stdout=log, stderr=log)
    await delete_tmp_files()
    await apis.send_streaming_update(False, stream_data['cast_type'],
                                     stream_data['cast_id'])
    cache.del_all_stream_data()
    return web.Response(headers=HEADERS, body=json.dumps(True))
  except:
    logging.exception("Failed to delete cache data")
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def delete_tmp_files():
  _dirpath = os.path.join(DIR_PATH, 'media', 'tmp')
  if os.path.isdir(_dirpath):
    shutil.rmtree(_dirpath)
  else:
    logging.info("Temp files that can be deleted do not exist.")


async def stop_alarm(request):
  _req = await request.json()
  _uuid = _req['uuid']
  stream_data = cache.get_all_stream_data()
  proc = stream_data['proc']
  try:
    if 'uuid' in stream_data:
      if _uuid == stream_data['uuid']:
        proc.terminate()
        proc.wait()
        await apis.send_streaming_update(False, stream_data['cast_type'],
                                         stream_data['cast_id'])
        cache.del_all_stream_data()
        return web.Response(headers=HEADERS, body=json.dumps(True))
      else:
        logging.error("Requested UUID is different from UUID currently using")
        raise Exception("Failed to stop alarm streaming")
    else:
      logging.error("Invalid request, no uuid currently in use.")
      raise Exception("Failed to stop alarm streaming")
  except:
    logging.exception("Fail to kill alarm streaming process. PID : %s",
                      proc.pid)
    return web.Response(headers=HEADERS, body=json.dumps(True))


async def stop_reserve(request):
  stream_data = cache.get_all_stream_data()
  proc = stream_data['proc']
  try:
    proc.terminate()
    proc.wait()
    return web.Response(headers=HEADERS, body=json.dumps(True))
  except:
    logging.exception("Fail to kill alarm streaming process. PID : %s",
                      proc.pid)
    return web.Response(headers=HEADERS, body=json.dumps(False))


def default(obj):
  """Default JSON serializer."""
  import calendar, datetime

  if isinstance(obj, datetime.datetime):
    if obj.utcoffset() is not None:
      obj = obj - obj.utcoffset()
    millis = int(
      calendar.timegm(obj.timetuple()) * 1000 +
      obj.microsecond / 1000
    )
    return millis
  raise TypeError('Not sure how to serialize %s' % (obj,))


def _set_media_dir():
  _dirpath = os.path.join(DIR_PATH, 'media')
  if not os.path.exists(_dirpath):
    os.makedirs(_dirpath)


def _set_voice_tmp_dir():
  _dirpath = os.path.join(DIR_PATH, 'media', 'tmp')
  if not os.path.exists(_dirpath):
    os.makedirs(_dirpath)


def _setup_logging(log_dirpath, log_filename):
  """Setup logging.
  """
  _logger = logging.getLogger()
  if _logger.handlers:
    _logger.removeHandler(_logger.handlers[0])

  if constant.IS_DEV:
    level = logging.DEBUG
  else:
    level = logging.INFO
  _logger.setLevel(level)

  # Some optimizations
  logging.logThreads = 0
  logging.logProcesses = 0

  formatter = logging.Formatter("%(levelname)s\t%(created)f\t"
                                "%(lineno)d\t%(module)s\t"
                                "%(funcName)s\t%(message)s")

  # Rotate
  if not os.path.exists(log_dirpath):
    os.makedirs(log_dirpath)
  log_filepath = os.path.join(log_dirpath, log_filename)
  max_bytes = 10485760  # 10MB
  backup_count = 5
  handler = logging.handlers.RotatingFileHandler(log_filepath,
                                                 maxBytes=max_bytes,
                                                 backupCount=backup_count)
  handler.setFormatter(formatter)
  logging.getLogger().addHandler(handler)


async def add_playlist(request):
  _req = await request.json()
  _id_list = _req['id_list']
  try:
    ret = await apis.add_playlist(_id_list)
    if ret:
      return web.Response(headers=HEADERS, body=json.dumps(True))
    else:
      return web.Response(headers=HEADERS, body=json.dumps(False))
  except:
    logging.exception("Failed to add playlist.")
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def remove_playlist(request):
  _req = await request.json()
  _id_list = _req['id_list']
  try:
    ret = await apis.remove_playlist(_id_list)
    if ret:
      return web.Response(headers=HEADERS, body=json.dumps(True))
    else:
      return web.Response(headers=HEADERS, body=json.dumps(False))
  except:
    logging.exception("Failed to remove playlist.")
    return web.Response(headers=HEADERS, body=json.dumps(False))


async def get_playlist(request):
  _ret = await apis.get_all_play_list()
  return web.Response(headers=HEADERS, body=json.dumps(_ret, default=default))


async def ping(request):
  return web.Response(headers=HEADERS, body=json.dumps(True))


def pa_data_init():
  asyncio.ensure_future(_pa_data_init())


async def _pa_data_init():
  url = "{base}/pa/data/init".format(base=API_SERVER)
  _resp = await _http.request(_http.GET, url, REQ_HEADERS)
  _resp_body = json.loads(_resp['body'])
  for speaker in _resp_body:
    rdb_helper.set_pa_data(speaker['id'], speaker)


async def handle_speaker_data(request):
  json_data = await request.json()
  topic = json_data['e']
  set_data = json_data['v']
  try:
    if topic == ADD_TOPIC:
      rdb_helper.set_pa_data(set_data['id'], set_data)
      logging.info("PA speaker data added successful")
      return web.Response(headers=HEADERS, body=json.dumps(True))
    elif topic == UPDATE_TOPIC:
      get_data = rdb_helper.get_pa_data(set_data['id'])
      get_data['custom'] = set_data['custom']
      rdb_helper.set_pa_data(get_data['id'], get_data)
      logging.info("PA speaker data updated successful")
      return web.Response(headers=HEADERS, body=json.dumps(True))
    elif topic == REMOVE_TOPIC:
      rdb_helper.del_pa_data(set_data['id'])
      logging.info("PA speaker data removed successful")
      return web.Response(headers=HEADERS, body=json.dumps(True))
    else:
      raise Exception("The request you received does not contain a topic. "
                      "Please check the request again.")
  except:
    logging.exception("Fail to add Speaker data : %s ", set_data)
    return web.Response(headers=HEADERS, body=json.dumps(False))


def main():
  loop = asyncio.get_event_loop()
  app = web.Application(loop=loop, client_max_size=1024 ** 3)

  app.router.add_route("POST", "/pa/alarm/upload", set_alarm)
  app.router.add_route("POST", "/pa/alarm/stream", stream_alarm)
  app.router.add_route("POST", "/pa/alarm/stop", stop_alarm)
  app.router.add_route("POST", "/pa/alarm/delete", delete_alarm)
  app.router.add_route("GET", "/pa/alarm/list", get_alarm_list)
  app.router.add_route("POST", "/pa/group/create", create_group)
  app.router.add_route("POST", "/pa/group/update/name", update_group_name)
  app.router.add_route("POST", "/pa/group/update/speaker", update_group_speaker)
  app.router.add_route("POST", "/pa/group/delete", delete_group)
  app.router.add_route("GET", "/pa/group/list", get_group_list)
  app.router.add_route("POST", "/pa/reserve/create", create_reserve)
  app.router.add_route("GET", "/pa/reserve/list", get_reserve_list)
  app.router.add_route("POST", "/pa/reserve/delete", delete_reserve)
  app.router.add_route("POST", "/pa/reserve/clear", clear_reserve)
  app.router.add_route("POST", "/pa/reserve/pause", pause_reserve)
  app.router.add_route("POST", "/pa/reserve/stop", stop_reserve)
  app.router.add_route("POST", "/pa/event/speaker", handle_speaker_data)
  app.router.add_route("POST", "/pa/voice/stream", stream_voice)
  app.router.add_route("POST", "/pa/voice/stop", stop_voice)
  app.router.add_route("POST", "/pa/list/add", add_playlist)
  app.router.add_route("POST", "/pa/list/remove", remove_playlist)
  app.router.add_route("GET", "/pa/list", get_playlist)
  app.router.add_route("GET", "/pa/stream/status", get_stream_status)
  app.router.add_route("GET", "/ping", ping)

  cors = aiohttp_cors.setup(app, defaults={
    "*": aiohttp_cors.ResourceOptions(
      allow_credentials=True,
      expose_headers="*",
      allow_headers="*"
    )
  })
  for r in app.router.routes():
    cors.add(r)

  # SSL is optional in this portfolio edition. Provide PA_SSL_CERT / PA_SSL_KEY
  # (never commit real private keys). Without them the server runs plain HTTP.
  ssl_context = None
  if os.path.exists(SSL_CERT) and os.path.exists(SSL_KEY):
    ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ssl_context.load_cert_chain(SSL_CERT, SSL_KEY)

  web.run_app(app, host=SERVER_HOST, port=SERVER_PORT, ssl_context=ssl_context)


if __name__ == '__main__':
  file_name = 'PA_server.log'
  base_dir = os.path.join(DIR_PATH, 'log')
  _setup_logging(base_dir, file_name)
  _set_media_dir()
  pa_data_init()
  reserve.init()
  scheduler.start()
  main()
