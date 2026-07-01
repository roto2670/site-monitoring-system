# -*- coding: utf-8 -*-
#
# PA audio server — scheduled (reserved) broadcast engine.
#
# Wraps APScheduler's BackgroundScheduler with a Redis-backed job cache so that
# reservations survive restarts. Each reservation is a cron trigger (hour:minute,
# every day) that, when fired, resolves its speaker group -> speaker IPs and
# shells out to the native audio-cast binary, then notifies the upstream console.

import os
import json
import uuid
import time
import logging
import requests
import datetime
import subprocess

import cache
import rdb_helper

from constant import ALARM_EXE, RES, DIR_PATH
from constant import TYPE_NON_REPEAT, TYPE_REPEAT
from constant import TYPE_PAUSE, API_SERVER
from constant import GROUP, ST_GRP
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

GROUP_TYPE = [GROUP, ST_GRP, RES]
VOLUME = '''80'''
FILE_NOT_EXIST = '''file.none'''
STREAMING_UPDATE = '''streaming.changed'''
CMD_FORMAT = '''{run_file} {file_path} {volume} {ips}'''
HEADERS = {
  'Content-Type': 'application/json'
}


class Scheduler(object):
  def __init__(self):
    self.sched = BackgroundScheduler()
    self.cache = {}  # { job_id : dict, ..}

  def __del__(self):
    self.shutdown()

  def init(self):
    self.sched.start()

  def shutdown(self):
    # TODO:
    # self.sched.shutdown(wait=False)
    pass

  def _set_cache(self, job_id, typ, hour, minute, group_id_list,
                 alarm_id, repeat, name, pause):
    cur_date = datetime.datetime.now().replace(microsecond=0)
    data = {
      "id": job_id,
      "type": typ,
      "name": name,
      "repeat": repeat,
      "hour": hour,
      "minute": minute,
      "group_id_list": group_id_list,
      "alarm_id": alarm_id,
      "pause": pause,
      "created_time": str(cur_date)
    }
    self.cache[job_id] = data
    rdb_helper.add_reserve(job_id, data)

  def _remove_cache(self, job_id):
    if job_id in self.cache:
      del self.cache[job_id]
      rdb_helper.remove_reserve(job_id)

  def _fire_event(self, job_id):
    file_exist = None
    alarm_id = None
    try:
      _ips = []
      job_data = self.get_reserve(job_id)
      if job_data['pause'] == TYPE_PAUSE:
        logging.info("Not execute because this job is pause. Data : %s",
                     job_data)
        return None
      alarm_id = job_data['alarm_id']
      alarm_data = rdb_helper.get_alarm_list_data(alarm_id)
      _file_path = alarm_data['file_path']
      if not os.path.exists(_file_path):
        file_exist = False
        raise Exception("Alarm File doesn't exist")
      group_id_list = job_data['group_id_list']
      for group_id in group_id_list:
        cast_data = rdb_helper.get_pa_groups_data(group_id)
        id_list = cast_data['speaker_id_list']
        id_list = json.loads(id_list)
        for _id in id_list:
          speaker = rdb_helper.get_pa_data(_id)
          if speaker:
            if 'custom' in speaker and 'ip' in speaker['custom']:
              _ips.append(speaker['custom']['ip'])
            else:
              logging.warning("The speaker does not have an IP value. ID : %s",
                              speaker['name'])
              raise Exception()
          else:
            logging.warning("The speaker ID value is invalid.: %s", speaker['id'])
            raise Exception("Failed Stream alarm")
      ips = ' '.join(list(set(_ips)))
      alarm_data = rdb_helper.get_alarm_list_data(alarm_id)
      _file_path = alarm_data['file_path']
      log = open(DIR_PATH + r'/log/PA_server.log', 'a+')
      cmd_line = CMD_FORMAT.format(run_file=ALARM_EXE,
                                   file_path=_file_path,
                                   volume=VOLUME,
                                   ips=ips)
      proc = subprocess.Popen(cmd_line, stdout=log, stderr=log)
      send_streaming_update_res(True, RES, group_id_list)
      cache.set_stream_data(RES, group_id_list, job_id, alarm_id, True, proc)
      log.close()
    except:
      if not file_exist:
        send_request(FILE_NOT_EXIST, alarm_id)
      logging.exception("Fail to fire reserved event. reserve_id : %s", job_id)

  def init_add(self, job_id, data):
    try:
      trigger = CronTrigger(day_of_week='mon-sun', hour=data['hour'],
                            minute=data['minute'])
      self.sched.add_job(self._fire_event, trigger=trigger, id=job_id,
                         args=[job_id])
      self.cache[job_id] = data
      logging.info("Scheduled task init added successfully. ID : %s", job_id)
      return True
    except:
      logging.exception("Failed to init add reserve. Data : %s",
                        data)
      return False

  def add(self, typ, hour, minute, group_id_list, alarm_id, repeat, name, pause):
    try:
      job_id = uuid.uuid4().hex
      trigger = CronTrigger(day_of_week='mon-sun', hour=hour, minute=minute)
      self.sched.add_job(self._fire_event, trigger=trigger, id=job_id,
                         args=[job_id])
      self._set_cache(job_id, typ, hour, minute, group_id_list,
                      alarm_id, repeat, name, pause)
      logging.info("Scheduled task added successfully. ID : %s", job_id)
      return self.get_reserve(job_id)
    except:
      logging.exception("Failed to add reserve. H : %s, M : %s Type : %s",
                        hour, minute, typ)
      return False

  def remove(self, job_id):
    try:
      self._remove_cache(job_id)
      self.sched.remove_job(job_id)
      logging.info("Scheduled Task Deleted Successfully. ID : %s", job_id)
      return True
    except:
      logging.exception("Failed to remove reserve. ID : %s", job_id)
      return False

  def remove_cache(self, job_id):
    try:
      self._remove_cache(job_id)
      logging.info("Cache data deletion completed. ID : %s", job_id)
      return True
    except:
      logging.exception("Failed to remove data cache. ID : %s", job_id)
      return False

  def clear(self):
    try:
      self.cache.clear()
      self.sched.remove_all_jobs()
      return True
    except:
      logging.exception("Failed to clear reserve.")
      return False

  def pause(self, job_id, is_pause):
    _reserve = self.get_reserve(job_id)
    if _reserve:
      _reserve['pause'] = is_pause
      self.cache[job_id] = _reserve
      rdb_helper.add_reserve(job_id, _reserve)
      return _reserve
    else:
      return False

  def stop(self, job_id):
    _reserve = self.get_reserve(job_id)
    logging.info("## stop. id : %s, reserve : %s", job_id, _reserve)
    if _reserve['type'] == TYPE_NON_REPEAT:
      logging.info("## stop non repeat type. id : %s", job_id)
      _reserve['pause'] = True
      self.cache[job_id] = _reserve
      rdb_helper.add_reserve(job_id, _reserve)
    return None

  def get_reserve(self, job_id):
    if job_id in self.cache:
      return self.cache[job_id]
    return None

  def get_list(self):
    return list(self.cache.values())

  def get_key_list(self):
    return list(self.cache.keys())


SCHEDULER = Scheduler()


async def add_reserve(typ, hour, minute, group_id_list, alarm_id, repeat, name,
                      pause):
  return SCHEDULER.add(typ, hour, minute, group_id_list, alarm_id, repeat,
                       name, pause)


async def get_reserve_list():
  return SCHEDULER.get_list()


async def get_reserve(job_id):
  return SCHEDULER.get_reserve(job_id)


async def get_reserve_key_list():
  return SCHEDULER.get_key_list()


async def remove_reserve(job_id):
  return SCHEDULER.remove(job_id)


async def remove_cache(job_id):
  return SCHEDULER.remove_cache(job_id)


async def clear_reserve():
  return SCHEDULER.clear()


async def pause_reserve(job_id, is_pause):
  return SCHEDULER.pause(job_id, is_pause)


async def stop_reserve(job_id):
  return SCHEDULER.stop(job_id)


def init():
  SCHEDULER.init()
  reserve_list = rdb_helper.get_all_reserve_list()
  for job_id, _reserve in reserve_list.items():
    SCHEDULER.init_add(job_id, _reserve)


def send_streaming_update_res(value, cast_type, cast_id):
  _data = {
      "status": value,
      "groupIdList": cast_id,
      "castType": cast_type
  }
  logging.info("## Send streaming update event. value : %s", _data)
  _ret = send_request(STREAMING_UPDATE, _data)
  return _ret


def send_request(topic, value):
  url = "{}/paserver/event".format(API_SERVER)
  data = [
    {
      "topic": topic,
      "value": value,
      "_t": time.time()
    }
  ]
  try:
    logging.info("send request. topic : %s, value : %s", topic, value)
    resp = requests.post(url, headers=HEADERS,
                         data=json.dumps(data, default=default),
                         verify=False)
    if resp.ok:
      return True
    else:
      logging.warning("Failed to requests event. Topic : %s, Code : %s, Text : %s",
                      topic, resp.status_code, resp.text)
      return False
  except:
    logging.exception("Failed to requests event. topic : %s, url : %s, data : %s",
                      topic, url, data)
    return False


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


def stop():
  SCHEDULER.shutdown()
