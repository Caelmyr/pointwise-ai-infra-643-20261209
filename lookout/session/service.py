"""One open rollout and its returned business results."""
from lookout import control, evidence
from lookout.protocol import InputError, parse_fragment, parse_path, parse_phase, parse_study


class Window:
    def __init__(self, study):
        self.study = study
        self.guard_plan = control.plan(study)
        self.evidence = evidence.Evidence(study)
        self.traffic = control.Traffic(study, self.guard_plan)
        self.closed_looks = {}
        self.phase_count = len(study.slices[0].stages)

    def opening(self):
        return {
            'status': 'opened',
            'id': self.study.name,
            'alpha': str(self.study.alpha),
            'levels': self.guard_plan.wire(),
            'guarded': sorted(self.guard_plan.first_active()),
            'protection': control.describe(self.study, self.guard_plan).wire(),
        }

    def fragment(self, row):
        parsed = parse_fragment(row)
        added, (coverage, size) = self.evidence.patch(parsed)
        return {'status': 'stored' if added else 'duplicate', 'phase': parsed.phase, 'slice': parsed.name, 'coverage': coverage, 'size': size, 'added': added}

    def look(self, index):
        if index >= self.phase_count:
            raise InputError('phase')
        prior = self.closed_looks.get(index)
        if prior is not None:
            return prior | {'replayed': True}
        if index != len(self.closed_looks):
            raise InputError('look-order')
        waiting = self.evidence.pending(index)
        if waiting:
            return {'status': 'waiting', 'phase': index, 'remaining': waiting}
        assessments = self.evidence.assess(index, evidence.probability)
        triggered = control.triggers(self.guard_plan, index, assessments)
        newly_stopped = self.traffic.apply(triggered)
        result = {
            'status': 'looked',
            'phase': index,
            'slices': {name: assessment.as_dict() | evidence.profile(assessment.counts) for name, assessment in assessments.items()},
            'newly_stopped': newly_stopped,
            'stopped': sorted(self.traffic.stopped),
            'replayed': False,
        }
        self.closed_looks[index] = result
        return result

    def state(self, status):
        return {'status': status, 'id': self.study.name, 'looked': sorted(self.closed_looks), **self.traffic.state()}


class Session:
    def __init__(self):
        self.window = None
        self.last_closed = None

    def accept(self, row):
        operation = row['op']
        if operation == 'open':
            if self.window is not None:
                raise InputError('occupied')
            item = parse_study(row)
            self.window = Window(item)
            self.last_closed = None
            return self.window.opening()
        if self.window is None or self.window.study.name != row['id']:
            if operation == 'close' and self.window is None and self.last_closed and self.last_closed['id'] == row['id']:
                return self.last_closed | {'replayed': True}
            raise InputError('window')
        match operation:
            case 'fragment':
                return self.window.fragment(row)
            case 'look':
                return self.window.look(parse_phase(row))
            case 'route':
                return self.window.traffic.route(parse_path(row, self.window.study.width))
            case 'status':
                return self.window.state('status')
            case 'close':
                self.last_closed = self.window.state('closed') | {'replayed': False}
                self.window = None
                return self.last_closed
            case _:
                raise InputError('operation')
