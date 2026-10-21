"""Serve only reviewed immutable JavaScript bytes within the existing local Job.

This is a presentation cache, never a model/source readiness cache. Dynamic
requests and control routes always retain their original guards and authority.
"""
import asyncio
import hashlib
from types import MappingProxyType


ALLOWED = frozenset({
    '/Team-named-ROI-operator-v9.js',
    '/Team-operator-summary-report-v5.js',
    '/product-capture-advisory-v1.js',
    '/product-capture-advisory-binding-v1.js',
    '/Team-product-navigation-v1.js',
    '/operator-saved-report-pdf-v1.js',
    '/original-saved-report-downloads-v2.js',
})


def require(value, code):
    if value is not True:
        raise ValueError('frozen_operator_assets_' + code)


class FrozenOperatorAssets:
    def __init__(self, outer, *, rows, read_source, verify_startup,
                 gate, tasks, authorized=False):
        require(authorized is True, 'Root_authority')
        require(outer.gate is gate and outer.tasks is tasks,
                'same_existing_owner_gate_tasks')
        require(type(rows) in (list, tuple) and 1 <= len(rows) <= len(ALLOWED),
                'bounded_assets')
        verify_startup()
        assets = {}
        for row in rows:
            require(type(row) is dict and set(row) == {'route', 'source'},
                    'exact_asset_row')
            route, pin = row['route'], row['source']
            require(type(route) is str and route in ALLOWED and route not in assets,
                    'exact_unique_presentation_route')
            require(type(pin) is dict and set(pin) == {'path', 'sha256', 'bytes'}
                    and type(pin['bytes']) is int and 0 < pin['bytes'] <= 65536,
                    'bounded_source_pin')
            raw = read_source(pin)
            require(type(raw) is bytes and len(raw) == pin['bytes']
                    and hashlib.sha256(raw).hexdigest() == pin['sha256'],
                    'startup_FD_SHA_readback')
            assets[route] = raw
        self.outer, self.gate, self.tasks = outer, gate, tasks
        self.assets = MappingProxyType(assets)

    def __getattr__(self, name):
        return getattr(self.outer, name)

    @staticmethod
    async def reply(send, status, body, javascript=False):
        await send({'type': 'http.response.start', 'status': status, 'headers': [
            (b'content-type', b'application/javascript; charset=utf-8' if javascript
             else b'text/plain; charset=utf-8'),
            (b'cache-control', b'no-store'), (b'x-content-type-options', b'nosniff'),
        ]})
        await send({'type': 'http.response.body', 'body': body})

    async def __call__(self, scope, receive, send):
        route = scope.get('path', '')
        if (scope.get('type') != 'http' or scope.get('method') != 'GET'
                or scope.get('query_string', b'') or route not in self.assets):
            return await self.outer(scope, receive, send)
        headers = {k.lower(): v for k, v in scope.get('headers', [])}
        if (scope.get('client', ('', 0))[0] not in ('127.0.0.1', '::1')
                or headers.get(b'host') != b'127.0.0.1:8908'
                or headers.get(b'origin') not in (None, b'http://127.0.0.1:8908')
                or headers.get(b'sec-fetch-site') not in (None, b'same-origin', b'none')):
            return await self.reply(send, 403, b'local_same_origin_only')
        if not self.gate.admit():
            return await self.reply(send, 503, b'local_owner_draining')

        async def work():
            try:
                return await self.reply(send, 200, self.assets[route], True)
            finally:
                self.gate.leave()

        coroutine = work()
        try:
            task = asyncio.create_task(coroutine)
        except BaseException:
            coroutine.close()
            self.gate.leave()
            raise
        self.tasks.add(task)

        def done(completed):
            self.tasks.discard(completed)
            if not completed.cancelled():
                completed.exception()

        task.add_done_callback(done)
        return await asyncio.shield(task)
