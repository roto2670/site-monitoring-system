# -*- coding: utf-8 -*-
#
# PA audio server — in-memory stream state.
#
# A single broadcast can be active at a time; this module holds the process
# handle and metadata (cast type/id, uuid, alarm id, send flag) for it.

__STREAM_DATA__ = {}


def set_stream_data(cast_type, cast_id, _uuid, alarm_id, is_send=False,
                    proc=None):
  __STREAM_DATA__['cast_type'] = cast_type
  __STREAM_DATA__['cast_id'] = cast_id
  __STREAM_DATA__['uuid'] = _uuid
  __STREAM_DATA__['alarm_id'] = alarm_id
  __STREAM_DATA__['is_send'] = is_send
  if proc:
    __STREAM_DATA__['proc'] = proc


def get_all_stream_data():
  return __STREAM_DATA__


def set_send(is_send=False):
  if __STREAM_DATA__:
    __STREAM_DATA__['is_send'] = is_send


def set_stream_data_proc(proc):
  __STREAM_DATA__['proc'] = proc


def get_stream_data_proc():
  if 'proc' in __STREAM_DATA__:
    return __STREAM_DATA__['proc']
  else:
    return None


def del_all_stream_data():
  __STREAM_DATA__.clear()
