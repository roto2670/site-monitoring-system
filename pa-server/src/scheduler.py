# -*- coding: utf-8 -*-
#
# PA audio server — background process watchdog.
#
# Every INTERVAL seconds, checks whether the currently active broadcast process
# is still alive. When it exits, notifies the upstream console that streaming
# has stopped and clears the in-memory stream state. Reservation broadcasts get
# extra teardown handling.

import asyncio
import logging

import apis
import cache
import reserve
from constant import RING, WAVE_FILE, RES, DIR_PATH

INTERVAL = 5


def proc_check_scheduler():
  logging.info("proc chk scheduler start")
  asyncio.ensure_future(_proc_check_scheduler())


async def _proc_check_scheduler():
  stream_data = cache.get_all_stream_data()
  if stream_data:
    proc = stream_data['proc']
    if proc.poll() is None:
      is_send = stream_data['is_send']
      if not is_send:
        cache.set_send(True)
        await apis.send_streaming_update(True, stream_data['cast_type'],
                                         stream_data['cast_id'])
      logging.info("process is still work")
    else:
      if stream_data['alarm_id'] == 'record':
        logging.info("Voice streaming in progress.")
      elif stream_data['cast_type'] == RES:
        logging.info("Reserve streaming process is shutting down.")
        logging.info("## stop reserve...")
        await reserve.stop_reserve(stream_data['uuid'])
        logging.info("## stop api reserve...")
        await apis.stop_reserve(stream_data['uuid'])
        await apis.send_streaming_update(False, stream_data['cast_type'],
                                         stream_data['cast_id'])
        cache.del_all_stream_data()
        logging.info("proc is dead. stream data clear complete")
      else:
        logging.info("Alarm streaming process is shutting down.")
        await apis.send_streaming_update(False, stream_data['cast_type'],
                                         stream_data['cast_id'])
        cache.del_all_stream_data()
        logging.info("proc is dead. stream data clear complete")
  else:
    logging.info("The process currently being streamed does not exist.")
  asyncio.get_event_loop().call_later(INTERVAL, proc_check_scheduler)


def start():
  proc_check_scheduler()
