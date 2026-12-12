"""Optional operator-run, loopback-only paired evaluation."""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
import time
import uuid
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from epsilonmu.agent import investigate_timestep
from epsilonmu.ai.budget import Budget
from epsilonmu.ai.client import Client, Evidence, send
from epsilonmu.ai.configuration import AIError, Config
from epsilonmu.investigation import investigate
from epsilonmu.reporting import DIAGNOSIS, INSTRUCTIONS, decode_diagnosis, scientific_report
from epsilonmu.physics_rules import relationship_coverage
from epsilonmu.pipeline import inspect_file, verify_file


ROOT = Path(__file__).resolve().parents[1]
FIELDS = {'id', 'simulation', 'context', 'units', 'assumptions', 'observation_protocol', 'criteria'}
CONFIG = Config('ollama', 'qwen3:8b', 'http://127.0.0.1:11434', 'none',
                share=('measurements', 'hypotheses', 'conclusions'), max_input=24000,
                max_output=1024, context=32768, timeout=120, requests=5)
LIMITS = dict(max_attempts=5, max_tokens=100000, deadline_seconds=300)
PROTOCOL = 'paired-diagnosis-v2'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_case(manifest):
    case = json.loads(manifest.read_text(encoding='utf8'))
    if set(case) != FIELDS or not all(isinstance(x, str) for x in case.values()):
        raise ValueError('Invalid case manifest fields.')
    source = (manifest.parent / case['simulation']).read_bytes()
    return case, source


def snapshot(case, source, pilot=False):
    text = source.decode('utf-8-sig')
    if pilot:
        # Only the two known public fixtures have an answer-bearing first-line docstring.
        first, sep, rest = text.partition('\n')
        if not (first.startswith('"""') and first.rstrip().endswith('"""') and sep):
            raise ValueError('Review changed public fixture before running.')
        text = '\n' + rest
    context = {k: case[k] for k in sorted(FIELDS - {'id', 'simulation'})}
    return text + '\n# Declared case information: ' + json.dumps(context) + '\n'


def confirm(prompt):
    print(prompt)
    try:
        return input('Approve? [y/N] ').strip().lower() == 'y'
    except EOFError:
        return False


def permit(approve, action):
    if approve(action) is not True:
        raise AIError('Action declined.')


def deterministic(path, approve):
    permit(approve, 'Inspect the selected simulation?')
    analysis = inspect_file(path)
    permit(approve, 'Execute the trusted simulation for verification?')
    report = verify_file(path, 10)
    permit(approve, 'Debug using the baseline and at most one temporary refinement execution?')
    debug = investigate_timestep(path, 1, 10, baseline=report)
    return dict(model=analysis.domain, verdict=report.outcome.value,
                coverage=relationship_coverage(analysis, report.checks),
                checks=[asdict(c) for c in report.checks], diagnosis=debug.explanation,
                hypotheses=[asdict(h) for h in debug.state.hypotheses],
                experiments=[asdict(x) for x in debug.experiments])


def trial(mode, text, approve=confirm, transport=send, limits=None):
    limits = LIMITS if limits is None else limits
    budget = Budget(**limits)
    # Capture only the final diagnostic answer in the operator's private result.
    # Never persist request headers, server metadata or hidden thinking.
    def diagnostic_transport(url, headers, body, timeout):
        reply = transport(url, headers, body, timeout)
        message = reply.get('message') if isinstance(reply, dict) else None
        if isinstance(message, dict) and isinstance(message.get('content'), str):
            result['raw_diagnostic_content'] = message['content']
        return reply

    client = Client(CONFIG, transport, budget=budget)
    actions = []
    def tool(action):
        allowed = approve(action) is True
        actions.append(dict(action=action, approved=allowed))
        return allowed
    permissions = {'A':['inspect','verify','debug (one refinement)'], 'B':[],
                   'C':['bounded agent registry','terminal synthesis']}
    result = dict(protocol=PROTOCOL, mode=mode, tools=actions, available_tools=permissions[mode], limits=limits,
                  max_steps=4 if mode=='C' else None, simulation_timeout_seconds=10,
                  seconds=None)
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'simulation.py'
        path.write_bytes(text.encode())
        try:
            if mode == 'A':
                result['deterministic'] = deterministic(path, tool)
            else:
                records = ()
                if mode == 'C':
                    agent = investigate(path, client, approve, tool)
                    result['agent'] = agent
                    if not agent['overall'] or 'declined' in agent['stop'].lower() or agent['stop']=='cancelled':
                        raise AIError('Investigation incomplete.')
                    records = (json.dumps({k: agent.get(k) for k in (
                        'overall','coverage','findings','calls','hypotheses','synthesis')}, default=str),)
                elif mode != 'B':
                    raise ValueError('Unknown evaluation mode.')
                evidence = Evidence(measurements=(text,), conclusions=records)
                if mode == 'C':
                    result['scientific_report'] = scientific_report(agent)
                client.transport = diagnostic_transport
                result['response'] = client.propose(evidence, approve, INSTRUCTIONS, DIAGNOSIS,
                                                    decode_diagnosis)
                if mode == 'C':
                    result['scientific_report'] = scientific_report(agent, result['response'])
        except AIError as exc:
            result['error'] = str(exc)
            if 'raw_diagnostic_content' in result and 'response' not in result:
                result['diagnostic_response_status'] = 'unvalidated_model_assertion'
        result['seconds'] = time.monotonic()-start
    result.update(authorizations=client.authorizations, attempts=budget.attempts,
                  reported_input=budget.reported_input_tokens, reported_output=budget.reported_output_tokens,
                  unknown_usage=budget.unknown_usage, estimated_cost=(
                      float(budget.estimated_cost) if budget.estimated_cost is not None else None))
    return result


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--case', type=Path)
    group.add_argument('--public-pilot', action='store_true')
    group.add_argument('--correct-report', action='store_true',
                       help='Run only the public correct oscillator in evidence-checked Mode C')
    parser.add_argument('--trials', type=int, choices=range(1, 21), default=1)
    parser.add_argument('--rates', nargs=2, type=float, metavar=('INPUT','OUTPUT'),
                        help='Optional operator estimates per million tokens in the same currency')
    args = parser.parse_args()
    out = ROOT / 'evaluation-results' / uuid.uuid4().hex
    out.mkdir(parents=True)
    if args.public_pilot or args.correct_report:
        cases = []
        for i, filename in enumerate(('correct.py','unstable.py'), 1):
            if args.correct_report and i!=1:
                continue
            case = dict(id=f'P{i}', simulation=filename, context='One-dimensional oscillator',
                        units='normalized', assumptions='isolated', observation_protocol='record energy',
                        criteria='assess consistency with declared dynamics')
            cases.append((case,(ROOT/'examples/oscillator'/filename).read_bytes()))
    else:
        cases = [load_case(args.case)]
    for index, (case, source) in enumerate(cases):
        text = snapshot(case, source, args.public_pilot or args.correct_report)
        for n in range(args.trials):
            for offset in range(3):
                mode = 'ABC'[(offset+n+index)%3]
                if args.correct_report and mode!='C':
                    continue
                limits = dict(LIMITS, rates=args.rates)
                row = trial(mode, text, limits=limits)
                row.update(case=digest(case['id'].encode()), trial=n+1, source_hash=digest(source),
                           input_hash=digest(text.encode()), config=asdict(CONFIG) if mode!='A' else None,
                           python=platform.python_version(), dependencies={k:version(k) for k in
                           ('epsilonmu','sympy','mpmath')}, commit=subprocess.check_output(
                           ['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                           harness_hash=digest(Path(__file__).read_bytes()))
                dest = out / f'{index+1}-{n+1}-{mode}.json'
                dest.write_text(json.dumps(row,indent=2,default=str),encoding='utf8')
    print(f'Local results: {out}')


if __name__ == '__main__':
    main()
