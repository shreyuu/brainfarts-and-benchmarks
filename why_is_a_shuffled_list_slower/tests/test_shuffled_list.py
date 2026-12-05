"""Tests for why_is_a_shuffled_list_slower/experiment.py.

Timings depend on the machine, so the script reports them and these tests never
assert them. They check what the timings rest on instead: a shuffled copy holds the
same objects, and median_gap() measures how far apart in memory neighbours sit.
"""

import random
from typing import Any, SupportsIndex

import pytest

from why_is_a_shuffled_list_slower import experiment

SEED = 2026
BIG_ENOUGH = 200_000  # items: several MB of objects, so their memory order shows


# ---------------- shuffled copies ----------------


def test_shuffled_holds_the_same_objects_in_a_new_order() -> None:
    items = [object() for _ in range(100)]

    mixed = experiment.shuffled(items, random.Random(SEED))

    assert sorted(map(id, mixed)) == sorted(map(id, items))
    assert mixed != items


def test_shuffled_leaves_the_original_list_alone() -> None:
    items = list(range(10))

    experiment.shuffled(items, random.Random(SEED))

    assert items == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]


# ---------------- measuring memory order ----------------


def test_median_gap_measures_distance_in_both_directions() -> None:
    a, b = object(), object()

    # a to b steps one way, b back to a the other: both are the same distance
    assert experiment.median_gap([a, b, a, b, a]) == abs(id(a) - id(b))


def test_median_gap_shrugs_off_a_rare_far_jump() -> None:
    # Even a list built in order jumps now and then, to a fresh block of memory
    a, b = object(), object()
    far = random  # an object made long before a and b

    assert experiment.median_gap([a, b, a, b, a, b, far]) == abs(id(a) - id(b))


def test_median_gap_looks_across_the_whole_list() -> None:
    # Memory reused at the start of a list can sit out of order. Here the first 30%
    # of neighbours are far apart; the typical gap is still the a-to-b one.
    a, b = object(), object()
    far = random
    items = [a, far] * 60_000 + [a, b] * 140_000

    assert experiment.median_gap(items) == abs(id(a) - id(b))


class CountingList(list[object]):
    """A list that counts how many times an item is read from it."""

    reads = 0

    def __getitem__(self, index: SupportsIndex | slice) -> Any:
        self.reads += 1
        return super().__getitem__(index)


def test_median_gap_measures_at_most_gap_pairs_on_a_long_list() -> None:
    # Long enough that measuring every pair would read twice the limit
    items = CountingList([object()] * (2 * experiment.GAP_PAIRS))

    experiment.median_gap(items)

    assert items.reads <= 2 * experiment.GAP_PAIRS  # two reads per pair


@pytest.mark.parametrize(
    "size, want",
    [(0, "0 B"), (32, "32 B"), (4_672, "4.7 KB"), (37_711_792, "37.7 MB")],
)
def test_format_bytes_picks_a_readable_unit(size: float, want: str) -> None:
    assert experiment.format_bytes(size) == want


# ---------------- what the timings rest on (CPython) ----------------


def test_shuffling_scatters_a_list_built_in_order() -> None:
    items = list(range(BIG_ENOUGH))  # each new int is placed right after the last

    mixed = experiment.shuffled(items, random.Random(SEED))

    assert experiment.median_gap(mixed) > 100 * experiment.median_gap(items)


def test_sorting_random_floats_by_value_scatters_them() -> None:
    rng = random.Random(SEED)
    floats = [rng.random() for _ in range(BIG_ENOUGH)]

    assert experiment.median_gap(sorted(floats)) > 100 * experiment.median_gap(floats)
