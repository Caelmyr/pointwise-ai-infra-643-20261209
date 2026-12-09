"""Published guard plans and the planned sampling support they cover."""
from dataclasses import dataclass
from fractions import Fraction

from lookout.evidence import all_adverse


@dataclass(frozen=True, slots=True)
class Lens:
    """Availability summary. It can be computed before any labels are accepted."""
    pledged: Fraction
    active: tuple[str, ...]
    possible: tuple[str, ...]
    planned_pairs: dict[str, int]

    def wire(self):
        return {
            'pledged': str(self.pledged),
            'active': list(self.active),
            'possible': list(self.possible),
            'planned_first_pairs': self.planned_pairs,
        }


def attainable(study):
    return {cell.name: tuple(all_adverse(size) for size in cell.stages) for cell in study.slices}


def describe(study, plan):
    floors = attainable(study)
    active = tuple(sorted(plan.first_active()))
    possible = tuple(name for name, sizes in floors.items() if sizes[0] <= study.alpha)
    return Lens(plan.exposure(), active, possible, {cell.name: cell.stages[0] for cell in study.slices})


def available(plan, study):
    """Recognize funded first looks which could stop given their strongest input."""
    support = attainable(study)
    return {name for name, thresholds in plan.levels if thresholds[0] >= support[name][0]}


def residual(plan, study):
    return study.alpha - plan.exposure()
