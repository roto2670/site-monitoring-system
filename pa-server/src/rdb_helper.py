# -*- coding: utf-8 -*-
#
# PA audio server — Redis persistence helper.
#
# Each domain (speaker groups, alarm files, speakers, playlist, reservations)
# lives in its own Redis logical DB, stored as a hash keyed by a single
# well-known key. Values are JSON-encoded.

import json
import redis
import logging
from constant import REDIS_HOST, REDIS_PORT
from constant import PA_GROUPS_DB, ALARM_LIST_DB, PA_SPEAKERS_DB
from constant import PLAY_LIST_DB, RESERVE_DB


class RedisStore(object):
  def __init__(self, host, port, db):
    self.store = redis.StrictRedis(host=host, port=port, db=db)

  def set_data(self, name, key, value):
    try:
      _ret = self.store.hset(name, key, json.dumps(value))
      return True if _ret else False
    except:
      logging.exception("Raise error while set data. key: %s, data: %s",
                        key, value)

  def has_data(self, name, key):
    ret = self.store.hexists(name, key)
    return True if ret else False

  def get_data(self, name, key):
    _ret = self.has_data(name, key)
    if _ret:
      _data = self.store.hget(name, key)
      if _data is None:
        return None
      return json.loads(_data)
    else:
      return None

  def hdel(self, name, key):
    ret = self.store.hdel(name, key)
    return ret

  def get_all(self, name):
    datas = self.store.hgetall(name)
    ret = {k.decode("utf-8"): json.loads(v.decode("utf-8")) for k, v in datas.items()}
    return ret

  def get_data_of_values(self, name):
    values = self.store.hvals(name)
    if values:
      value_list = []
      for value in values:
        value_list += json.loads(value)
      return list(set(value_list))
    else:
      return []


PA_GROUPS = RedisStore(REDIS_HOST, REDIS_PORT, PA_GROUPS_DB)
ALARM_LIST = RedisStore(REDIS_HOST, REDIS_PORT, ALARM_LIST_DB)
PA_SPEAKERS = RedisStore(REDIS_HOST, REDIS_PORT, PA_SPEAKERS_DB)
PLAY_LIST = RedisStore(REDIS_HOST, REDIS_PORT, PLAY_LIST_DB)
RESERVE_LIST = RedisStore(REDIS_HOST, REDIS_PORT, RESERVE_DB)


PA_GROUPS_KEY = '''pa-groups'''
ALARM_LIST_KEY = '''alarm-list'''
PA_SPEAKERS_KEY = '''pa-speakers'''
PLAY_LIST_KEY = '''play-list'''
RESERVE_KEY = '''reserve'''


def set_pa_groups_data(key, value):
  PA_GROUPS.set_data(PA_GROUPS_KEY, key, value)
  return True


def get_pa_groups_data(key):
  ret = PA_GROUPS.get_data(PA_GROUPS_KEY, key)
  return ret


def delete_pa_groups_data(key):
  PA_GROUPS.hdel(PA_GROUPS_KEY, key)
  return True


def get_all_pa_groups_data():
  ret = PA_GROUPS.get_all(PA_GROUPS_KEY)
  return ret


def set_alarm_list_data(key, value):
  ALARM_LIST.set_data(ALARM_LIST_KEY, key, value)
  return True


def get_alarm_list_data(key):
  ret = ALARM_LIST.get_data(ALARM_LIST_KEY, key)
  return ret


def get_all_alarm_list_data():
  ret = ALARM_LIST.get_all(ALARM_LIST_KEY)
  return ret


def delete_alarm_data(key):
  ALARM_LIST.hdel(ALARM_LIST_KEY, key)
  return True


def del_pa_data(key):
  PA_SPEAKERS.hdel(PA_SPEAKERS_KEY, key)
  return True


def set_pa_data(key, value):
  PA_SPEAKERS.set_data(PA_SPEAKERS_KEY, key, value)
  return True


def get_pa_data(key):
  ret = PA_SPEAKERS.get_data(PA_SPEAKERS_KEY, key)
  return ret


def get_all_pa_data():
  ret = PA_SPEAKERS.get_all(PA_SPEAKERS_KEY)
  return ret


def add_play_list(key, value):
  PLAY_LIST.set_data(PLAY_LIST_KEY, key, value)
  return True


def remove_play_list(key):
  PLAY_LIST.hdel(PLAY_LIST_KEY, key)
  return True


def get_all_play_list():
  ret = PLAY_LIST.get_all(PLAY_LIST_KEY)
  return ret


def has_play_list(key):
  return PLAY_LIST.has_data(PLAY_LIST_KEY, key)


def add_reserve(key, value):
  RESERVE_LIST.set_data(RESERVE_KEY, key, value)
  return True


def remove_reserve(key):
  RESERVE_LIST.hdel(RESERVE_KEY, key)
  return True


def get_all_reserve_list():
  ret = RESERVE_LIST.get_all(RESERVE_KEY)
  return ret
