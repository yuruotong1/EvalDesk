"""Schedule one subagent per node. Only the host agent can launch workers."""
import core
from core import check

MAX_STEPS = 120
TERMINAL = ('done', 'failed', 'skipped')


def validate(plan):
    """Numbers are assigned by the canvas in topological order."""
    check(isinstance(plan, list) and 1 <= len(plan) <= MAX_STEPS, 'Choose a valid workflow.')
    for number, node in enumerate(plan, 1):
        check(isinstance(node, dict) and set(node) == {
            'step', 'title', 'after', 'instruction', 'expected', 'background'
        }, 'Invalid subagent task.')
        check(type(node['step']) is int and node['step'] == number, 'Check the step numbers.')
        parents = node['after']
        check(isinstance(parents, list) and len(parents) < number and
              all(type(n) is int and 1 <= n < number for n in parents) and
              len(set(parents)) == len(parents), 'Check the step prerequisites.')
        core.text(node['title'], 140)
        core.text(node['instruction'], 120000, True)
        core.text(node['expected'], 120, True)
        check(type(node['background']) is bool, 'Invalid background setting.')
    check(len(core.js(plan).encode('utf-8')) <= 400000, 'Workflow is too large.')


def ready(plan, states):
    return [node['step'] for node in plan if node['step'] not in states
            and all(states.get(p) == 'done' for p in node['after'])]


def advance(plan, events, request, now):
    """Called inside a write transaction. A take atomically reserves ready work."""
    check(set(request) <= {'run', 'take', 'step', 'status'}, 'Send only identifiers, status and capacity.')
    take = request.get('take', 0)
    check(type(take) is int and 0 <= take <= MAX_STEPS, 'Set take to the number of free worker slots.')
    states = {e['step']: e['status'] for e in events}

    def record(n, status, **extra):
        events.append(dict(step=n, status=status, at=now, **extra))
        states[n] = status

    report = 'step' in request or 'status' in request
    if report:
        number, status = request.get('step'), request.get('status')
        check(type(number) is int and 1 <= number <= len(plan), 'Unknown step.')
        check(status in ('running', *TERMINAL), 'Invalid subagent status.')
        previous = states.get(number)
        if previous == status:
            # A replay of a completion with a take must not reserve more workers.
            take = 0
        else:
            check(previous in ('assigned', 'running'), 'This step has not been assigned or already ended.')
            check(status != 'done' or previous == 'running', 'Report the actual worker start before completion.')
            record(number, status)
            if status in ('failed', 'skipped'):
                # One forward pass covers descendants, including multi-input joins.
                for node in plan:
                    if node['step'] in states:
                        continue
                    blocker = next((p for p in node['after'] if states.get(p) in ('failed', 'skipped')), None)
                    if blocker is not None:
                        record(node['step'], 'skipped', blockedBy=blocker)

    available = ready(plan, states)
    reserved = available[:take]
    for number in reserved:
        record(number, 'assigned')

    def with_status(status):
        return [node['step'] for node in plan if states.get(node['step']) == status]

    result = {status: with_status(status) for status in ('assigned', 'running', *TERMINAL)}
    # A read-only request recovers outstanding assignments after an interrupted response.
    tasks = result['assigned'] if not report and 'take' not in request else reserved
    result.update(accepted=True, ready=available[take:], tasks=[plan[n - 1] for n in tasks],
                  finished=all(states.get(node['step']) in TERMINAL for node in plan))
    return result
