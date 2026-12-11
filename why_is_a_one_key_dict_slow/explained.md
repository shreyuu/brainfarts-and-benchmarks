# Why is a one-key dict slow?

This experiment asks a question that seems to have an obvious answer:

> Put 1,000,000 keys in a dict, then delete all but one.  
> It now holds a single key, just like `{999999: None}`.  
> **Does looping over it take the same time?**

No. One loop over it takes about **11,700× as long**, and the dict still takes **41.9 MB** of memory, the same as when it held all 1,000,000 keys. Deleting a key doesn't give its slot back.

---

## 🔍 The Question

`for key in d` visits each key once. Both dicts hold one key and `len()` says 1 for both, so on paper the loop should cost the same.

- Does a dict remember how big it used to be?
- If it does, what makes it forget?
- Where would that show up in real code?

---

## 🧪 What Was Tested

`experiment.py` (standard library only):

1. **Three dicts holding the same one key** – one made with just that key; the **leftover**, which held the keys 0 to 999,999 before every key but the last was deleted; and a copy of the leftover, `dict(d)`.
2. **Memory** – `sys.getsizeof` of each.
3. **Loop time** – `ns_per_loop` times `for key in d: pass` with `timeit`. Each run does enough loops to take at least 0.2 seconds, and the fastest of 5 runs is kept.
4. **A queue, emptied oldest item first** – 10,000, 20,000 and 40,000 items in a `dict`, an `OrderedDict` and a `deque`, taken out oldest first until the queue is empty. A dict has no "remove the oldest" method, so it deletes `next(iter(d))`, the first key a loop finds.
5. **A cache, kept full** – 1,000, 4,000 and 16,000 keys in a `dict` and an `OrderedDict`, used like a full LRU cache: every new key evicts the oldest one (`next(iter(d))` for the dict, `popitem(last=False)` for the OrderedDict). Each run adds 10 times as many new keys as the cache holds, and the time is reported per eviction. The sizes are a factor of 4 apart on purpose; the cache section below explains why.

`fastest_ms` times steps 4 and 5: it builds a fresh queue or cache for each of 5 runs, times only the work, and keeps the fastest run. Timings vary from run to run, so they are reported, never asserted.

---

## 📊 Results

```text
Three dicts, each holding just the key 999999 (Python 3.14.6)

dict                                                memory      one loop  slower by
made with just that key                              224 B         20 ns         1×
1,000,000 keys put in, all but one deleted    41,943,128 B    233,404 ns    11,720×
a copy of the one above: dict(d)                     224 B         20 ns         1×

Emptying a queue, oldest item first: ms, fastest of 5 runs

items               dict   OrderedDict         deque
10,000             12.09          0.43          0.13
20,000             48.08          0.89          0.26
40,000            189.86          1.88          0.55

Keeping a cache full, each new key evicts the oldest: ns per eviction, fastest of 5 runs

keys held           dict   OrderedDict
1,000                252            68
4,000                819            66
16,000             3,155            70
```

Three runs on an Apple M4 Pro gave 11,550–11,720× for the leftover, 189–194 ms for the dict queue at 40,000 items, and 3.1–3.2 µs per eviction for the dict cache at 16,000 keys. An earlier session on the same Mac measured everything about 1.6× slower (389 µs for the leftover loop), probably because it was busier, yet the ratios barely moved (11,800–12,300× for the leftover).

- The leftover holds one key and takes **41.9 MB**, exactly what a dict of 1,000,000 keys takes. The dict made with that key takes **224 bytes**.
- One loop over the leftover takes **233 µs**. Over the fresh dict, **20 ns**.
- `dict(d)` copies the leftover into **224 bytes**, and looping over the copy is as fast as over the fresh dict.
- Emptying a dict oldest first takes **4× as long each time the queue doubles** (12.1, 48.1, 190 ms). An OrderedDict and a deque take 2× as long, as you'd expect. At 40,000 items the dict takes **about 350× as long as the deque** and 100× as long as the OrderedDict.
- Used as a full cache, the dict pays more per eviction the bigger it is: **0.25 µs** at 1,000 keys, **3.2 µs** at 16,000. The OrderedDict stays at about **0.07 µs**, so at 16,000 keys the dict is 45× slower.

---

## 🧠 Why: Deleting Leaves a Dead Slot

Since Python 3.6, a CPython dict is two arrays:

- **Slots**, in the order the keys went in. Each slot holds a key, its value and its hash. A new key takes the next slot at the end.
- **An index**: a hash table that points to slots. `d[key]` hashes the key and jumps through the index straight to its slot.

Deleting a key empties its slot but leaves it where it is: a **dead slot**. Closing the gap would mean moving every later slot and fixing the index for each one, so a single delete would take time in proportion to the dict's size. CPython keeps deletes fast by leaving the gap.

A loop has to hand out keys in the order they went in, and only the slots know that order. So a loop walks the slots from the first to the last one used and skips the dead ones. The leftover has used 1,000,000 slots and 999,999 of them are dead, so every loop walks past 999,999 dead slots to hand out one key: about 0.23 ns each, 233 µs in all.

The memory is the room the dict made for 1,000,000 keys: an index of 2,097,152 positions at 4 bytes each (8.4 MB) and room for 1,398,101 slots at 24 bytes each (33.6 MB). Add 96 bytes of bookkeeping and you get the 41,943,128 bytes `sys.getsizeof` reports, for one key.

---

## 🧹 What Shrinks It

Deleting never does. A dict only shrinks when it is **rebuilt**: new arrays sized for the keys it holds at that moment, with the dead slots left out.

| What you do to the leftover | Rebuilt? | Memory after |
| --- | --- | --- |
| delete more keys | never | 41.9 MB |
| `dict(d)` | always | 224 B |
| `d.copy()` | here, yes; in general only once more than a third of its slots are dead | 224 B |
| `d.clear()` | yes, emptied | 64 B |
| add new keys | when the room at the end runs out | sized for the keys it holds then |

New keys always take the next slot at the end, past the dead ones. The leftover has room for 398,101 more (1,398,101 − 1,000,000), and the key after that triggers a rebuild. If you only added keys, the dict now holds 398,102 of them and gets rebuilt just as big, minus the dead slots. If you deleted a key for each one you added, like a queue that stays the same length, it gets rebuilt at the size its few keys need: the test that keeps one key ends at 224 bytes.

The `d.copy()` and `d.clear()` rows come from quick checks outside the script. `d.copy()` takes a shortcut: while at least two-thirds of the used slots are live, it copies the slots as they are, dead ones included. With a third of 30,000 keys deleted from the front, `next(iter(d.copy()))` was as slow as on the original (2.3 µs); with 35% deleted it took 28 ns. `dict(d)` always builds a fresh dict.

---

## 🚶 The Twist: A Dict Makes a Slow Queue

A dict keeps its keys in order, so the oldest key is always `next(iter(d))`. That makes a dict look like a handy queue. But `iter(d)` starts at the first slot every time, and every key taken out so far has left a dead slot there.

The k-th removal walks past k − 1 dead slots, so emptying 40,000 keys walks past about 800 million of them. At the same 0.23 ns per dead slot that the loop showed, that's 186 ms; the run took 190.

An `OrderedDict` also keeps its keys in a linked list and unlinks the oldest one directly. A `deque` is built for taking items off either end. Each takes the same time per item however long the queue is.

---

## 🗄️ A Second Twist: A Dict Makes a Slow Cache

Because dicts keep their order, a common recipe for an LRU cache is a plain dict that evicts `next(iter(d))` when it's full. Unlike the queue, this dict never runs dry. Every eviction leaves a dead slot at the front, every new key takes a slot at the end, and when the room at the end runs out the dict is rebuilt without the dead slots. So its memory stays bounded.

The walk isn't. Between rebuilds, dead slots pile up in front of the oldest key, and every eviction walks past all of them. A rebuild leaves room for between 1 and 3 times as many new keys as the dict holds, so the pile grows with the cache. At 0.23 ns per dead slot, 3.2 µs per eviction means each one walked past about 13,000 dead slots in a cache of 16,000 keys. The OrderedDict unlinks its oldest key directly, so its evictions cost the same at every size.

That room is why the sizes are a factor of 4 apart. A rebuild sizes the index at three times the keys, rounded up to a power of two, so the share of spare room jumps around from one size to the next. A factor of 4 keeps it the same, so the three rows compare fairly. A quick check outside the script shows the jumps: a cache of 10,000 keys spent 1.4 µs per eviction, and one of 12,000 keys spent 3.3 µs, more than the 3.0 µs one of 16,000 keys spent in the same check.

---

## 📈 Charts (`charts.ipynb`)

The notebook empties all three queues at 10 sizes from 4,000 to 40,000 items (under 10 seconds) and draws how long each removal takes. The dict's line climbs in a straight line, to 4.8 µs per removal at 40,000 items. The OrderedDict (0.05 µs) and the deque (0.01 µs) stay flat. A table of the same numbers sits above the chart. The cache race is in the script only: its chart would have the same shape.

---

## ✅ Correctness Guarantees

`tests/test_one_key_dict.py` has 11 tests:

- `leftover` keeps only the last key
- on this CPython, deleting keys never shrinks a dict, and both `dict(d)` and `d.copy()` of the leftover are as small as a dict made with one key
- adding more keys than there is room for rebuilds the dict at the size its keys need
- the dict, OrderedDict and deque queues each hand back every item oldest first and end up empty
- the dict and OrderedDict caches evict their oldest keys first and stay full
- `fastest_ms` gives every timed run a freshly built queue

As in the rest of this repo, timings depend on the machine, so they are reported and never asserted.

---

## ⏱️ Time & Space Complexity (Big-O)

Let `n` = keys in the dict, and `s` = slots it has used since it was last rebuilt, live or dead.

| Operation | Time |
| --- | --- |
| `d[key]`, `key in d`, `del d[key]` | `O(1)` on average |
| `for key in d` | `O(s)`, not `O(n)` |
| `next(iter(d))` | one step per dead slot before the first live key |
| emptying `n` keys oldest first from a dict | `O(n²)` |
| the same with an OrderedDict or a deque | `O(n)` |
| evicting the oldest key from a full dict cache | `O(n)` on average |
| the same with an OrderedDict | `O(1)` |
| `dict(d)` | `O(s)` |

Space: the dict takes `O(s)` memory, dead slots included, until it is rebuilt. `dict(d)` makes a fresh one of `O(n)`.

---

## ❌ What This Experiment Is NOT

- ❌ Not about lookups: `d[key]` and `key in d` go through the index, not the slots. A quick check outside the script gave 13.5 ns on the leftover and on the fresh dict alike.
- ❌ Not a reason to avoid `del`: a dict that lost a few keys barely notices. Each deleted key costs one dead slot, and only loops pay for it.
- ❌ Not about `popitem()`: it takes the newest key, from the end, and trims dead slots off the end as it goes, so a dict used as a stack stays fast. A quick check emptied 40,000 keys newest first in 1.3 ms, building the dict included.
- ❌ Not about `functools.lru_cache`: it keeps its own linked list, like an OrderedDict (not measured here).
- ❌ Not portable: slot sizes, how much room a rebuild leaves and the `d.copy()` shortcut are CPython details. PyPy and other Pythons build dicts their own way (not measured).

---

## ▶️ How to Run

From the repository root:

```bash
python why_is_a_one_key_dict_slow/experiment.py   # the tables above, about 15 seconds
pytest -q why_is_a_one_key_dict_slow              # 11 tests
```

For the chart, open `charts.ipynb` in VS Code or JupyterLab and run all cells.

---

## 🧠 Final Takeaway

> `len(d)` counts the keys a dict holds. A loop pays for every key it has held since it was last rebuilt.

> Deleting is fast because it leaves the slot behind. Loops pay for that later.

> Emptied most of a dict? `d = dict(d)`. Need a queue? Use a `deque`. A cache that evicts its oldest key? Use an `OrderedDict` or `functools.lru_cache`.
