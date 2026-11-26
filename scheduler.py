#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scheduler.py  -  the scheduling logic for PrimoGems (PT 101 Final Project, Topic 2)

Contains the CPUScheduler class only: FCFS, non-preemptive SJF, preemptive SRTF and
Round Robin, plus input validation, sample data and the self-test.
There is NO GUI code here, so it can be imported and tested on its own:

    from scheduler import CPUScheduler
    result = CPUScheduler().run_all(procs, quantum=3)

Run the self-test:   python scheduler.py          (or  python PrimoGems.py --test)

Formulas used
    CT  = completion time
    TAT = CT - AT
    WT  = TAT - BT
    RT  = first start time - AT

Tie-breaking
    FCFS / SJF / SRTF : arrival time, then input order.
    Round Robin       : if a new process arrives at the exact moment a quantum expires,
                        the preempted process is re-queued first (matches the instructor's
                        sample output). Switchable with rr_preempted_first=False.
"""

import random


# ======================================================================
#  CLASS 1 :  CPUScheduler   (all the logic - NO tkinter code in here)
# ======================================================================
class CPUScheduler:
    """Scheduling algorithms + input validation + sample data + self-test.

    A process is a dict {"pid": str, "at": int, "bt": int}.
    A Gantt segment is a tuple (pid_or_None, start, end); None means the CPU is idle.
    Every algorithm returns a result dict:
        name, segs, rows (per-process CT/TAT/WT/RT), avg, ctx, log, end
    """

    def __init__(self, quantum=3, rr_preempted_first=True):
        self.quantum = quantum
        self.rr_preempted_first = rr_preempted_first

    # ------------------------------------------------ input validation / data
    @staticmethod
    def validate_process(pid, at, bt, existing, exclude=None):
        """Return a clean process dict or raise ValueError with a readable message."""
        pid = str(pid).strip()
        if not pid or " " in pid or len(pid) > 8:
            raise ValueError("PID must be 1-8 characters with no spaces.")
        if any(p["pid"] == pid for i, p in enumerate(existing) if i != exclude):
            raise ValueError("PID '%s' already exists." % pid)
        try:
            at, bt = int(at), int(bt)
        except ValueError:
            raise ValueError("Arrival and burst time must be whole numbers.")
        if at < 0:
            raise ValueError("Arrival time cannot be negative.")
        if bt <= 0:
            raise ValueError("Burst time must be at least 1.")
        return {"pid": pid, "at": at, "bt": bt}

    @staticmethod
    def validate_quantum(value):
        try:
            q = int(value)
        except ValueError:
            raise ValueError("Time quantum must be a whole number >= 1.")
        if q <= 0:
            raise ValueError("Time quantum must be a whole number >= 1.")
        return q

    @staticmethod
    def next_pid(existing):
        n = len(existing) + 1
        while any(p["pid"] == "P%d" % n for p in existing):
            n += 1
        return "P%d" % n

    @staticmethod
    def sample_processes():
        """The instructor's sample (Round Robin, q=3). Returns (procs, quantum)."""
        return ([{"pid": "P1", "at": 0, "bt": 7}, {"pid": "P2", "at": 1, "bt": 4},
                 {"pid": "P3", "at": 2, "bt": 3}, {"pid": "P4", "at": 3, "bt": 5}], 3)

    @staticmethod
    def random_processes():
        n = random.randint(4, 6)
        procs = [{"pid": "P%d" % (i + 1), "at": random.randint(0, 8), "bt": random.randint(1, 9)}
                 for i in range(n)]
        return procs, random.randint(2, 4)

    # ------------------------------------------------ shared helpers
    @staticmethod
    def merge_segments(segs):
        """Join back-to-back segments that belong to the same process / idle."""
        out = []
        for pid, s, e in segs:
            if e <= s:
                continue
            if out and out[-1][0] == pid and out[-1][2] == s:
                out[-1] = (pid, out[-1][1], e)
            else:
                out.append((pid, s, e))
        return out

    @staticmethod
    def build_result(name, procs, segs, first, ct, log=None):
        """Compute CT/TAT/WT/RT per process, averages and context switches."""
        rows, n = [], len(procs)
        for p in procs:
            pid = p["pid"]
            tat = ct[pid] - p["at"]
            wt = tat - p["bt"]
            rt = first[pid] - p["at"]
            rows.append({"pid": pid, "at": p["at"], "bt": p["bt"], "ct": ct[pid],
                         "tat": tat, "wt": wt, "rt": rt})
        avg = {k: sum(r[k] for r in rows) / n for k in ("ct", "tat", "wt", "rt")}
        run_order = [x[0] for x in segs if x[0] is not None]
        ctx = sum(1 for i in range(1, len(run_order)) if run_order[i] != run_order[i - 1])
        return {"name": name, "segs": segs, "rows": rows, "avg": avg,
                "ctx": ctx, "log": log or [], "end": segs[-1][2] if segs else 0}

    # ------------------------------------------------ the four algorithms
    def fcfs(self, procs):
        order = sorted(range(len(procs)), key=lambda i: (procs[i]["at"], i))
        t, segs, first, ct = 0, [], {}, {}
        for i in order:
            p = procs[i]
            if t < p["at"]:
                segs.append((None, t, p["at"]))
                t = p["at"]
            first[p["pid"]] = t
            segs.append((p["pid"], t, t + p["bt"]))
            t += p["bt"]
            ct[p["pid"]] = t
        return self.build_result("FCFS", procs, self.merge_segments(segs), first, ct)

    def sjf(self, procs):
        """Non-preemptive Shortest Job First."""
        n = len(procs)
        done, t, segs, first, ct = set(), 0, [], {}, {}
        while len(done) < n:
            ready = [i for i in range(n) if i not in done and procs[i]["at"] <= t]
            if not ready:
                nxt = min(procs[i]["at"] for i in range(n) if i not in done)
                segs.append((None, t, nxt))
                t = nxt
                continue
            i = min(ready, key=lambda k: (procs[k]["bt"], procs[k]["at"], k))
            p = procs[i]
            first[p["pid"]] = t
            segs.append((p["pid"], t, t + p["bt"]))
            t += p["bt"]
            ct[p["pid"]] = t
            done.add(i)
        return self.build_result("SJF", procs, self.merge_segments(segs), first, ct)

    def srtf(self, procs):
        """Preemptive Shortest Remaining Time First (event driven)."""
        n = len(procs)
        rem = [p["bt"] for p in procs]
        t, segs, first, ct = 0, [], {}, {}
        while any(r > 0 for r in rem):
            ready = [i for i in range(n) if rem[i] > 0 and procs[i]["at"] <= t]
            if not ready:
                nxt = min(procs[i]["at"] for i in range(n) if rem[i] > 0)
                segs.append((None, t, nxt))
                t = nxt
                continue
            i = min(ready, key=lambda k: (rem[k], procs[k]["at"], k))
            future = [procs[k]["at"] for k in range(n) if rem[k] > 0 and procs[k]["at"] > t]
            run = rem[i] if not future else min(rem[i], min(future) - t)
            pid = procs[i]["pid"]
            first.setdefault(pid, t)
            segs.append((pid, t, t + run))
            rem[i] -= run
            t += run
            if rem[i] == 0:
                ct[pid] = t
        return self.build_result("SRTF", procs, self.merge_segments(segs), first, ct)

    def round_robin(self, procs, quantum=None, preempted_first=None):
        """Round Robin. Logs every quantum with remaining burst + queue state."""
        quantum = self.quantum if quantum is None else quantum
        preempted_first = self.rr_preempted_first if preempted_first is None else preempted_first
        n = len(procs)
        order = sorted(range(n), key=lambda i: (procs[i]["at"], i))
        rem = [p["bt"] for p in procs]
        queue, ptr, t = [], 0, 0
        segs, log, first, ct = [], [], {}, {}
        finished, step = 0, 0

        def admit(limit, inclusive):
            nonlocal ptr
            while ptr < n:
                at = procs[order[ptr]]["at"]
                if (at <= limit) if inclusive else (at < limit):
                    queue.append(order[ptr])
                    ptr += 1
                else:
                    break

        while finished < n:
            if not queue:
                nxt = procs[order[ptr]]["at"]
                if nxt > t:
                    segs.append((None, t, nxt))
                    t = nxt
                admit(t, True)
                continue
            i = queue.pop(0)
            pid = procs[i]["pid"]
            run = min(quantum, rem[i])
            start = t
            t += run
            rem[i] -= run
            first.setdefault(pid, start)
            segs.append((pid, start, t))
            if preempted_first:
                admit(t, False)
                if rem[i] > 0:
                    queue.append(i)
                admit(t, True)
            else:
                admit(t, True)
                if rem[i] > 0:
                    queue.append(i)
            if rem[i] == 0:
                ct[pid] = t
                finished += 1
            step += 1
            log.append({"n": step, "start": start, "end": t, "pid": pid, "ran": run,
                        "rem": rem[i], "queue": [procs[k]["pid"] for k in queue]})
        return self.build_result("ROUND ROBIN (q=%d)" % quantum, procs, segs, first, ct, log)

    def run_all(self, procs, quantum=None, rr_preempted_first=None):
        return {"FCFS": self.fcfs(procs), "SJF": self.sjf(procs), "SRTF": self.srtf(procs),
                "RR": self.round_robin(procs, quantum, rr_preempted_first)}

    # ------------------------------------------------ comparison
    @staticmethod
    def compare_summary(results):
        """Best algorithm per metric -> list of (label, [winners], best_value)."""
        lines = []
        for key, label in (("tat", "Average Turnaround Time"),
                           ("wt", "Average Waiting Time"),
                           ("rt", "Average Response Time")):
            best = min(r["avg"][key] for r in results.values())
            win = [r["name"].split(" (")[0] for r in results.values()
                   if abs(r["avg"][key] - best) < 1e-9]
            lines.append((label, win, best))
        return lines

    # ------------------------------------------------ self test  (python PrimoGems.py --test)
    @staticmethod
    def self_test():
        s = CPUScheduler()
        base = [{"pid": "P1", "at": 0, "bt": 8}, {"pid": "P2", "at": 1, "bt": 4},
                {"pid": "P3", "at": 2, "bt": 9}, {"pid": "P4", "at": 3, "bt": 5}]
        cases = [
            ("TC1  FCFS  P1=24 P2=3 P3=3 (all AT 0)",
             lambda: s.fcfs([{"pid": "P1", "at": 0, "bt": 24}, {"pid": "P2", "at": 0, "bt": 3},
                             {"pid": "P3", "at": 0, "bt": 3}]),
             {"wt": 17.0, "tat": 27.0}),
            ("TC2  SJF   P1(0,8) P2(1,4) P3(2,9) P4(3,5)", lambda: s.sjf(base), {"wt": 7.75}),
            ("TC3  SRTF  P1(0,8) P2(1,4) P3(2,9) P4(3,5)", lambda: s.srtf(base), {"wt": 6.5}),
            ("TC4  RR q=3 P1(0,7) P2(1,4) P3(2,3) P4(3,5)  [guideline sample]",
             lambda: s.round_robin(s.sample_processes()[0], 3),
             {"ct:P1": 17, "ct:P2": 16, "ct:P3": 9, "ct:P4": 19}),
        ]
        ok_all = True
        for title, fn, expected in cases:
            res = fn()
            print(title)
            for k, exp in expected.items():
                if k.startswith("ct:"):
                    act = next(r["ct"] for r in res["rows"] if r["pid"] == k[3:])
                else:
                    act = res["avg"][k]
                ok = abs(act - exp) < 0.01
                ok_all &= ok
                print("   %-8s expected=%-7s actual=%-7.2f %s" % (k, exp, act, "PASS" if ok else "FAIL"))
        print("\nALL TESTS PASSED" if ok_all else "\nSOME TESTS FAILED")
        return ok_all


if __name__ == "__main__":
    import sys
    sys.exit(0 if CPUScheduler.self_test() else 1)