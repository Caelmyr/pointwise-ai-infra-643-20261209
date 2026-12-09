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
    """Precommit per-stage guard levels under the window's joint cap.

    The window registers one limit ``alpha``.  The operating guarantee is a
    union bound over every slice/look stop opportunity and the protocol
    forbids assuming independence across slices or stages, so the sum of all
    published levels (``GuardPlan.exposure``) must stay at or below
    ``alpha``.  Every positive level must also be independently redeemable
    on that look's complete planned cohort, i.e. its strongest attainable
    conditional tail ``2**-size`` must not exceed the level.

    The contract permits any deterministic priority policy when the study
    cannot fund every first guard, and priorities must not be inferred from
    outcomes.  This plan walks the canonical name-sorted slices and gives the
    registered limit to the first slice whose complete first look can attain
    it (equality included): that slice's first-stage level is ``alpha`` and
    it is the one operating guard.  Every other slice, and every later stage
    of the funded slice, is published at level zero and therefore has no stop
    authority; such slices are served by production from their first request.
    A slice whose first cohort cannot attain the limit is inactive for the
    whole study.
    """
    rows = []
    guard_opened = False
    for slice_spec in study.slices:
        thresholds = [Fraction(0) for _ in slice_spec.stages]
        if not guard_opened and all_adverse(slice_spec.stages[0]) <= study.alpha:
            thresholds[0] = study.alpha
            guard_opened = True
        rows.append((slice_spec.name, tuple(thresholds)))
    return GuardPlan(tuple(rows))


def triggers(plan_value, index, assessments):
    levels = plan_value.stage(index)
    return {name for name, report in assessments.items() if levels[name] and report.probability <= levels[name]}
