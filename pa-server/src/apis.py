# -*- coding: utf-8 -*-
#
# PA audio server — domain logic + event forwarding.
#
# Business operations (alarm files, speaker groups, reservations, playlists) and
# the fan-out of change events to the upstream console via HTTP.

import os
import json
import datetime
import logging
import logging.handlers
import uuid
import requests
import time
import asyncio

import reserve
import constant
import rdb_helper

from constant import GROUP, ST_GRP, RES


ALARM_ADD = '''alarm.added'''
ALARM_UPDATE = '''alarm.changed'''
ALARM_REMOVE = '''alarm.removed'''
GROUP_ADD = '''group.added'''
GROUP_UPDATE = '''group.changed'''
GROUP_REMOVE = '''group.removed'''
RESERVE_ADD = '''reserve.added'''
RESERVE_UPDATE = '''reserve.changed'''
RESERVE_REMOVE = '''reserve.removed'''
STREAMING_UPDATE = '''streaming.changed'''
FAILED_LIST = '''failed.list'''
ADD_PLAYLIST = '''list.add'''
REMOVE_PLAYLIST = '''list.remove'''
FILE_NOT_EXIST = '''file.none'''


HEADERS = {
  'Content-Type': 'application/json'
}
# RES is reservation sound. reservation sound is only group.
GROUP_TYPE = [GROUP, ST_GRP, RES]


async def send_streaming_update(value, cast_type, cast_id):
  _data = {
      "status": value,
      "groupIdList": []
  }
  if cast_type in GROUP_TYPE:
    _data["groupIdList"] = cast_id
  # TODO: remove
  if cast_type == RES:
    _data["castType"] = cast_type
  logging.info("## Send streaming update event. value : %s", _data)
  _ret = await send_request(STREAMING_UPDATE, _data)
  return _ret


def send_streaming_now_res(group_id_list):
  _data = {
      "status": True,
      "groupIdList": group_id_list
  }
  asyncio.ensure_future(send_request(STREAMING_UPDATE, _data))


async def send_failed_list(value):
  await send_request(FAILED_LIST, value)


async def send_request(topic, value):
  url = "{}/paserver/event".format(constant.API_SERVER)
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


async def delete_alarm(id_list):
  try:
    remove_list = []
    for pa_alarm_id in id_list:
      pa_alarm_data = rdb_helper.get_alarm_list_data(pa_alarm_id)
      if os.path.exists(pa_alarm_data['file_path']):
        os.remove(pa_alarm_data['file_path'])
      else:
        logging.warning("File is not exists. Name : %s, Path : %s",
                        pa_alarm_data['name'], pa_alarm_data['file_path'])
      rdb_helper.delete_alarm_data(pa_alarm_id)
      remove_list.append(pa_alarm_id)
    await send_request(ALARM_REMOVE, remove_list)
    await remove_playlist(remove_list)
    return True
  except:
    logging.exception("Failed to remove alarm file.")
    return False


async def get_alarm_list():
  pa_alarm_list = rdb_helper.get_all_alarm_list_data()
  new_list = []
  for k, v in pa_alarm_list.items():
    new_list.append(v)
  return new_list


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


def _get_group_to_dict(group_list):
  new_list = []
  for group in group_list:
    new_list.append({
      'id': group.id,
      'name': group.name,
      'speaker_id_list': json.loads(group.speaker_id_list)
    })
  return new_list


async def create_group(pa_group_name):
  try:
    pa_group_id = uuid.uuid4().hex
    _data = {
      'id': pa_group_id,
      'name': pa_group_name,
      'speaker_id_list': json.dumps([])
    }
    rdb_helper.set_pa_groups_data(pa_group_id, _data)
    _data['speaker_id_list'] = []
    _send_list = [_data]
    await send_request(GROUP_ADD, _send_list)
    return True
  except:
    logging.exception("Failed to create group.")
    return False


async def update_group_name(pa_group_id, pa_group_name):
  try:
    _data = rdb_helper.get_pa_groups_data(pa_group_id)
    _data['name'] = pa_group_name
    rdb_helper.set_pa_groups_data(pa_group_id, _data)
    _send_list = [_data]
    await send_request(GROUP_UPDATE, _send_list)
    return True
  except:
    logging.exception("Failed to update group name.")
    return False


async def update_group_speaker(pa_group_id, pa_speaker_id_list):
  try:
    _data = rdb_helper.get_pa_groups_data(pa_group_id)
    _data['speaker_id_list'] = json.dumps(pa_speaker_id_list)
    _ret = rdb_helper.set_pa_groups_data(pa_group_id, _data)
    # TODO: send each speaker
    _send_list = [_data]
    await send_request(GROUP_UPDATE, _send_list)
    return True
  except:
    logging.exception("Failed to update speaker id in group.")
    return False


async def delete_group(pa_group_id_list):
  try:
    for pa_group_id in pa_group_id_list:
      rdb_helper.delete_pa_groups_data(pa_group_id)
    # TODO: speaker update event
    await send_request(GROUP_REMOVE, pa_group_id_list)
    return True
  except:
    logging.exception("Failed to delete group.")
    return False


async def get_group_list():
  _pa_group_list = []
  pa_group_id_list = rdb_helper.get_all_pa_groups_data()
  for k, v in pa_group_id_list.items():
    data = {
      "id": k,
      "name": v['name'],
      "speaker_id_list": json.loads(v['speaker_id_list'])
    }
    _pa_group_list.append(data)
  return _pa_group_list


async def create_reserve(data):
  try:
    typ = data['type']
    name = data['name']
    hour = data['hour']
    minute = data['minute']
    pause = data['pause']
    repeat = data['repeat']
    alarm_id = data['alarm_id']
    group_id_list = data['group_id_list']

    ret = await reserve.add_reserve(int(typ), int(hour), int(minute),
                                    group_id_list, alarm_id, int(repeat),
                                    name, int(pause))
    # TODO:
    # await send_event(int(hour), int(minute), group_id_list)
    _send_list = [ret]
    await send_request(RESERVE_ADD, _send_list)
    return True
  except:
    logging.exception("Failed to create reserve.")
    return False


async def send_event(hour, minute, group_id_list):
  cur_date = datetime.datetime.now()
  target_time = datetime.datetime(cur_date.year, cur_date.month, cur_date.day,
                                  hour, minute).timestamp()
  gap = target_time - cur_date.timestamp()
  asyncio.get_event_loop().call_later(gap, send_streaming_now_res,
                                      group_id_list)


async def delete_reserve(id_list):
  try:
    for _id in id_list:
      await reserve.remove_reserve(_id)
    await send_request(RESERVE_REMOVE, id_list)
    return True
  except:
    logging.exception("Failed to remove reserve.")
    return False


async def delete_reserve_cache(_id):
  try:
    await send_request(RESERVE_REMOVE, [_id])
    return True
  except:
    logging.exception("Failed to remove reserve cache.")
    return False


async def stop_reserve(_id):
  logging.info("## stop reserve : %s", _id)
  ret = await reserve.get_reserve(_id)
  if ret:
    logging.info("## stop reserve send request : %s. ret : %s", _id, ret)
    await send_request(RESERVE_UPDATE, [ret])
    return True
  return False


async def clear_reserve():
  key_list = await reserve.get_reserve_key_list()
  ret = await reserve.clear_reserve()
  if ret:
    await send_request(RESERVE_REMOVE, key_list)
  return ret


async def pause_reserve(_id, is_pause):
  ret = await reserve.pause_reserve(_id, is_pause)
  if ret:
    await send_request(RESERVE_UPDATE, [ret])
    return True
  return False


async def get_reserve_list():
  reserve_list = await reserve.get_reserve_list()
  return reserve_list


async def add_playlist(id_list):
  try:
    add_list = []
    for playlist_id in id_list:
      if not rdb_helper.has_play_list(playlist_id):
        rdb_helper.add_play_list(playlist_id, "")
        add_list.append(playlist_id)
    await send_request(ADD_PLAYLIST, add_list)
    return True
  except:
    logging.exception("Failed to add playlist. List : %s", id_list)
    return False


async def remove_playlist(id_list):
  try:
    remove_list = []
    for playlist_id in id_list:
      rdb_helper.remove_play_list(playlist_id)
      remove_list.append(playlist_id)
    await send_request(REMOVE_PLAYLIST, remove_list)
    return True
  except:
    logging.exception("Failed to remove playlist. List : %s.", id_list)
    return False


async def get_all_play_list():
  play_list = rdb_helper.get_all_play_list()
  new_list = []
  for k, v in play_list.items():
    new_list.append(k)
  return new_list
