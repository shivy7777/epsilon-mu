"""Bounded scalar-loop observer; its counters are not independent coverage proof."""
from math import isfinite


class LoopTrace:
    def __init__(self, specs):
        self.starts = {}
        self.headers = {}
        self.frames = {}
        self.rows = {}
        self.serial = 0
        self.complete = True
        self.coverage = {scope: {'headers': 0, 'entries': 0, 'outcomes': 0}
                         for scope, *_ in specs}
        for scope, header, first, position, velocity, timestep in specs:
            spec = (scope, position, velocity, timestep)
            self.starts.setdefault(first, []).append(spec)
            self.headers.setdefault(header, []).append(spec)

    def observe(self, frame, event):
        if not self.complete:
            return
        if event == 'call':
            self.serial += 1
            self.frames[frame] = (self.serial, {})
        if frame not in self.frames:
            self.complete = False
            return
        invocation, pending = self.frames[frame]
        if event == 'exception' and pending:
            self.complete = False
            return
        if event == 'return':
            if pending:
                self.complete = False
            del self.frames[frame]
        if event != 'line':
            return
        line = frame.f_lineno
        for scope, _, velocity, _ in self.headers.get(line, ()):
            self.coverage[scope]['headers'] += 1
            if scope not in pending:
                continue
            q, old, h = pending.pop(scope)
            new = frame.f_locals.get(velocity)
            row = self.rows[scope, invocation]
            self.coverage[scope]['outcomes'] += 1
            if not all(type(v) is int or type(v) is float and isfinite(v) for v in (q, old, h, new)):
                row['unknown'] += 1
            elif h == 0 or (q == 0 and new != old) or (q != 0 and new == old):
                row['unknown'] += 1
            elif q != 0:
                inward = (new < old) ^ (q < 0) ^ (h < 0)
                row['inward' if inward else 'outward'] += 1
        for scope, pos, vel, dt in self.starts.get(line, ()):
            if scope in pending or len(self.rows) >= 2048:
                self.complete = False
                return
            row = self.rows.setdefault((scope, invocation), dict(scope=scope, invocation=invocation,
                entered=0, inward=0, outward=0, unknown=0))
            row['entered'] += 1
            self.coverage[scope]['entries'] += 1
            pending[scope] = tuple(frame.f_locals.get(k, frame.f_globals.get(k)) for k in (pos, vel, dt))
