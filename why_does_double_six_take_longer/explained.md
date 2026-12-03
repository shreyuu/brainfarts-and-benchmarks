# Why does 6-6 take longer than 6-5?

This experiment asks a probability question with a trap in it:

> Roll one fair die over and over.  
> A 6 followed by a 6, and a 6 followed by a 5, are both 1-in-36 shots.  
> **Do you wait just as long for each?**

No. On average you wait **42 rolls** for 6-6 and **36 rolls** for 6-5, and the simulation agrees to within a fraction of a roll.

---

## 🔍 The Question

In [How long until dice match?](../how-long-until-dice-match/explained.md), three dice matching is also a 1-in-36 shot, and there the wait really is 36 rolls on average. Every roll of three dice is a brand-new try.

Here, the tries overlap. Rolls 1–2 form one pair, rolls 2–3 the next, and they share roll 2. So:

- Does the pattern you wait for change the wait, even at the same odds?
- If 6-6 is slower, is it also rarer?
- Which one shows up first if you race them?

---

## 🧪 What Was Tested

`experiment.py` (standard library only):

1. **Exact answer** – `expected_wait(pattern)` applies the overlap rule below.
2. **Simulation** – `first_to_appear([pattern], rng)` rolls a fresh die until the pattern shows up: 100,000 runs for each pair, 10,000 for each triple.
3. **One long stream** – `hit_positions` finds every hit of 6-6 and 6-5 in 3,600,000 rolls, overlaps included, and measures the gaps between hits.
4. **A race** – roll until either pair shows up, 100,000 times.

Everything uses a fixed seed (42), so the numbers below are reproducible.

---

## 📊 Results

```text
Rolls until the pattern first shows up (fair d6, seed 42)

pattern   theory   simulated mean (95% CI)  median     runs
6-5           36              35.8 ± 0.2        25  100,000
6-6           42              42.1 ± 0.3        30  100,000
1-2-3        216             218.3 ± 4.2       155   10,000
6-6-6        258             255.3 ± 4.9       179   10,000

One stream of 3,600,000 rolls

pattern       hits  mean gap  gaps of 1 roll
6-5        100,112      36.0            0.0%
6-6        100,287      35.9           16.7%

Race, 100,000 times: 6-6 shows up before 6-5 in 50.1% of races
```

- 6-6 takes **6 rolls longer** on average, and the median moves from 25 to 30, so a typical run is slower too.
- The triples show the same effect at 1-in-216 odds: 6-6-6 takes **258** rolls, 1-2-3 takes **216**.
- Yet in the long stream both pairs hit about 100,000 times: **once every 36 rolls**.
- Head to head, it's a **coin flip**.

---

## 📐 Why: The Overlap Rule

For a pattern on a fair die with `s` sides:

> **Average wait = the sum of sᵏ over every k where the pattern's first k faces equal its last k faces.**

| Pattern | Overlaps itself at | Average wait |
| --- | --- | --- |
| 6-5 | 2 faces (the whole pattern) | 36 |
| 6-6 | 1 and 2 faces | 6 + 36 = **42** |
| 1-2-3 | 3 faces | 216 |
| 6-5-6 | 1 and 3 faces | 6 + 216 = 222 |
| 6-6-6 | 1, 2 and 3 faces | 6 + 36 + 216 = **258** |

### The casino trick

Picture a fair casino. Before every roll, a new gambler walks in with 1 chip and bets it on the next roll being the pattern's first face. A fair bet on a d6 turns 1 chip into 6. A winner rides everything on the pattern's next face, and so on, until they lose or the pattern completes.

When the pattern completes after `T` rolls, the casino has taken in `T` chips and pays out to everyone still in:

- **6-5:** only the gambler who arrived 2 rolls ago is still in, holding **36 chips**. The one who arrived a roll later bet on a 6 and saw the 5.
- **6-6:** the gambler from 2 rolls ago holds 36 chips, and the one from 1 roll ago bet on a 6, saw it, and holds 6. **42 chips** in total.

Every bet is fair, so on average the casino breaks even: the average `T` equals the payout, 36 and 42. It's the same argument as the classic monkey-typing-ABRACADABRA puzzle.

### Checking it by hand

Let `E0` be the average number of rolls to go from scratch, and `E1` the average when the last roll was a 6.

- **6-6:** `E0 = 6 + E1` (about 6 rolls to see a 6) and `E1 = 1 + (5/6)·E0` (a 6 finishes; anything else starts over). So **E0 = 42**.
- **6-5:** `E0 = 6 + E1` and `E1 = 1 + (1/6)·E1 + (4/6)·E0` (a 5 finishes; a 6 keeps you one step in; 1–4 start over). So **E0 = 36**.

The tests check `expected_wait` against these hand-solved values, plus the coin versions: heads-tails takes 4 flips, heads-heads takes 6.

---

## 🧠 Why the Gaps Tell the Story

If both pairs show up equally often, why the different waits? The gaps between hits explain it.

- **After a 6-6 hit you're holding a 6**, a free head start on the next one. One time in six the next roll is a 6 and the second hit comes straight away (6-6-6 holds two). Those are the 16.7% of gaps that are 1 roll long.
- Every gap starts with that head start, so the average gap is `E1 = 36` rolls. A fresh start has no 6 yet: about 6 rolls to get one, then 36 more. **6 + 36 = 42.**
- **After a 6-5 hit you're holding a 5**, which is no help. Its gaps and its fresh-start wait are the same thing: 36. It can never hit twice in a row.

Hits that clump at the same average rate leave longer droughts between the clumps, and a fresh start begins in a drought. 6-6 hits can't even be 2 rolls apart: a 6 in between would have made a hit of its own.

---

## 🏁 The Race Twist

Roll until either pair shows up. Nothing happens until a 6 appears. The roll after it settles the race if it's a 6 (6-6 wins) or a 5 (6-5 wins); anything else sends you back to waiting for a 6. Two equally likely outcomes decide it, so the race is **50/50**, even though 6-6 is slower on its own. The simulation says 50.1%.

---

## 📈 Charts (`charts.ipynb`)

The notebook re-runs the simulations (about 5 seconds) with its own sample, and draws:

- **Still waiting** – the share of runs that haven't seen the pair after `n` rolls. The 6-6 curve sits above 6-5 the whole way: after 36 rolls, 42% of 6-6 runs are still waiting, against 36% of 6-5 runs.
- **Clumps** – the gaps between hits in one long stream. 6-6 spikes at 1 roll and has nothing at 2. 6-5 has nothing at 1.

A table of the same numbers sits above each chart.

---

## ✅ Correctness Guarantees

`tests/test_double_six.py` has 27 tests:

- `expected_wait` matches hand-solved Markov chains (36, 42, 216, 222, 258, and the coin's 4 and 6)
- patterns a die can't roll (a 7, a 0, a 2.5, an empty pattern) raise `ValueError` instead of rolling forever
- scanning fixed roll sequences counts overlapping hits, handles patterns of different lengths, and a race goes to the pair that completes first
- the die rolls exactly the faces 1–6
- seeded simulations land within 3 standard errors of 36 and 42 (and of the coin's 4 and 6), and the race within 3 standard errors of 50%

As in the rest of this repo, correctness is asserted and the simulated numbers are reported.

---

## ⏱️ Time & Space Complexity (Big-O)

Let:

- `k` = pattern length (2 or 3 here)
- `T` = rolls until the pattern shows up (about 6ᵏ on average)
- `n` = rolls in the long stream

| Step | Time | Space |
| --- | --- | --- |
| `expected_wait` | `O(k²)` | `O(k)` |
| one simulated wait | `O(T × k)` | `O(k)`: a window of the last `k` rolls |
| scanning the stream | `O(n × k)` | `O(n)`: the stream and its hit positions |

---

## ❌ What This Experiment Is NOT

- ❌ Not a claim that 6-6 is rarer: it shows up exactly as often
- ❌ Not a general solver for pattern races (Penney's game): only 6-6 vs 6-5 is raced
- ❌ Not about loaded dice: the die is fair
- ❌ Not fast: pure Python, one roll at a time, written to be read

---

## ▶️ How to Run

From the repository root:

```bash
python why_does_double_six_take_longer/experiment.py   # the tables above, about 5 seconds
pytest -q why_does_double_six_take_longer              # 27 tests
```

For the charts, open `charts.ipynb` in VS Code or JupyterLab and run all cells.

---

## 🧠 Final Takeaway

> Same odds per try ≠ same wait.

> When tries overlap, a pattern that overlaps itself arrives in clumps, and clumps leave longer droughts.

> Over a long stream, 6-6 and 6-5 show up equally often. From a standing start, one takes 42 rolls and the other 36.
