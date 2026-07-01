# -*- coding: utf-8 -*-
"""Redis 접근 계층.

- IP → 스트리밍 URL 매핑 (hash)
- 카메라 IP → 요청 클라이언트 집합 (set)

FFmpeg 프로세스 객체는 프로세스 내부 메모리(cache.py)에 두고,
프로세스 재시작 후에도 복원 가능한 메타데이터만 Redis 에 보관한다.
"""

import json
import logging

import redis

from constant import REDIS_HOST, REDIS_PORT, STREAM_REDIS_DB


class RedisStore(object):
  def __init__(self, host, port, db):
    self.store = redis.StrictRedis(host=host, port=port, db=db)

  async def set_data(self, name, key, value):
    try:
      _ret = self.store.hset(name, key, json.dumps(value))
      return True if _ret else False
    except Exception:
      logging.exception("Raise error while set data. key : %s, data : %s",
                        key, value)

  async def add_members(self, name, value):
    _ret = self.store.sadd(name, value)
    return True if _ret else False

  async def get_members(self, name):
    _data = self.store.smembers(name)
    if _data is None:
      return None
    return _data

  def del_members(self, name, value):
    _ret = self.store.srem(name, value)
    return _ret

  async def has_data(self, name, key):
    ret = self.store.hexists(name, key)
    return True if ret else False

  async def delete_data(self, name, key):
    ret = self.store.hdel(name, key)
    return True if ret else False

  async def get_data(self, name, key):
    _ret = await self.has_data(name, key)
    if _ret:
      _data = self.store.hget(name, key)
      if _data is None:
        return None
      return json.loads(_data)
    else:
      return None

  async def exists(self, name):
    ret = self.store.exists(name)
    return ret

  async def set(self, name, value, expire_time):
    ret = self.store.set(name, json.dumps(value), expire_time)
    return ret

  async def get_all(self, name):
    datas = self.store.hgetall(name)
    ret = {k.decode("utf-8"): json.loads(v.decode("utf-8"))
           for k, v in datas.items()}
    return ret

  async def get_data_of_values(self, name):
    values = self.store.hvals(name)
    if values:
      value_list = []
      for value in values:
        value_list += json.loads(value)
      return list(set(value_list))
    else:
      return []

  async def clear_data(self, name):
    _ret = self.store.delete(name)
    return _ret


STREAM_DATA = RedisStore(REDIS_HOST, REDIS_PORT, STREAM_REDIS_DB)
__IP_TO_DATA__ = '__IP_TO_DATA__'


# common
async def del_data(name):
  await STREAM_DATA.clear_data(name)
  return True


# ip_to_url block
async def set_ip_to_stream_data(key, value):
  await STREAM_DATA.set_data(__IP_TO_DATA__, key, value)
  return True


async def get_ip_to_stream_data(key):
  _ret = await STREAM_DATA.get_data(__IP_TO_DATA__, key)
  return _ret


# client_request_ip block
async def set_client_req_ip_data(key, value):
  await STREAM_DATA.add_members(key, value)
  return True


async def get_client_req_ip_data(key):
  _ret = await STREAM_DATA.get_members(key)
  if _ret:
    value_set = set([])
    for value in _ret:
      value_set.add(value.decode('utf-8'))
    return list(value_set)
  else:
    return []


async def del_client_req_ip_data(key, value):
  _ret = STREAM_DATA.del_members(key, value)
  return _ret
