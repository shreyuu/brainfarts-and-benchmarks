"""Tests for why_is_a_one_key_dict_slow/experiment.py.

Timings depend on the machine, so the script reports them and these tests never
assert them. They check what the timings rest on instead: what a dict holds after
the deletes, what happens to its memory, and that every queue and cache gives up
its oldest items first.
"""

import sys
from collections import deque
from collections.abc import Callable

import pytest

from why_is_a_one_key_dict_slow import experiment

HELD = 100_000  # keys a dict holds before the deletes
ONE_KEY_SIZE = sys.getsizeof({0: None})  # bytes taken by a dict made with one key


# ---------------- the leftover dict ----------------


def test_leftover_holds_only_the_last_key() -> None:
    assert experiment.leftover(5) == {4: None}


# ---------------- what happens to its memory (CPython) ----------------


def test_deleting_keys_never_shrinks_a_dict() -> None:
    full_size = sys.getsizeof(dict.fromkeys(range(HELD)))

    assert sys.getsizeof(experiment.leftover(HELD)) == full_size


@pytest.mark.parametrize("copy", [dict, dict.copy], ids=["dict(d)", "d.copy()"])
def test_a_copy_is_as_small_as_a_dict_made_with_one_key(
    copy: Callable[[dict[int, None]], dict[int, None]],
) -> None:
    d = experiment.leftover(HELD)

    copied = copy(d)

    assert copied == d
    assert sys.getsizeof(copied) == ONE_KEY_SIZE


def test_new_keys_make_it_rebuild_for_the_keys_it_holds() -> None:
    d = experiment.leftover(HELD)

    # New keys go in after the dead slots. Add more than there is room for, deleting
    # each one again, so the dict holds one key when the room runs out.
    for key in range(HELD, 4 * HELD):
        d[key] = None
        del d[key]

    assert sys.getsizeof(d) == ONE_KEY_SIZE


# ---------------- queues, emptied oldest first ----------------


@pytest.mark.parametrize("name", ["dict", "OrderedDict", "deque"])
def test_each_queue_hands_back_its_items_oldest_first(name: str) -> None:
    build, drain = experiment.QUEUES[name]
    queue = build(range(5))

    assert drain(queue) == [0, 1, 2, 3, 4]
    assert not queue


# ---------------- caches, kept full ----------------


@pytest.mark.parametrize("name", ["dict", "OrderedDict"])
def test_each_cache_evicts_its_oldest_keys_and_stays_full(name: str) -> None:
    build, churn = experiment.CACHES[name]
    cache = build(range(3))

    evicted = churn(cache)

    new_keys = 3 * experiment.EVICTIONS_PER_KEY  # the keys 3, 4, 5 and so on
    assert evicted == list(range(new_keys))
    assert list(cache) == [new_keys, new_keys + 1, new_keys + 2]


# ---------------- timing ----------------


def test_fastest_ms_gives_every_run_a_fresh_build() -> None:
    lengths: list[int] = []  # how many items each timed run found in its queue

    def drain(queue: deque[int]) -> list[int]:
        lengths.append(len(queue))
        return experiment.drain_deque(queue)

    experiment.fastest_ms(deque, drain, 10)

    assert lengths == [10] * experiment.REPEAT
