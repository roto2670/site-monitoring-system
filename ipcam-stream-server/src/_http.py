# -*- coding: utf-8 -*-
"""aiohttp 기반 비동기 HTTP 클라이언트 래퍼 (상위 API 서버 호출용)."""

import logging
import aiohttp


GET = 'get'
POST = 'post'
DELETE = 'delete'


async def get(url, headers=None):
  ret = await request(GET, url, headers)
  return ret


async def post(url, headers=None, body=None):
  ret = await request(POST, url, headers, body)
  return ret


async def delete(url, headers=None, body=None):
  ret = await request(DELETE, url, headers, body)
  return ret


def _build_response(status, headers, body):
  _headers = {}
  for _k, _v in headers.items():
    _headers[_k.decode('utf-8')] = _v.decode('utf-8')
  return {'status': status,
          'headers': _headers,
          'body': body}


async def request(method, url, headers=None, body=None, params=None):
  _headers = headers or {}
  logging.debug("Requests:\n#REQ %s\n#REQ url: %s\n#REQ headers: %s\n#REQ body: %s",
                method, url, headers, body)
  async with aiohttp.ClientSession(
      connector=aiohttp.TCPConnector(verify_ssl=False)) as session:
    if method == GET:
      async with session.get(url, headers=_headers, params=params) as resp:
        if resp.headers['Content-Type'] == 'application/octet-stream':
          _body = await resp.read()
        else:
          _body = await resp.text()
        _resp = _build_response(resp.status, dict(resp.raw_headers), _body)
    elif method == POST:
      async with session.post(url, headers=_headers, data=body) as resp:
        _body = await resp.text()
        _resp = _build_response(resp.status, dict(resp.raw_headers), _body)
    elif method == DELETE:
      async with session.delete(url, headers=_headers) as resp:
        _body = await resp.text()
        _resp = _build_response(resp.status, dict(resp.raw_headers), _body)
  return _resp
