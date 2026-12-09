"""Select the front-door operating plan and interpret completed looks."""
from dataclasses import dataclass
from fractions import Fraction

from lookout.evidence import all_adverse


@dataclass(frozen=True, slots=True)
class GuardPlan:
    # Levels are tuple-valued so each stage has a precommitted limit.
    levels: tuple[tuple[str, tuple[Fraction, ...]], ...]

    def as_dict(self):
        return dict(self.levels)

    def wire(self):
        return {name: list(map(str, levels)) for name, levels in self.levels}

    def first_active(self):
        return {name for name, levels in self.levels if levels[0] > 0}

    def stage(self, index):
        return {name: levels[index] for name, levels in self.levels}

    def exposure(self):
        return sum((sum(levels) for _, levels in self.levels), start=Fraction())


def plan(study):
    rows = []
    for slice_spec in study.slices:
        thresholds = tuple(study.alpha if all_adverse(size) <= study.alpha else Fraction() for size in slice_spec.stages)
        rows.append((slice_spec.name, thresholds))
    return GuardPlan(tuple(rows))


def triggers(plan_value, index, assessments):
    levels = plan_value.stage(index)
    return {name for name, report in assessments.items() if levels[name] and report.probability <= levels[name]}
