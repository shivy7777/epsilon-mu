"""Offline scoring of locked run records, independent keys and blinded adjudications."""
import argparse
import json
from pathlib import Path
from statistics import mean

from epsilonmu.reporting import decode_diagnosis

from .run import PROTOCOL, digest


def score(run, key, review):
    if run.get('protocol') != PROTOCOL:
        raise ValueError(f'Incompatible evaluation protocol. Score historical runs with their original protocol; '
                         f'this scorer requires {PROTOCOL}.')
    if key['input_hash'] != run['input_hash'] or review['input_hash'] != run['input_hash']:
        raise ValueError('Case fingerprint mismatch.')
    metrics = dict(attempts=run['attempts'], seconds=run['seconds'],
                   reported_tokens=run['reported_input']+run['reported_output'],
                   unknown_usage=run['unknown_usage'], estimated_cost=run['estimated_cost'])
    if 'error' in run:
        return dict(**metrics, completed=False)
    claims = review['claims']
    if any(type(c['supported']) is not bool or not isinstance(c['refs'],list)
           or c['supported'] and not c['refs'] for c in claims):
        raise ValueError('Supported claims require adjudicated evidence references.')
    correct = review['diagnosis'] in key['diagnoses']
    expected = key['anomaly']
    # Score the same original answer in B and C. The host report is a separate output.
    response = decode_diagnosis(run['response']) if run['mode'] in ('B','C') else None
    detected = response['defect_established'] if response is not None else review['anomaly']
    if any(x is not None and type(x) is not bool for x in (expected, detected)):
        raise ValueError('Anomaly labels must be true, false or null.')
    abstain = response['abstain'] if response is not None else review['abstain']
    appropriate = abstain == key['should_abstain']
    correct_disposition = expected is None or detected is expected
    useful = review['useful_experiments']
    trials = (len(run.get('deterministic',{}).get('experiments',[])) +
              sum(len(c['output']['experiments']) for c in run.get('agent',{}).get('calls',[])
                  if c['new_evidence']))
    if type(useful) is not int or not 0 <= useful <= trials:
        raise ValueError('Invalid adjudicated experiment count.')
    return dict(**metrics, completed=True, model_correct=review['model'] in key['models'],
                anomaly_correct=None if expected is None else detected is expected,
                false_positive=None if expected is not False else detected is True,
                false_negative=None if expected is not True else detected is not True,
                diagnosis_correct=correct, supported_diagnosis=correct and any(
                    c['supported'] and c['role']=='diagnosis' for c in claims),
                traceability=mean(bool(c['refs']) for c in claims) if claims else None,
                unsupported_claims=sum(not c['supported'] for c in claims),
                appropriate_abstention=appropriate,
                brier=(response['confidence']-int(correct and correct_disposition and appropriate))**2
                if response is not None else None,
                experiments=trials, useful_experiments=useful)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('runs',type=Path)
    parser.add_argument('keys',type=Path)
    parser.add_argument('reviews',type=Path)
    args=parser.parse_args()
    keys=json.loads(args.keys.read_text(encoding='utf8'))
    reviews=json.loads(args.reviews.read_text(encoding='utf8'))
    rows=[]
    for file in sorted(args.runs.glob('*-*-?.json')):
        raw=file.read_bytes()
        run=json.loads(raw)
        review=reviews[digest(raw)]
        metrics=score(run,keys[run['input_hash']],review)
        rows.append(dict(protocol=run['protocol'],case=run['case'],input_hash=run['input_hash'],trial=run['trial'],
                         mode=run['mode'],**metrics))
    if not rows:
        raise ValueError('No run records.')
    (args.runs/'scores.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    lines=['# Descriptive comparison','',f'Evaluation protocol: {PROTOCOL}','',
           '| Metric (mean over applicable records) | A | B | C |','|---|---:|---:|---:|']
    for field in dict.fromkeys(k for r in rows for k in r if k not in ('protocol','case','input_hash','trial','mode')):
        cells=[]
        for mode in 'ABC':
            values=[r[field] for r in rows if r['mode']==mode and r.get(field) is not None]
            cells.append(f'{mean(values):.3g} (n={len(values)})' if values else 'unavailable')
        lines.append('| '+' | '.join([field,*cells])+' |')
    pairs={}
    for r in rows:
        arms=pairs.setdefault((r['case'],r['input_hash'],r['trial']),{})
        if r['mode'] in arms:
            raise ValueError('Duplicate trial arm.')
        arms[r['mode']]=r
    lines.extend(['','## Paired change with tool access','',
                  '| Measure | Mean C minus B | Comparable pairs |','|---|---:|---:|'])
    for field in ('completed','diagnosis_correct','supported_diagnosis','traceability',
                  'unsupported_claims','appropriate_abstention','false_positive','brier','seconds'):
        changes=[arms['C'][field]-arms['B'][field] for arms in pairs.values()
                 if all(arms.get(m,{}).get(field) is not None for m in ('B','C'))]
        value=f'{mean(changes):.3g}' if changes else 'unavailable'
        lines.append(f'| {field} | {value} | {len(changes)} |')
    (args.runs/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
