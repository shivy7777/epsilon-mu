"""Bounded scalar-loop observer; its counters are not independent coverage proof."""
from math import isfinite


class LoopTrace:
    def __init__(self, specs, histories=()):
        self.history_specs = {spec['line']: spec for spec in histories}
        self.history_events = []
        self.history_pending = {}
        self.history_steps = {}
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
        if event in ('line', 'return', 'exception'):
            self.observe_history(frame, event, invocation)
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

    def observe_history(self, frame, event, invocation):
        """Bracket the original built-in append with line/return boundaries."""
        def same(a, b):
            return type(a) is type(b) and (a.hex() == b.hex() if type(a) is float else a == b)

        if frame in self.history_pending:
            spec, container, before, value, step, index = self.history_pending.pop(frame)
            after = frame.f_locals.get(spec['name'])
            if (event == 'exception' or after is not container or type(after) is not list
                    or len(after) != len(before)+1 or not same(after[-1], value)
                    or not all(same(a, b) for a, b in zip(after[:-1], before))):
                self.complete = False
                return
            self.history_events.append(dict(scope=spec['scope'], component=spec['component'],
                invocation=invocation, step=step, index=index, line=spec['line'], value=after[-1]))
        if event != 'line' or frame.f_code.co_name != '<module>':
            return
        for spec in self.history_specs.values():
            key = (frame, spec['scope'])
            if frame.f_lineno == spec['header']:
                self.history_steps[key] = self.history_steps.get(key, 0)+1
            if frame.f_lineno != spec['line']:
                continue
            container = frame.f_locals.get(spec['name'])
            value = frame.f_locals.get(spec['component'])
            index = frame.f_locals.get(spec['index'])
            if (type(container) is not list or type(value) not in (int, float)
                    or type(index) is not int or len(container) >= 256
                    or len(self.history_events) >= 256 * len(self.history_specs)):
                self.complete = False
                return
            self.history_pending[frame] = (spec, container, tuple(container), value,
                                          self.history_steps.get(key, 0), index)
