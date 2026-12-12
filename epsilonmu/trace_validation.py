"""Validate observation coherence, NOT completeness or execution coverage.

The child's complete flag and counters are all from the same observer. Matching
them cannot rule out coherently omitted steps, invocations, or entire scopes.
"""


def validated_trace(plan, trace):
    keys = {'schema', 'complete', 'run_id', 'source_digest', 'coverage', 'rows'}
    if plan.get('histories'):
        keys.add('history_events')
    if not isinstance(trace, dict) or set(trace) != keys:
        return None
    if (type(trace['schema']) is not int or trace['schema'] != 1 or
            trace['complete'] is not True or trace['run_id'] != plan['run_id'] or
            trace['source_digest'] != plan['digest']):
        return None
    scopes = [spec[0] for spec in plan['specs']]
    if (len(scopes) != len(set(scopes)) or not isinstance(trace['coverage'], dict) or
            set(trace['coverage']) != set(scopes) or not isinstance(trace['rows'], list) or
            len(trace['rows']) > 2048):
        return None
    totals = {scope: {'entries': 0, 'outcomes': 0} for scope in scopes}
    seen = set()
    for row in trace['rows']:
        if not isinstance(row, dict) or set(row) != {
                'scope', 'invocation', 'entered', 'inward', 'outward', 'unknown'}:
            return None
        scope, invocation = row['scope'], row['invocation']
        if (not isinstance(scope, str) or scope not in totals or type(invocation) is not int or invocation < 1 or
                (scope, invocation) in seen):
            return None
        seen.add((scope, invocation))
        counts = [row[key] for key in ('entered', 'inward', 'outward', 'unknown')]
        if (any(type(value) is not int or value < 0 for value in counts) or
                row['entered'] == 0 or row['entered'] != sum(counts[1:])):
            return None
        totals[scope]['entries'] += row['entered']
        totals[scope]['outcomes'] += sum(counts[1:])
    for scope in scopes:
        counters = trace['coverage'][scope]
        if (not isinstance(counters, dict) or set(counters) != {
                'headers', 'entries', 'outcomes'} or
                any(type(value) is not int or value < 0 for value in counters.values()) or
                counters['entries'] != totals[scope]['entries'] or
                counters['outcomes'] != totals[scope]['outcomes'] or
                counters['headers'] < counters['entries']):
            return None
    return trace
