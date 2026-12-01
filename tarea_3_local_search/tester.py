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

    is_valid = met._validate_schedule(met.best_solution)
    total_cost, penalties = met._evaluate_schedule(met.best_solution)

    print(f"Instancia:       {instance}")
    print(f"Tiempo total:    {total_time:.3f} s / {deadline} s")
    print(f"Motivo parada:   {met.termination_reason}")
    print(f"Factible:        {is_valid}")
    print(f"Dimensiones:     {len(best_schedule)} enfermeros x {len(best_schedule[0])} días")
    print(f"Penalización:    {total_cost}")
    print(f"Desglose:        {penalties}")
    
if __name__ == "__main__":
    run_metaheuristic()
    
    