#!/usr/bin/env python3
"""Deterministic runtime evaluator for Heimdall M4 contract plans.

Tier 0 contracts that are not proven statically are emitted as `runtime`
entries in the plan returned by `heimdall_l1.analyze_source(src)['contract_plan']`.
This module evaluates those predicates with concrete values and reports a
deterministic trap (code L0183) on violation or when evaluation cannot proceed
(missing argument/field/result, division by zero, bad operand type).

There is no full program interpreter here: a caller supplies the argument values
(and, for ensures, the result value) for a single boundary check.  What is
simulated is exactly the contract obligation at the function/method/invariant
boundary, not the function body.  Nothing evaluates to undefined behavior.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heimdall_l1 as h  # noqa: E402

TRAP_CODE = 'L0183'


class ContractRuntime:
    def __init__(self, plan):
        self.plan = plan or {}

    @classmethod
    def from_source(cls, src):
        return cls(h.analyze_source(src)['contract_plan'])

    # ---- plan lookup -----------------------------------------------------

    def _base_of(self, tname):
        return (self.plan.get('bases') or {}).get(tname)

    def _invariant_entries(self, tname):
        """Runtime invariant entries for tname and its base chain."""
        out = []
        cur = h.bare_type(tname)
        seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            out.extend(self.plan.get('invariants', {}).get(cur, []))
            cur = self._base_of(cur)
        return out

    def _method_entries(self, tname, mname):
        cur = h.bare_type(tname)
        seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            entries = (self.plan.get('methods', {}).get(cur, {}) or {}).get(mname)
            if entries:
                return entries
            cur = self._base_of(cur)
        return []

    @staticmethod
    def _match_entries(entries, args):
        if isinstance(args, dict):
            keys = set(args)
            return [e for e in entries if keys.issubset(set(e.get('params', [])))]
        if isinstance(args, (list, tuple)):
            return [e for e in entries if e.get('arity') == len(args)]
        return []

    @staticmethod
    def _bind_args(entry, args):
        if isinstance(args, dict):
            return {p: args[p] for p in entry.get('params', []) if p in args}
        if isinstance(args, (list, tuple)):
            if len(args) != len(entry.get('params', [])):
                return None
            return dict(zip(entry.get('params', []), args))
        return None

    # ---- evaluation ------------------------------------------------------

    @staticmethod
    def _trap(entry, msg, note=None):
        return {
            'code': TRAP_CODE,
            'line': entry.get('line', 0) if entry else 0,
            'col': entry.get('col', 0) if entry else 0,
            'msg': msg,
            'note': note,
        }

    def _eval_entry(self, entry, env, label):
        try:
            value = h.eval_pure_expr(entry['expr'], env)
        except h.UnknownSymbol as exc:
            return None, self._trap(
                entry,
                f"cannot evaluate {entry['kind']} on '{label}': missing value for '{exc}'",
                note=entry.get('expr_text'))
        except h.EvalTrap as exc:
            return None, self._trap(
                entry,
                f"{entry['kind']} on '{label}' traps deterministically: {exc}",
                note=entry.get('expr_text'))
        return bool(value), None

    def _check_entries(self, entries, args, label, fields=None, result=None,
                       only_kind=None):
        traps = []
        seen = set()

        def add(t):
            key = (t['code'], t['line'], t['col'], t['msg'])
            if key not in seen:
                seen.add(key)
                traps.append(t)

        for entry in entries:
            if only_kind is not None and entry.get('kind') != only_kind:
                continue
            if entry.get('status') != 'runtime':
                continue  # statically proven true (or caught as static_false)
            bound = self._bind_args(entry, args)
            if bound is None:
                continue
            env = {}
            if fields is not None:
                env.update(fields)
                env['this'] = dict(fields)
            env.update(bound)
            if result is not None:
                env['result'] = result
                rn = entry.get('result_name')
                if rn:
                    env[rn] = result
            value, trap = self._eval_entry(entry, env, label)
            if trap is not None:
                add(trap)
            elif not value:
                add(self._trap(
                    entry,
                    f"{entry['kind']} violation on '{label}': {entry['expr_text']} is false",
                    note=f"clause at {entry['line']}:{entry['col']}"))
        return traps

    # ---- public boundary checks -----------------------------------------

    def call_function(self, name, args, result=None):
        """Check requires, then ensures (if result is supplied), for a function."""
        entries = (self.plan.get('functions') or {}).get(name, [])
        if not entries:
            return []
        matched = self._match_entries(entries, args)
        if not matched:
            return [self._trap(entries[0],
                               f"no contract signature for '{name}' matches supplied arguments")]
        pre = self._check_entries(matched, args, name, only_kind='requires')
        if pre:
            return pre
        return self._check_entries(matched, args, name, result=result,
                                   only_kind='ensures')

    def call_method(self, type_name, method_name, args, this_fields=None,
                    after_fields=None, result=None):
        """Check method boundary contracts and receiver invariants.

        `this_fields` / `after_fields` are concrete field snapshots before and
        after the call (after defaults to before when omitted).  Invariants are
        checked before and after; requires uses before-fields, ensures uses
        after-fields.  Violations are returned as deterministic L0183 traps.
        """
        entries = self._method_entries(type_name, method_name)
        matched = self._match_entries(entries, args)
        label = f"{h.bare_type(type_name)}::{method_name}"
        before = dict(this_fields or {})
        after = dict(after_fields if after_fields is not None else before)
        traps = []
        if entries and not matched:
            return [self._trap(entries[0],
                               f"no contract signature for '{label}' matches supplied arguments")]

        def add_all(items):
            seen = {(t['code'], t['line'], t['col'], t['msg']) for t in traps}
            for t in items:
                key = (t['code'], t['line'], t['col'], t['msg'])
                if key not in seen:
                    seen.add(key)
                    traps.append(t)

        add_all(self._check_invariant_entries(type_name, before))
        if traps:
            return traps
        if matched:
            add_all(self._check_entries(matched, args, label, fields=before,
                                        only_kind='requires'))
            if traps:
                return traps
        if matched:
            add_all(self._check_entries(matched, args, label, fields=after,
                                        result=result, only_kind='ensures'))
        add_all(self._check_invariant_entries(type_name, after))
        return traps

    def _check_invariant_entries(self, type_name, fields):
        entries = self._invariant_entries(type_name)
        traps = []
        seen = set()
        label = h.bare_type(type_name)
        for entry in entries:
            if entry.get('status') != 'runtime':
                continue
            env = dict(fields or {})
            env['this'] = dict(fields or {})
            value, trap = self._eval_entry(entry, env, f"invariant {label}")
            if trap is not None:
                if trap['msg'] not in seen:
                    seen.add(trap['msg'])
                    traps.append(trap)
            elif not value:
                msg = (f"invariant violation on '{label}': "
                       f"{entry['expr_text']} is false")
                if msg not in seen:
                    seen.add(msg)
                    traps.append(self._trap(
                        entry, msg,
                        note=f"invariant at {entry['line']}:{entry['col']}"))
        return traps

    def check_invariant(self, type_name, fields):
        """Check the runtime invariants of a type against concrete fields."""
        return self._check_invariant_entries(type_name, fields)


def simulate_function(src, name, args, result=None):
    """Convenience: analyze src and check one function call; return traps."""
    return ContractRuntime.from_source(src).call_function(name, args, result=result)


def simulate_method(src, type_name, method_name, args, this_fields=None,
                    after_fields=None, result=None):
    """Convenience: analyze src and check one method boundary; return traps."""
    return ContractRuntime.from_source(src).call_method(
        type_name, method_name, args, this_fields=this_fields,
        after_fields=after_fields, result=result)


def simulate_invariant(src, type_name, fields):
    """Convenience: analyze src and check one object invariant state."""
    return ContractRuntime.from_source(src).check_invariant(type_name, fields)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        rt = ContractRuntime.from_source(
            pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
        print(f"plan: {len(rt.plan.get('functions', {}))} functions, "
              f"{len(rt.plan.get('methods', {}))} types with methods, "
              f"{len(rt.plan.get('invariants', {}))} types with invariants")
    else:
        print('usage: contract_runtime.py FILE')
