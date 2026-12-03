"""Why does 6-6 take longer than 6-5?

Roll one fair die over and over. A 6 then a 6, and a 6 then a 5, are both 1-in-36
shots, yet you wait 42 rolls on average for the first and 36 for the second.
Run this file to compare the exact answers with a simulation.
"""

import math
import random
import statistics
from collections import deque
from collections.abc import Iterable, Iterator
from itertools import pairwise

Pattern = tuple[int, ...]

SIDES = 6
SEED = 42
RUNS = 100_000  # waits per pair; triples get a tenth, since each wait is ~6x longer
STREAM_ROLLS = 3_600_000  # long enough for ~100,000 hits of any pair
Z_95 = 1.96  # 95% of a normal distribution lies within 1.96 standard deviations
SIX_FIVE: Pattern = (6, 5)
SIX_SIX: Pattern = (6, 6)


def _check_pattern(pattern: Iterable[int], sides: int) -> Pattern:
    """Return the pattern as a tuple, or raise if a fair die could never roll it."""
    faces = tuple(pattern)
    rollable = all(isinstance(face, int) and 1 <= face <= sides for face in faces)
    if not faces or not rollable:
        raise ValueError(
            f"a pattern needs 1+ whole faces from 1 to {sides}, got {faces}"
        )
    return faces


def expected_wait(pattern: Iterable[int], sides: int = SIDES) -> int:
    """Exact average number of rolls until `pattern` first shows up.

    Add sides**k for every k where the pattern's first k faces equal its last k.
    6-5 only matches itself whole: 36. 6-6 also matches at one face: 6 + 36 = 42.
    """
    faces = _check_pattern(pattern, sides)
    return sum(
        sides**k for k in range(1, len(faces) + 1) if faces[:k] == faces[-k:]
    )


def hits(
    patterns: Iterable[Iterable[int]], rolls: Iterable[int]
) -> Iterator[tuple[int, Pattern]]:
    """Yield (roll number, pattern) each time one of `patterns` completes in `rolls`.

    Overlapping hits all count: rolls 6, 6, 6 hold 6-6 twice, at rolls 2 and 3.
    If two patterns complete on the same roll, the one listed first comes first.
    """
    targets = [tuple(p) for p in patterns]
    if not all(targets):
        raise ValueError("every pattern needs at least one face")
    window: deque[int] = deque(maxlen=max(map(len, targets)))
    for roll_number, face in enumerate(rolls, start=1):
        window.append(face)
        recent = tuple(window)
        for target in targets:
            if recent[-len(target) :] == target:
                yield roll_number, target


def hit_positions(pattern: Iterable[int], rolls: Iterable[int]) -> list[int]:
    """Every roll number in `rolls` where `pattern` completes."""
    return [roll_number for roll_number, _ in hits([pattern], rolls)]


def roll_die(rng: random.Random, sides: int = SIDES) -> Iterator[int]:
    """Roll a fair die forever."""
    while True:
        yield rng.randint(1, sides)


def first_to_appear(
    patterns: Iterable[Iterable[int]], rng: random.Random, sides: int = SIDES
) -> tuple[int, Pattern]:
    """Roll a fresh die until one of `patterns` shows up: (rolls taken, pattern)."""
    targets = [_check_pattern(p, sides) for p in patterns]
    return next(hits(targets, roll_die(rng, sides)))


def label(pattern: Pattern) -> str:
    return "-".join(map(str, pattern))


def print_waits(rng: random.Random) -> None:
    """Exact answer vs simulation for two pairs and two triples."""
    print(f"Rolls until the pattern first shows up (fair d{SIDES}, seed {SEED})\n")
    print(
        f"{'pattern':<9}{'theory':>7}{'simulated mean (95% CI)':>26}"
        f"{'median':>8}{'runs':>9}"
    )
    plan = [
        (SIX_FIVE, RUNS),
        (SIX_SIX, RUNS),
        ((1, 2, 3), RUNS // 10),
        ((6, 6, 6), RUNS // 10),
    ]
    for pattern, runs in plan:
        waits = [first_to_appear([pattern], rng)[0] for _ in range(runs)]
        margin = Z_95 * statistics.stdev(waits) / math.sqrt(runs)
        print(
            f"{label(pattern):<9}{expected_wait(pattern):>7}"
            f"{statistics.fmean(waits):>18.1f} ± {margin:<5.1f}"
            f"{statistics.median(waits):>8g}{runs:>9,}"
        )


def print_clumping(rng: random.Random) -> None:
    """Both pairs show up equally often in one long stream, but 6-6 comes in clumps."""
    stream = rng.choices(range(1, SIDES + 1), k=STREAM_ROLLS)
    print(f"\nOne stream of {STREAM_ROLLS:,} rolls\n")
    print(f"{'pattern':<9}{'hits':>9}{'mean gap':>10}{'gaps of 1 roll':>16}")
    for pattern in (SIX_FIVE, SIX_SIX):
        positions = hit_positions(pattern, stream)
        gaps = [later - earlier for earlier, later in pairwise(positions)]
        print(
            f"{label(pattern):<9}{len(positions):>9,}"
            f"{statistics.fmean(gaps):>10.1f}{gaps.count(1) / len(gaps):>16.1%}"
        )


def print_race(rng: random.Random) -> None:
    """Head to head, 6-6 and 6-5 each show up first half the time."""
    races = [first_to_appear([SIX_SIX, SIX_FIVE], rng)[1] for _ in range(RUNS)]
    share = races.count(SIX_SIX) / RUNS
    print(f"\nRace, {RUNS:,} times: 6-6 shows up before 6-5 in {share:.1%} of races")


def main() -> None:
    rng = random.Random(SEED)
    print_waits(rng)
    print_clumping(rng)
    print_race(rng)


if __name__ == "__main__":
    main()
