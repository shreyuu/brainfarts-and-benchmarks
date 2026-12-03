"""Tests for why_does_double_six_take_longer/experiment.py.

Exact answers are checked against Markov chains solved by hand. Simulations use a
fixed seed and must land within 3 standard errors of those answers.
"""

import math
import random
import statistics
from collections.abc import Sequence
from itertools import islice

import pytest

from why_does_double_six_take_longer import experiment

SEED = 2026
RUNS = 20_000


# ---------------- exact answers ----------------


@pytest.mark.parametrize(
    "pattern, sides, want",
    [
        ((6, 5), 6, 36),  # E0 = 6 + E1, E1 = 1 + E1/6 + 4E0/6
        ((6, 6), 6, 42),  # E0 = 6 + E1, E1 = 1 + 5E0/6
        ((1, 2), 2, 4),  # coin: heads then tails
        ((1, 1), 2, 6),  # coin: two heads
        ((1, 2, 3), 6, 216),  # never overlaps itself
        ((6, 5, 6), 6, 222),  # overlaps itself at 1 roll and at 3, but not at 2
        ((6, 6, 6), 6, 258),  # overlaps itself at 1, 2 and 3 rolls
    ],
)
def test_expected_wait_matches_hand_solved_markov_chains(
    pattern: tuple[int, ...], sides: int, want: int
) -> None:
    assert experiment.expected_wait(pattern, sides) == want


@pytest.mark.parametrize("pattern", [(), (0,), (7,), (6, 7), (2.5,)])
def test_expected_wait_rejects_patterns_a_die_cannot_roll(
    pattern: tuple[float, ...],
) -> None:
    with pytest.raises(ValueError):
        experiment.expected_wait(pattern)


# ---------------- scanning fixed roll sequences ----------------


@pytest.mark.parametrize(
    "pattern, rolls, want",
    [
        ((6, 6), [6, 6, 6, 1, 6, 6], [2, 3, 6]),  # 6-6-6 holds two overlapping hits
        ((6, 5), [6, 5, 6, 5, 1, 6, 5], [2, 4, 7]),  # 6-5 can never overlap itself
        ([6, 5], [6, 5, 1], [2]),  # a list works as a pattern too
        ((6, 6), [6, 5, 6], []),  # a lone 6 at the end is not a hit
    ],
)
def test_hit_positions_count_every_completion_including_overlaps(
    pattern: Sequence[int], rolls: list[int], want: list[int]
) -> None:
    assert experiment.hit_positions(pattern, rolls) == want


@pytest.mark.parametrize(
    "rolls, want",
    [
        ([2, 6, 5, 6, 6], (3, (6, 5))),
        ([1, 6, 6, 6, 5], (3, (6, 6))),
    ],
)
def test_first_pattern_to_complete_wins_the_race(
    rolls: list[int], want: tuple[int, tuple[int, ...]]
) -> None:
    assert next(experiment.hits([(6, 6), (6, 5)], rolls)) == want


def test_hits_handle_patterns_of_different_lengths_and_ties() -> None:
    # The window must fit the longest pattern; on a tie, the first-listed one wins
    assert list(experiment.hits([(6,), (5, 6)], [5, 6])) == [(2, (6,)), (2, (5, 6))]


def test_hit_positions_reject_an_empty_pattern() -> None:
    # An empty pattern would "match" after every single roll
    with pytest.raises(ValueError):
        experiment.hit_positions((), [1, 2])


# ---------------- simulation vs theory ----------------


class _DieThatMustNotBeRolled(random.Random):
    def randint(self, a: int, b: int) -> int:
        raise AssertionError("rolled the die before checking the pattern")


def test_first_to_appear_rejects_impossible_patterns_before_rolling() -> None:
    # A real die would roll forever waiting for a 7; this one fails on the first roll
    with pytest.raises(ValueError):
        experiment.first_to_appear([(6, 7)], _DieThatMustNotBeRolled())


def test_die_rolls_exactly_the_faces_1_to_6() -> None:
    # A die that can't roll a 6 would make the simulations below wait forever
    rolls = islice(experiment.roll_die(random.Random(SEED)), 600)

    assert set(rolls) == {1, 2, 3, 4, 5, 6}


@pytest.mark.parametrize(
    "pattern, sides, hand_solved_mean",
    [
        ((6, 5), 6, 36),
        ((6, 6), 6, 42),
        ((1, 2), 2, 4),  # coin: heads then tails
        ((1, 1), 2, 6),  # coin: two heads
    ],
)
def test_simulated_mean_wait_lands_within_3_standard_errors(
    pattern: tuple[int, ...], sides: int, hand_solved_mean: int
) -> None:
    rng = random.Random(SEED)

    waits = [
        experiment.first_to_appear([pattern], rng, sides)[0] for _ in range(RUNS)
    ]

    standard_error = statistics.stdev(waits) / math.sqrt(RUNS)
    assert abs(statistics.fmean(waits) - hand_solved_mean) < 3 * standard_error


def test_six_six_wins_half_its_races_against_six_five() -> None:
    rng = random.Random(SEED)

    wins = sum(
        experiment.first_to_appear([(6, 6), (6, 5)], rng)[1] == (6, 6)
        for _ in range(RUNS)
    )

    # 50/50 by symmetry: after a 6, the next roll settles it only if it's a 5 or a 6
    standard_error = math.sqrt(0.25 / RUNS)
    assert abs(wins / RUNS - 0.5) < 3 * standard_error
