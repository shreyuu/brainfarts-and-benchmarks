# Why is a shuffled list slower?

This experiment asks a performance question with a trap in it:

> Take a big list of numbers and shuffle it.  
> Same numbers, same length, and `sum()` still adds each one once.  
> **Does it take the same time?**

No. On a list of 4,000,000 ints, `sum()` takes about **5.5× longer** after a shuffle. The work didn't change. Where the numbers sit in memory did.

---

## 🔍 The Question

`sum(items)` walks the list once and adds every item. That's `O(n)` in any order, so on paper the order can't matter.

- Does shuffling change the speed at all?
- If it does, is it the order of the *values* that matters, or something else?
- Do small lists care too?

---

## 🧪 What Was Tested

`experiment.py` (standard library only):

1. **Two big lists, made first** – `list(range(4_000_000))` and 4,000,000 random floats, both built before anything is measured (the gotcha below explains why).
2. **Timing** – `ns_per_item` times `sum()` with `timeit`, keeps the fastest of 5 runs and divides by the list length. Small lists get summed many times per run, so each run is long enough to time.
3. **Where things sit** – `median_gap` reads each item's memory address with `id()` (in CPython, that's what `id()` returns) and reports the median distance between neighbours, over up to 100,000 pairs spread across the list.
4. **Three changes** to the 4,000,000-item lists: shuffle the ints; shuffle them, then sort them again; sort the random floats by value.
5. **Four sizes** – the first 10,000, 100,000, 1,000,000 and 4,000,000 ints, in order and shuffled.

The shuffles use a fixed seed (42). Timings still vary from run to run, so they are reported, never asserted.

---

## 📊 Results

```text
sum() of 4,000,000 numbers: ns per item, fastest of 5 runs (Python 3.14.6)

change                           before  after  slower by   neighbours apart (median)
shuffle list(range(n))              2.0   11.2       5.6×   32 B → 37.7 MB
shuffle it, then sort it again      2.0    2.1       1.0×   32 B → 32 B
sort random floats by value         1.8    9.8       5.4×   32 B → 37.5 MB

Shuffling list(range(n)), by list size: ns per item

items        in order  shuffled  slower by
10,000            2.0       2.5       1.2×
100,000           2.1       2.6       1.2×
1,000,000         2.0       7.6       3.8×
4,000,000         2.0      11.2       5.7×
```

Three runs on an Apple M4 Pro gave 5.3–5.6× for the shuffle and 5.2–5.4× for the sorted floats. The re-sort was 1.0× every time. The size table shuffles and times again from scratch, so its rows vary too: 5.2–5.7× at 4,000,000 items and 3.1–3.8× at 1,000,000, where the slowdown climbs fastest.

- Shuffled, the same 4,000,000 ints sum **5.6× slower**, to the same total.
- Sort the shuffled list again and it's **as fast as before**.
- Sort random floats by value and they sum **5.4× slower**. Being sorted isn't what makes a list fast.
- Small lists barely care: **1.2×** at 10,000 and 100,000 items. The jump comes after that.

---

## 🧠 Why: A List Holds Addresses, Not Numbers

A Python list doesn't store numbers. It stores 8-byte pointers to number objects that live elsewhere in memory, and `sum()` follows every pointer to read the number behind it.

- **Made in order**, the objects sit side by side. `list(range(n))` creates one int after another, and each lands in the next 32-byte slot (an int takes 28 bytes, rounded up to 32). Neighbours in the list are neighbours in memory, **32 bytes apart**. The CPU loads memory a cache line at a time (128 bytes on this Mac, so four ints per line) and fetches ahead when it sees a steady pattern, so most reads are already in the cache.
- **Shuffled**, the list holds the same pointers in a random order. The next object can be anywhere in the 128 MB the ints take up: **37.7 MB away** at the median. Almost every read needs a cache line that isn't there yet.

So what counts is **memory order**, not value order:

| List | Values | Memory | `sum()` |
| --- | --- | --- | --- |
| `list(range(n))` | in order | in order | fast |
| the same list, shuffled | random | random | slow |
| shuffled, then sorted again | in order | in order: the same objects, back in place | fast |
| random floats, as made | random | in order | fast |
| the same floats, sorted by value | in order | random | slow |

The last row is the twist. A float's size has nothing to do with when it was made, so visiting the floats from smallest to largest jumps around memory at random.

---

## 📏 When It Starts to Hurt

`charts.ipynb` times 25 list sizes from 1,000 to 4,000,000 and marks this M4 Pro's caches, read with `sysctl` for its performance cores: a 128 KB L1 data cache and a 16 MB L2. At 32 bytes per int, those hold about 4,000 and 500,000 ints.

- **Up to ~4,000 items**, its ints fit in L1 and shuffling makes little difference (1.1–1.2×).
- **Up to ~500,000 items**, they fit in L2: shuffled costs 1.0–1.5×, still small.
- **Past L2**, it climbs: about 2.3× at 700,000 items, 3.7× at 1,000,000 and 5.4× at 4,000,000.

The steepest part of the climb comes a little past the L2 line, between 700,000 and 1,000,000 items (22 to 32 MB of ints). Apple's chips also have a system-level cache that `sysctl` doesn't list, which is probably why.

---

## ⚠️ A Gotcha: Freed Memory Comes Back Shuffled

The first quick version of this experiment built a fresh `list(range(n))` for each size, after freeing the previous size's lists. From 1,000,000 items up, its "in order" lists had neighbours about **4 KB** apart instead of 32 bytes.

CPython hands freed memory back out last-freed-first. Free a pile of objects in shuffled order, and the next objects you make fill those slots in that shuffled order. The timings barely moved, since the slots were still close together, but the gap measurement said the list wasn't in order, and it was right.

The fix in `experiment.py`: make every number first, then measure, and take each smaller list as the first `n` ints of the big one.

---

## 📈 Charts (`charts.ipynb`)

The notebook re-runs the timings for 25 list sizes (about 10 seconds) and draws nanoseconds per item, in order and shuffled. On a Mac with Apple silicon it reads the cache sizes with `sysctl` and marks where the ints fill the L1 and L2 caches. Elsewhere it leaves those lines out. A table of the same numbers sits above the chart.

---

## ✅ Correctness Guarantees

`tests/test_shuffled_list.py` has 12 tests:

- `shuffled` returns the same objects in a new order and leaves the original list alone
- `median_gap` gets hand-built lists exactly right: it measures distance both ways, ignores a rare far jump, and looks across the whole list, not just its start
- `median_gap` measures no more than 100,000 pairs, however long the list
- `format_bytes` picks a readable unit
- the premise holds on this CPython: a list built in order sits together in memory until it's shuffled, and sorting random floats by value scatters them

As in the rest of this repo, timings depend on the machine, so they are reported and never asserted.

---

## ⏱️ Time & Space Complexity (Big-O)

Let `n` = items in the list.

| Step | Time | Space |
| --- | --- | --- |
| `sum()`, in order or shuffled | `O(n)` | `O(1)` |
| `shuffled` | `O(n)` | `O(n)`: new pointers, the same numbers |
| sorting | `O(n log n)` | `O(n)` |
| `median_gap` | `O(k log k)` for `k` ≤ 100,000 pairs | `O(k)` |

The Big-O is the same in order and shuffled. The difference is a constant factor, and the hardware sets it.

---

## ❌ What This Experiment Is NOT

- ❌ Not a reason to avoid shuffling: lists that fit in the cache barely notice
- ❌ Not about NumPy, whose arrays hold the numbers themselves rather than pointers (not measured here)
- ❌ Not portable numbers: cache sizes, and so the point where it starts to hurt, differ between machines
- ❌ Not about PyPy or the free-threaded build, which manage memory differently

---

## ▶️ How to Run

From the repository root:

```bash
python why_is_a_shuffled_list_slower/experiment.py   # the tables above, about 5 seconds
pytest -q why_is_a_shuffled_list_slower              # 12 tests
```

For the chart, open `charts.ipynb` in VS Code or JupyterLab and run all cells.

---

## 🧠 Final Takeaway

> Same work ≠ same speed.

> A list of numbers is a list of addresses. Visit them in the order they were made and the CPU streams through memory. Shuffle them and it keeps stopping to fetch.

> Big-O counts the steps. The cache decides what each step costs.
