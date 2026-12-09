"""
This file contains an example of how you can run your metaheuristic with a bound of n seconds and providing a specific problem instance. Your final submitted algorithm should work with this file
with no issue. Otherwise, it may not be able to participate in the tournament. 

Example of how to call this file from the terminal:
python tester.py -d 180 -i 01.json

OR
 
python tester.py --deadline 180 --instance 01.json

& 'C:/Users/Lidia/anaconda3/envs/OPT/python.exe' '"c:/Users/Lidia/Downloads/files (3)/tester.py"' -d 120 -i '"c:/Users/Lidia/Downloads/files (3)/01.json"'
"""

import click #May need to pip install click
from metaheuristic import Metaheuristic
from func_timeout import func_timeout, FunctionTimedOut #Requires pip install func_timeout
import time

@click.command()
@click.option(
    "-d",
    "--deadline",
    type=int,
    default=180,
    help="Execution deadline"
)
@click.option(
    "-i",
    "--instance",
    type=click.Path(exists=True),
    required=True,
    help="Path to the problem instance to be solved"
)
def run_metaheuristic(deadline, instance):
    met = Metaheuristic(deadline, instance)
    total_time = None
    try:
        t1 = time.time()
        func_timeout(deadline, met.run)
        total_time = time.time() - t1
    except FunctionTimedOut:
        total_time = deadline
    #TODO: Whatever you want to do after executing your metaheuristic
    best_schedule = met.get_best_solution()

    if best_schedule is None:
        print(f"[FALLO] No se obtuvo solución factible (tiempo: {total_time:.2f}s, motivo: {met.termination_reason})")
        return

    sol = met.best_solution
    cnt = [[0] * met._D for _ in range(met._S + 1)]
    skills_ok = True

    penalties = {
        "demand": 0,
        "assignments": 0,
        "working_streaks": 0,
        "free_streaks": 0,
        "complete_weekends": 0,
        "same_shift_weekends": 0,
        "unwanted_patterns": 0,
        "days_off": 0,
        "shift_off": 0,
    }

    for n, row in enumerate(sol):
        for d, s in enumerate(row):
            if s < 0 or s > met._S or not met._q[n][s]:
                skills_ok = False
            if s > 0:
                cnt[s][d] += 1

        min_a, max_a, min_c, max_c, min_f, max_f, comp, same, pats, doff, soff = met._params[n]

        work = run = 0
        prev = row[0] != 0
        for x in row + [-1]:  # mismo centinela que _row_cost para cerrar la última racha
            w = x > 0 if x >= 0 else not prev
            if x > 0:
                work += 1
            if w == prev:
                run += 1
                continue
            if prev:
                penalties["working_streaks"] += max(0, min_c - run) + max(0, run - max_c)
            else:
                penalties["free_streaks"] += max(0, min_f - run) + max(0, run - max_f)
            prev, run = w, 1

        penalties["assignments"] += max(0, min_a - work) + max(0, work - max_a)

        if comp or same:
            for sat, sun in met._weekends:
                a, b = row[sat], row[sun]
                if comp and (a == 0) != (b == 0):
                    penalties["complete_weekends"] += 1
                if same and a and b and a != b:
                    penalties["same_shift_weekends"] += 1

        for pat, length, first in pats:
            for start in range(met._D - length + 1):
                if row[start] == first and row[start:start + length] == pat:
                    penalties["unwanted_patterns"] += 1

        penalties["days_off"] += sum(1 for d in doff if row[d])
        penalties["shift_off"] += sum(1 for d, s in soff if row[d] == s)

    penalties["demand"] = sum(
        abs(cnt[s][d] - met._dem[s][d])
        for s in range(1, met._S + 1)
        for d in range(met._D)
    )

    coverage_ok = all(
        cnt[s][d] >= 1
        for s in range(1, met._S + 1)
        for d in range(met._D)
    )
    is_valid = skills_ok and coverage_ok
    total_cost = sum(penalties.values())

    print(f"Instancia:       {instance}")
    print(f"Tiempo total:    {total_time:.3f} s / {deadline} s")
    print(f"Motivo parada:   {met.termination_reason}")
    print(f"Factible:        {is_valid}")
    print(f"Dimensiones:     {len(best_schedule)} enfermeros x {len(best_schedule[0])} días")
    print(f"Penalización:    {total_cost}")
    print(f"Desglose:        {penalties}")


if __name__ == "__main__":
    run_metaheuristic()