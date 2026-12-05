"""Why is a shuffled list slower?

Shuffle a list of numbers and sum() it: same numbers, same length, same O(n) work,
yet a big list sums several times slower. A Python list holds pointers to number
objects. Made one after another, those objects sit side by side in memory and the
CPU streams through them. Shuffled, every next one is far away, so the CPU cache
stops helping. Run this file to time it.

CPython only: median_gap() relies on id() being an object's memory address.
"""

import math
import platform
import random
import statistics
import timeit
from collections.abc import Sequence

SEED = 42
BIG = 4_000_000  # numbers per list: 128 MB of int objects, far more than a CPU cache
SIZES = (10_000, 100_000, 1_000_000, BIG)
REPEAT = 5  # timing runs per measurement; the fastest one is reported
ITEMS_PER_RUN = 1_000_000  # small lists get summed many times per run, to be timeable
GAP_PAIRS = 100_000  # neighbour pairs median_gap() measures


def shuffled[T](items: Sequence[T], rng: random.Random) -> list[T]:
    """A shuffled copy: the same objects in a new order. `items` is left alone."""
    mixed = list(items)
    rng.shuffle(mixed)
    return mixed


def median_gap(items: Sequence[object]) -> float:
    """Median distance in bytes between neighbours' memory addresses.

    How scattered a list is: 32 for ints made one after another, millions of bytes
    for the same ints shuffled.
    """
    # shortcut: up to GAP_PAIRS pairs spread evenly over the list, not every pair;
    # plenty for a median, but measure every pair if you need it exact
    step = max(1, math.ceil((len(items) - 1) / GAP_PAIRS))
    return statistics.median(
        abs(id(items[i + 1]) - id(items[i])) for i in range(0, len(items) - 1, step)
    )


def ns_per_item(items: Sequence[float]) -> float:
    """Time sum(items): nanoseconds per item, from the fastest of REPEAT runs."""
    sums_per_run = max(1, ITEMS_PER_RUN // len(items))
    runs = timeit.repeat(lambda: sum(items), number=sums_per_run, repeat=REPEAT)
    return min(runs) / sums_per_run / len(items) * 1e9


def format_bytes(size: float) -> str:
    """32 -> '32 B', 4_672 -> '4.7 KB', 37_711_792 -> '37.7 MB'."""
    for unit, scale in (("MB", 1e6), ("KB", 1e3)):
        if size >= scale:
            return f"{size / scale:.1f} {unit}"
    return f"{size:.0f} B"


def print_changes(ints: list[int], floats: list[float], rng: random.Random) -> None:
    """Time sum() before and after each change to a list of BIG numbers."""
    mixed = shuffled(ints, rng)
    changes = [
        ("shuffle list(range(n))", ints, mixed),
        ("shuffle it, then sort it again", ints, sorted(mixed)),
        ("sort random floats by value", floats, sorted(floats)),
    ]
    print(
        f"sum() of {BIG:,} numbers: ns per item, fastest of {REPEAT} runs"
        f" (Python {platform.python_version()})\n"
    )
    print(
        f"{'change':<32}{'before':>7}{'after':>7}{'slower by':>11}"
        "   neighbours apart (median)"
    )
    for name, before, after in changes:
        ns_before, ns_after = ns_per_item(before), ns_per_item(after)
        gap_before, gap_after = median_gap(before), median_gap(after)
        print(
            f"{name:<32}{ns_before:>7.1f}{ns_after:>7.1f}{ns_after / ns_before:>10.1f}×"
            f"   {format_bytes(gap_before)} → {format_bytes(gap_after)}"
        )


def print_sizes(ints: list[int], rng: random.Random) -> None:
    """Shuffling only hurts once the list outgrows the CPU cache."""
    print("\nShuffling list(range(n)), by list size: ns per item\n")
    print(f"{'items':<12}{'in order':>9}{'shuffled':>10}{'slower by':>11}")
    for size in SIZES:
        in_order = ints[:size]  # the first `size` ints, made one after another
        ns_in_order = ns_per_item(in_order)
        ns_mixed = ns_per_item(shuffled(in_order, rng))
        print(
            f"{size:<12,}{ns_in_order:>9.1f}{ns_mixed:>10.1f}"
            f"{ns_mixed / ns_in_order:>10.1f}×"
        )


def main() -> None:
    rng = random.Random(SEED)
    # Make every number before measuring anything: memory freed along the way is
    # reused out of order, so numbers made later would not sit side by side
    ints = list(range(BIG))
    floats = [rng.random() for _ in range(BIG)]
    print_changes(ints, floats, rng)
    print_sizes(ints, rng)


if __name__ == "__main__":
    main()
