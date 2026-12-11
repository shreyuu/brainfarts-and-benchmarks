"""Why is a one-key dict slow?

Put 1,000,000 keys in a dict and delete all but one. It holds a single key, just like
{999999: None}, yet one loop over it takes thousands of times as long. Deleting a key
leaves a dead slot behind, deleting never shrinks a dict, and a loop walks past every
slot. The same dead slots slow down a dict used as a queue or as an LRU cache, so this
file also races one against an OrderedDict and a deque. Run it to time it all.

CPython only: the sizes come from sys.getsizeof, and dead slots are how CPython's
dicts delete.
"""

import platform
import sys
import timeit
from collections import OrderedDict, deque
from collections.abc import Callable
from typing import Any

BIG = 1_000_000  # keys put in the dict, then deleted down to one
QUEUE_SIZES = (10_000, 20_000, 40_000)
# A factor of 4 apart, so a dict gets the same share of spare room at every size
CACHE_SIZES = (1_000, 4_000, 16_000)
EVICTIONS_PER_KEY = 10  # a cache run evicts 10 times as many keys as the cache holds
REPEAT = 5  # timing runs per measurement; the fastest one is reported


def leftover(n: int) -> dict[int, None]:
    """A dict that held the keys 0 to n-1, with every key but the last deleted."""
    d = dict.fromkeys(range(n))
    for key in range(n - 1):
        del d[key]
    return d


def ns_per_loop(d: dict[int, None]) -> float:
    """Time one `for key in d` loop: nanoseconds, from the fastest of REPEAT runs."""
    timer = timeit.Timer("for key in d: pass", globals={"d": d})
    loops, _ = timer.autorange()  # enough loops for one run to take 0.2 s or more
    return min(timer.repeat(REPEAT, loops)) / loops * 1e9


def drain_dict(queue: dict[int, None]) -> list[int]:
    """Delete keys oldest first until none are left: the keys, in that order.

    A dict keeps its keys in the order they went in, so the oldest key is the first
    one a loop finds.
    """
    removed: list[int] = []
    while queue:
        oldest = next(iter(queue))
        del queue[oldest]
        removed.append(oldest)
    return removed


def drain_ordered_dict(queue: OrderedDict[int, None]) -> list[int]:
    """The same with an OrderedDict, which can take its oldest key directly."""
    return [queue.popitem(last=False)[0] for _ in range(len(queue))]


def drain_deque(queue: deque[int]) -> list[int]:
    """The same with a deque, which is built for taking items off either end."""
    return [queue.popleft() for _ in range(len(queue))]


# name: (build a queue holding the given items, empty it oldest first)
QUEUES: dict[str, tuple[Callable[[range], Any], Callable[[Any], list[int]]]] = {
    "dict": (dict.fromkeys, drain_dict),
    "OrderedDict": (OrderedDict.fromkeys, drain_ordered_dict),
    "deque": (deque, drain_deque),
}


def churn_dict(cache: dict[int, None]) -> list[int]:
    """Use a dict as a full cache: add new keys, evicting the oldest key for each.

    A cache holding the keys 0 to n-1 gets the keys n, n+1 and so on, until it has
    evicted EVICTIONS_PER_KEY * n keys. Returns the evicted keys, in order.
    """
    n = len(cache)
    evicted: list[int] = []
    for key in range(n, n + EVICTIONS_PER_KEY * n):
        cache[key] = None
        oldest = next(iter(cache))
        del cache[oldest]
        evicted.append(oldest)
    return evicted


def churn_ordered_dict(cache: OrderedDict[int, None]) -> list[int]:
    """The same with an OrderedDict."""
    n = len(cache)
    evicted: list[int] = []
    for key in range(n, n + EVICTIONS_PER_KEY * n):
        cache[key] = None
        evicted.append(cache.popitem(last=False)[0])
    return evicted


# name: (build a full cache holding the given keys, churn through new keys)
CACHES: dict[str, tuple[Callable[[range], Any], Callable[[Any], list[int]]]] = {
    "dict": (dict.fromkeys, churn_dict),
    "OrderedDict": (OrderedDict.fromkeys, churn_ordered_dict),
}


def fastest_ms[T](
    build: Callable[[range], T], work: Callable[[T], list[int]], n: int
) -> float:
    """Milliseconds for work(build(range(n))), from the fastest of REPEAT runs.

    Every run gets a freshly built queue or cache, and building it isn't timed.
    """
    runs = timeit.repeat(
        "work(fresh)",
        setup="fresh = build(range(n))",
        globals={"build": build, "work": work, "n": n},
        number=1,
        repeat=REPEAT,
    )
    return min(runs) * 1e3


def print_leftover() -> None:
    """Memory and loop time of three dicts that each hold the same one key."""
    many = leftover(BIG)
    dicts = [
        ("made with just that key", {BIG - 1: None}),
        (f"{BIG:,} keys put in, all but one deleted", many),
        ("a copy of the one above: dict(d)", dict(many)),
    ]
    loop_ns = [ns_per_loop(d) for _, d in dicts]
    print(
        f"Three dicts, each holding just the key {BIG - 1}"
        f" (Python {platform.python_version()})\n"
    )
    print(f"{'dict':<44}{'memory':>14}{'one loop':>14}{'slower by':>11}")
    for (name, d), ns in zip(dicts, loop_ns, strict=True):
        print(
            f"{name:<44}{sys.getsizeof(d):>12,} B{ns:>11,.0f} ns"
            f"{ns / loop_ns[0]:>10,.0f}×"
        )


def print_queues() -> None:
    """Empty a queue oldest first: a dict, an OrderedDict and a deque."""
    print(f"\nEmptying a queue, oldest item first: ms, fastest of {REPEAT} runs\n")
    print(f"{'items':<10}" + "".join(f"{name:>14}" for name in QUEUES))
    for n in QUEUE_SIZES:
        ms = [fastest_ms(build, drain, n) for build, drain in QUEUES.values()]
        print(f"{n:<10,}" + "".join(f"{time:>14.2f}" for time in ms))


def print_caches() -> None:
    """A full cache where each new key evicts the oldest: dict vs OrderedDict."""
    print(
        "\nKeeping a cache full, each new key evicts the oldest:"
        f" ns per eviction, fastest of {REPEAT} runs\n"
    )
    print(f"{'keys held':<10}" + "".join(f"{name:>14}" for name in CACHES))
    for size in CACHE_SIZES:
        evictions = EVICTIONS_PER_KEY * size
        ns = [
            fastest_ms(build, churn, size) * 1e6 / evictions
            for build, churn in CACHES.values()
        ]
        print(f"{size:<10,}" + "".join(f"{time:>14,.0f}" for time in ns))


def main() -> None:
    print_leftover()
    print_queues()
    print_caches()


if __name__ == "__main__":
    main()
