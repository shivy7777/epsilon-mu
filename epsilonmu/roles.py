"""Candidate physical roles from paired discrete derivative updates in one scope."""
import ast
from collections import defaultdict
from dataclasses import dataclass

from .transition import analyze_transition
from .relationships.symbolic import dependencies, equivalent, multiply, power, symbol, symbol_power, from_ast


@dataclass(frozen=True)
class Binding:
    variable: str
    role: str
    evidence: str


def displacement_candidates(body):
    """Recognize q += rate*h, including straight-line temporary copies/products."""
    import sympy as sp
    from .relationships.symbolic import to_sympy

    aliases, assigned, entry_reads, candidates = {}, set(), set(), set()
    for stmt in body:
        if isinstance(stmt,ast.Assign) and len(stmt.targets)==1:
            targets, rhs = stmt.targets[0], stmt.value
        elif isinstance(stmt,ast.AugAssign):
            targets, rhs = stmt.target, ast.BinOp(stmt.target,stmt.op,stmt.value)
        else:
            continue
        if isinstance(targets,ast.Name):
            pairs=[(targets,rhs)]
        elif (isinstance(targets,(ast.List,ast.Tuple)) and isinstance(rhs,(ast.List,ast.Tuple))
              and len(targets.elts)==len(rhs.elts)):
            pairs=list(zip(targets.elts,rhs.elts))
        else:
            continue
        entry_reads.update(n.id for n in ast.walk(rhs) if isinstance(n,ast.Name) and n.id not in assigned)
        updates={}
        for target,value in pairs:
            if not isinstance(target,ast.Name):
                continue
            dest=sp.Symbol(target.id,real=True)
            expr=from_ast(value)
            # Only substitute simple aliases/products. The transition checker independently
            # verifies both final state equations before a candidate can yield a verdict.
            resolved=to_sympy(expr).xreplace(aliases) if expr is not None else None
            if resolved is not None:
                delta=resolved-dest
                if delta.is_Mul and len(delta.args)==2 and all(a.is_Symbol for a in delta.args):
                    a,b=map(str,delta.args)
                    candidates.update(((target.id,a,b),(target.id,b,a)))
            updates[dest]=resolved
        for dest,value in updates.items():
            aliases.pop(dest,None)
            if (str(dest) not in entry_reads and value is not None and
                    (value.is_Symbol or value.is_Mul and all(a.is_Symbol for a in value.args))):
                aliases[dest]=value
            assigned.add(str(dest))
    all_writes={n.id for stmt in body for n in ast.walk(stmt)
                if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}
    return sorted((q,v,h) for q,v,h in candidates if v in all_writes and h not in assigned and q!=v)


def infer_roles(tree, relationships, labels):
    roles = set()
    models = set()
    radial_checks = []
    oscillator_checks = []
    def bind(name, role, reason):
        roles.add(Binding(name, role, reason))

    unit_roles = {'kg': ('mass',), 's': ('time','timestep'), 'm': ('position','radius'),
                  'm/s': ('velocity',), 'm/s^2': ('acceleration',), 'N': ('force',),
                  'J': ('energy',), 'kg*m/s': ('momentum',)}
    for node in ast.walk(tree):
        if isinstance(node,ast.AnnAssign) and isinstance(node.target,ast.Name) and isinstance(node.annotation,ast.Constant):
            for role in unit_roles.get(node.annotation.value, ()):
                bind(node.target.id, role, 'declared SI unit annotation')

    # Isolate straight-line integration bodies. Never connect two functions' locals.
    bodies = [node for node in ast.walk(tree)
              if isinstance(node, (ast.For, ast.While, ast.FunctionDef))]
    for block in bodies:
        body = block.body
        lines = {stmt.lineno for stmt in body}
        rows = [r for r in relationships if r.line in lines]
        increments = {}
        definitions = {}
        central_components = defaultdict(list)
        if 'harmonic_oscillator' in labels:
            candidates=[analyze_transition(tree,block,q,v,h) for q,v,h in displacement_candidates(body)]
            established={(c.position,c.velocity) for c in candidates if c.restoring is not None}
            for check in candidates:
                if check.restoring is None and (check.velocity,check.position) in established:
                    continue
                oscillator_checks.append(check)
                models.add('harmonic oscillator')
                bind(check.position,'position','candidate displacement in integration block')
                bind(check.velocity,'velocity','candidate rate in displacement update')
        for row in rows:
            expr = row.expression
            terms = list(expr.args) if expr.op == 'add' else []
            if symbol(row.target) in terms:
                terms.remove(symbol(row.target))
                if len(terms) == 1:
                    increments[row.target] = terms[0]
            else:
                definitions[row.target] = row
        for pos, delta in increments.items():
            if delta.op != 'mul' or len(delta.args) != 2 or any(a.op != 'symbol' for a in delta.args):
                continue
            for rate, step in (delta.args, delta.args[::-1]):
                vel, h = rate.value, step.value
                if vel not in increments or h in increments or h in definitions:
                    continue
                if symbol_power(increments[vel], h) != 1:
                    continue
                bind(pos,'position','integral of a changing rate')
                bind(vel,'velocity','shared step in two successive integrals')
                bind(h,'timestep','common integration multiplier')
                for clock, tick in increments.items():
                    if tick == step:
                        bind(clock,'time','increments by one timestep')
                acc = multiply(increments[vel], power(step,-1))
                if acc.op == 'symbol':
                    bind(acc.value,'acceleration','velocity increment divided by step')
                def expand(expr, seen=frozenset()):
                    if expr.op == 'symbol' and expr.value in definitions and expr.value not in seen:
                        row = definitions[expr.value]
                        if row.target in radii:
                            return expr
                        return expand(row.expression, seen | {row.target})
                    if expr.op == 'mul':
                        return multiply(*(expand(a,seen) for a in expr.args))
                    if expr.op == 'pow':
                        return power(expand(expr.args[0],seen),expr.value)
                    return expr
                radii = {name for name,r in definitions.items() if r.expression.op == 'pow'
                         and r.expression.value == 0.5 and r.expression.args[0].op == 'add'
                         and all(a.op == 'pow' and a.value == 2 for a in r.expression.args[0].args)
                         and pos in r.dependencies}
                observed = expand(acc)
                deps = set(dependencies(observed))
                model = 'mechanics'
                for radius in radii & deps:
                    if symbol_power(observed,pos) != 1:
                        continue
                    bind(radius,'radius','Euclidean norm of position components')
                    exponent = symbol_power(observed,radius)
                    model = 'central-force system'
                    if 'newtonian_gravity' in labels or exponent == -3 and str(observed).startswith('-'):
                        model = 'orbital mechanics'
                    line = (definitions[acc.value].line if acc.op=='symbol' and acc.value in definitions
                            else next(r.line for r in rows if r.target==vel))
                    central_components[radius].append((pos, multiply(observed,power(symbol(pos),-1)),
                                                       model, (vel,line,exponent)))
                    break
                else:
                    if pos in deps and (('harmonic_oscillator' in labels) or
                            (symbol_power(observed,pos)==1 and str(observed).startswith('-') and
                             not ((deps & increments.keys())-{pos}))):
                        model = 'harmonic oscillator'
                        if 'harmonic_oscillator' not in labels:
                            check=analyze_transition(tree,block,pos,vel,h)
                            if check.restoring is not False:
                                oscillator_checks.append(check)
                    elif not deps & (increments.keys() | definitions.keys()):
                        axes = [other for other, change in increments.items() if other != pos and
                                change.op == 'mul' and step in change.args and
                                any(a.op=='symbol' and a != step for a in change.args)]
                        model = 'projectile motion' if any(a!=vel for a in axes) or 'projectile' in labels else 'constant-acceleration motion'
                if model not in {'central-force system','orbital mechanics'}:
                    models.add(model)
                if acc.op=='symbol' and acc.value in definitions:
                    expr = definitions[acc.value].expression
                    for name in dependencies(expr):
                        if symbol_power(expr,name)==-1:
                            bind(name,'mass','candidate divisor converting force to acceleration')
                        elif symbol_power(expr,name)==1 and name in definitions:
                            bind(name,'force','candidate numerator of acceleration')
                for name in deps - increments.keys() - radii:
                    bind(name,'physical coefficient','factor in the acceleration law')
                for row in rows:
                    if vel in row.dependencies and row.target not in increments:
                        if symbol_power(row.expression,vel)==2:
                            bind(row.target,'energy','quadratic velocity diagnostic')
                        elif symbol_power(row.expression,vel)==1:
                            bind(row.target,'momentum','linear velocity diagnostic')
        for radius, components in central_components.items():
            positions = {entry[0] for entry in components}
            common_factor = components[0][1]
            if positions != set(definitions[radius].dependencies) or not all(
                    equivalent(entry[1], common_factor) for entry in components):
                models.add('mechanics')
                continue
            models.add(components[0][2])
            if 'newtonian_gravity' in labels:
                radial_checks.extend(entry[3] for entry in components if entry[3][2] is not None)
    model = next(iter(models)) if len(models)==1 else 'mechanics' if models else None
    return tuple(sorted(roles,key=lambda b:(b.variable,b.role))), model, tuple(radial_checks), tuple(oscillator_checks)
