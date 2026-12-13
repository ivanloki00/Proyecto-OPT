"""Genera explorador.html: el código real de milp.py y de la metaheurística con sus explicaciones.

Uso, desde la raíz del repositorio:
    python docs/defensa/explorador/build.py

Los rangos de línea se calculan buscando anclas (nombres de método) en el código,
así que basta con volver a ejecutarlo si el código cambia. Si un ancla desaparece,
el script se detiene diciendo cuál.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2]


def ranger(lines):
    def find(pat, start=0):
        for i in range(start, len(lines)):
            if pat in lines[i]:
                return i
        raise SystemExit(f"Ancla no encontrada: {pat!r}")

    def rng(start, end=None):
        a = find(start)
        b = find(end, a + 1) - 1 if end else len(lines) - 1
        while b > a and (not lines[b].strip() or lines[b].strip().startswith("# ---")):
            b -= 1
        return a + 1, b + 1
    return rng


def chapter(file, title, sub, steps):
    code = (ROOT / file).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    rng = ranger(code.split("\n"))
    out = []
    for tag, h, (s, e), paras, why, g in steps:
        a, b = rng(s, e)
        out.append({"tag": tag, "h": h, "a": a, "b": b, "p": paras, "why": why, "g": g})
    return {"file": file, "title": title, "sub": sub, "code": code, "steps": out}


milp = chapter("files/milp.py", "El modelo MILP",
  "Traduce cada regla del enunciado a ecuaciones lineales sobre una sola variable binaria y deja que SCIP encuentre el horario de menor penalización dentro de los 120 segundos.", [
  ("Interfaz", "Una clase con la forma que exige el torneo",
   ("class MILP", "# 1. Datos"),
   ["El torneo instancia la clase con <code>MILP(time_deadline, problem_path)</code> y después llama a <code>run()</code> y <code>get_best_solution()</code>. Por eso el constructor tiene exactamente esa firma.",
    "El constructor <b>solo guarda</b> la ruta, el tiempo disponible y el solver elegido. <code>absolute_deadline</code> lo usa el runner de experimentos para imponer un final común; en el torneo queda a <code>None</code>.",
    "SCIP es el solver por defecto porque es el MIP gratuito más potente de los que trae OR-Tools y respeta el límite de tiempo. CBC y HiGHS se pueden pasar como <code>solver_type</code> para compararlos en los experimentos."],
   "El enunciado prohíbe precálculos en el constructor: todo lo que cuesta tiempo debe ocurrir dentro de <code>run()</code>, que es lo que se cronometra.",
   "iface"),
  ("Lectura", "Leer la instancia, sin trucos",
   ("def read_problem_instance", "def _build_model"),
   ["Abre el JSON, comprueba que es un objeto y guarda el número de días, los turnos y las enfermeras. Además crea un índice <code>shift_by_id</code> para buscar turnos por su identificador.",
    "También prepara diccionarios y listas <b>vacíos</b> donde las etapas siguientes irán guardando las variables y los términos de cada penalización. Así, al final, el objetivo solo tiene que sumarlos.",
    "No hace ningún cálculo del modelo: leer es leer. Se llama desde <code>run()</code>, así que su tiempo cuenta dentro de los 120 s."],
   None, "json"),
  ("Construcción", "El modelo se monta por etapas",
   ("def _build_model", "def _create_decision_variables"),
   ["Crea el solver con <code>CreateSolver</code> y fija <b>un solo hilo</b>, como exige el torneo (sin paralelismo).",
    "Después ejecuta las etapas en orden: variables, restricciones duras, cada familia de penalizaciones y, por último, la función objetivo. Cada etapa es un método propio, lo que hace el código fácil de seguir y de probar por separado.",
    "<b>Entre etapa y etapa mira el reloj.</b> Si el plazo ya ha pasado, devuelve <code>None</code> y <code>run()</code> termina sin intentar resolver."],
   "En las instancias 06 y 07 construir el modelo cuesta unos 0,7 s y genera unas 65 000 restricciones. Comprobar el plazo evita que la construcción consuma un tiempo que luego no existe.",
   "build"),
  ("Variables · H0", "La única variable binaria",
   ("def _create_decision_variables", "def _add_uniqueness_constraints"),
   ["<code>x[n, d, s] = 1</code> si la enfermera <i>n</i> trabaja el turno <i>s</i> el día <i>d</i>, y 0 si no. Se guardan en un diccionario indexado por la tupla <code>(n, d, s)</code>.",
    "<b>Solo se crea si la enfermera tiene la habilidad que pide el turno.</b> Así la regla dura de cualificación no necesita ni una restricción: asignar a alguien sin la habilidad es imposible porque la variable no existe.",
    "El resto del código usa <code>self.variables.get(...)</code>: cuando devuelve <code>None</code>, esa combinación simplemente se salta."],
   "De 49 × 28 × 5 = 6 860 combinaciones posibles solo se crean 5 656. Un modelo más pequeño se construye y se resuelve antes.",
   "vars"),
  ("Dura · H1", "Como mucho un turno al día",
   ("def _add_uniqueness_constraints", "def _add_coverage_constraints"),
   ["Para cada enfermera y cada día se crea una restricción con límites 0 y 1 sobre la suma de sus variables de ese día: <code>Σ_s x[n,d,s] ≤ 1</code>.",
    "Usa la API de bajo nivel de OR-Tools (<code>solver.Constraint</code> y <code>SetCoefficient</code>), que es más rápida que construir expresiones cuando hay miles de restricciones.",
    "Cada restricción tiene un nombre como <code>H1_uniqueness_3_10</code>, lo que permite identificarla si se exporta el modelo para depurar."],
   "Gracias a H1, la suma de los turnos de un día vale 0 o 1. Esa suma se reutiliza en todas las demás reglas como «trabaja este día».",
   "h1"),
  ("Dura · H2", "Ningún turno sin cubrir",
   ("def _add_coverage_constraints", "def _add_demand_deviation_variables"),
   ["Para cada día y cada turno, la suma de las enfermeras asignadas debe ser al menos 1: <code>Σ_n x[n,d,s] ≥ 1</code>.",
    "Como solo existen variables para las enfermeras cualificadas, la suma cuenta automáticamente <b>solo a quien puede cubrir el turno</b>. No hace falta comprobar la habilidad aquí.",
    "La regla es obligatoria incluso si la demanda deseada de ese turno es 0. Lo comprueba el caso H03 de los tests: un día con demanda 0 sigue necesitando a una persona."],
   "Separar la cobertura mínima (dura) de la demanda deseada (blanda, S1) es lo que define el enunciado. Confundirlas daría un modelo infactible o demasiado laxo.",
   "h2"),
  ("Blanda · S1", "Acercarse a la demanda",
   ("def _add_demand_deviation_variables", "def _add_assignment_deviation_variables"),
   ["Por cada día y turno se crea una desviación continua <code>δ ≥ 0</code> y dos restricciones: <code>Σx − δ ≤ demanda</code> (no pasarse) y <code>−Σx − δ ≤ −demanda</code> (no quedarse corto).",
    "Reordenadas, dicen <code>δ ≥ asignadas − demanda</code> y <code>δ ≥ demanda − asignadas</code>. Como el objetivo minimiza <code>δ</code>, el solver la deja en el máximo de las dos, que es justo el valor absoluto de la diferencia.",
    "Penaliza igual quedarse corto que pasarse, igual que el evaluador (<code>_demand_penalty</code>)."],
   "<code>δ</code> es continua y no binaria: el solver no ramifica sobre ella. Como las <code>x</code> son enteras, el valor óptimo de <code>δ</code> sale entero de todas formas.",
   "s1"),
  ("Blanda · S2", "Ni muy pocos ni demasiados días",
   ("def _add_assignment_deviation_variables", "def _working_days"),
   ["Cada enfermera tiene un mínimo y un máximo de días trabajados en el horizonte. Se crea <b>una sola</b> desviación <code>α</code> por enfermera.",
    "Dos restricciones: <code>Σx + α ≥ mínimo</code> y <code>Σx − α ≤ máximo</code>. Si trabaja dentro del intervalo, <code>α = 0</code>. Si se queda corta o se pasa, <code>α</code> mide cuántos días.",
    "La suma recorre todos los días y turnos de la enfermera, es decir, cuenta los días trabajados."],
   "Antes había dos variables (déficit y exceso). Como mínimo ≤ máximo, nunca puede faltar y sobrar a la vez, así que basta con una. Es una de las compactaciones del modelo.",
   "s2"),
  ("Atajo", "«Trabaja este día» como expresión",
   ("def _working_days", "def _add_streak_penalty_variables"),
   ["Devuelve una lista con una expresión por día: <code>w[n,d] = Σ_s x[n,d,s]</code>, sumando solo los turnos para los que la enfermera está cualificada.",
    "<b>No crea variables nuevas.</b> Es una suma lineal que OR-Tools guarda como expresión y que se mete directamente en las restricciones de rachas, fines de semana y peticiones.",
    "El complemento <code>1 − w[n,d]</code> significa «libra ese día» y se usa para las rachas de descanso."],
   None, "wsum"),
  ("Blandas · S3 y S4", "Las rachas, la parte más delicada",
   ("def _add_streak_penalty_variables", "def _add_weekend_penalty_terms"),
   ["Para cada enfermera se llama a <code>_add_streak_terms</code> dos veces: una con <code>w</code> (rachas de trabajo, S3) y otra con <code>1 − w</code> (rachas de descanso, S4). <b>Es la misma función para las dos.</b>",
    "<b>Racha demasiado corta:</b> para cada longitud <i>l</i> menor que el mínimo y cada día de inicio se crea un indicador que vale 1 si esos <i>l</i> días están activos y el día anterior y el siguiente no. Es decir, un bloque de exactamente <i>l</i> días. Cuesta <i>mínimo − l</i>. En los bordes del horizonte no existe vecino, así que ese lado se omite.",
    "<b>Racha demasiado larga:</b> un indicador por cada ventana de <i>máximo + 1</i> días seguidos todos activos, con coste 1. Una racha de <i>L</i> días contiene exactamente <i>L − máximo</i> ventanas así, que es justo su exceso.",
    "Hay un caso especial para máximos negativos, que reproduce lo que hace el evaluador."],
   "La alternativa clásica usa variables de longitud de racha con big-M, que tiene una relajación débil. Los indicadores exactos son más numerosos, pero el solver los acota mejor.",
   "streak"),
  ("Blandas · S5 y S6", "Fines de semana",
   ("def _add_weekend_penalty_terms", "def _add_preference_terms"),
   ["Solo se generan para las enfermeras que tienen activada la regla. Los fines de semana son los pares (5, 6), (12, 13)…, porque el horizonte empieza en lunes. Un fin de semana cortado por el final no cuenta.",
    "<b>S5, completo:</b> <code>c ≥ w_sáb − w_dom</code> y <code>c ≥ w_dom − w_sáb</code>. Es el valor absoluto: vale 1 si trabaja exactamente uno de los dos días.",
    "<b>S6, mismo turno:</b> una variable <code>m</code> por fin de semana y, para cada turno <i>s</i>, <code>m ≥ x_sáb,s + w_dom − x_dom,s − 1</code>. El lado derecho solo vale 1 si hace <i>s</i> el sábado, trabaja el domingo y el domingo no hace <i>s</i>.",
    "Si la enfermera solo puede hacer un turno, S6 no se crea: trabajar los dos días ya implica el mismo turno."],
   "La versión anterior de S6 creaba un indicador por cada pareja de turnos distintos. La compacta usa una variable y tantas restricciones como turnos.",
   "weekend"),
  ("Blandas · S7, S8 y S9", "Patrones y peticiones",
   ("def _add_preference_terms", "@staticmethod"),
   ["<b>Patrones (S7)</b> como «L-D» o «D-E-D»: para cada posición de inicio se construye la lista de literales (<code>x</code> del turno indicado, o <code>1 − w</code> si el patrón dice OFF) y se crea un indicador AND. Las ventanas solapadas cuentan todas, como en el evaluador.",
    "Si el patrón incluye un turno que esa enfermera no puede hacer, <code>_shift_match</code> devuelve <code>None</code> y la ventana se omite: nunca podría darse.",
    "<b>Días libres pedidos (S8):</b> se suma <code>w[n,d]</code> de cada día pedido. <b>Turnos libres pedidos (S9):</b> se suma la <code>x</code> de ese turno y día. Ninguno de los dos necesita variables nuevas.",
    "Las peticiones de turno fuera del horizonte se ignoran, igual que en el evaluador."],
   None, "pattern"),
  ("Pieza común", "Un «Y» lógico con desigualdades",
   ("@staticmethod", "def _set_objective"),
   ["Recibe una lista de <i>k</i> literales binarios y crea <code>z ∈ [0, 1]</code> con dos tipos de restricción: <code>z ≥ Σ literales − k + 1</code> y <code>z ≤ literal</code> para cada uno.",
    "Si todos valen 1, la primera fuerza <code>z ≥ 1</code>. Si alguno vale 0, la segunda fuerza <code>z ≤ 0</code>. Así <code>z</code> es exactamente el «Y» lógico de todos.",
    "La usan las rachas cortas, las rachas largas y los patrones. Escribirla una vez y reutilizarla reduce los sitios donde podría haber un error."],
   "Como el objetivo minimiza, bastaría con la primera desigualdad. Las cotas superiores hacen el indicador exacto, de modo que su valor se puede leer y auditar.",
   "and"),
  ("Objetivo", "Sumar las nueve penalizaciones",
   ("def _set_objective", "def _keep_if_better"),
   ["Suma cada familia por separado: las desviaciones de S1 y S2, los indicadores de rachas multiplicados por su coste, las variables de fin de semana y los términos de patrones y peticiones.",
    "Todas pesan 1, como define el enunciado. El solver minimiza esa suma.",
    "Cada línea lleva su comentario <code># S1</code> … <code># S9</code>, que coincide uno a uno con el desglose del evaluador. Eso permite comparar el objetivo del MILP con el coste calculado a mano en los tests."],
   None, "obj"),
  ("Seguridad", "Nada sale sin pasar por el evaluador",
   ("def _keep_if_better", "def _solve"),
   ["<code>_keep_if_better</code> evalúa cada horario candidato con el evaluador común y solo lo guarda si es <b>factible y mejor</b> que el guardado.",
    "Con HiGHS, OR-Tools no devuelve las soluciones intermedias. Por eso se le pide que las escriba en un fichero temporal y <code>_recover_highs_schedules</code> las lee una a una, reconstruye el horario y lo pasa por el mismo filtro.",
    "Si el último bloque del fichero está incompleto (el solver se cortó escribiendo), se ignora."],
   "Así el MILP nunca entrega un horario que el evaluador común considere infactible, aunque el solver termine en un estado raro.",
   "keep"),
  ("Resolver", "Darle al solver el tiempo justo",
   ("def _solve", "def run"),
   ["Calcula los milisegundos que quedan hasta el plazo de resolución. Si no queda ni uno, marca <code>deadline_reached</code> y no resuelve.",
    "Con SCIP y CBC usa <code>SetTimeLimit</code> y <code>Solve()</code>.",
    "HiGHS ignora <code>SetTimeLimit</code> en esta versión de OR-Tools, así que se exporta el modelo a un <i>proto</i> con su propio límite de tiempo y se resuelve con <code>SolveWithProto</code>."],
   None, "solve"),
  ("run()", "Todo dentro de 120 segundos",
   ("def run", "def _extract_solution"),
   ["El reloj empieza al entrar en <code>run()</code>, antes de leer el archivo, porque <b>los 120 s incluyen la lectura</b>. El presupuesto es el menor entre el tiempo recibido y 120.",
    "Encadena leer, construir, resolver y extraer, y apunta lo que tarda cada fase en <code>phase_seconds</code> para los experimentos.",
    "Reserva un margen para extraer y validar la solución: el menor entre 1 s y el 5 % con SCIP y CBC, y el menor entre 3 s y el 15 % con HiGHS.",
    "El bloque <code>finally</code> se ejecuta pase lo que pase: si al terminar se ha pasado del plazo, descarta la solución."],
   "Entregar fuera de tiempo equivale a no entregar. Es preferible descartar una solución tardía a arriesgarse a que el torneo la invalide.",
   "run"),
  ("Salida", "Del modelo al formato del torneo",
   ("def _extract_solution", None),
   ["Recorre enfermeras, días y turnos y, cuando una <code>x</code> vale más de 0,5, escribe ese turno. Si ninguna vale 1, el día queda como «OFF».",
    "Se compara con 0,5 y no con 1 porque el solver devuelve números reales que pueden ser 0,9999999.",
    "<code>get_best_solution()</code> devuelve una <b>copia</b> del mejor horario: una lista por enfermera con un turno o «OFF» por día. Si no hay solución, devuelve una lista vacía."],
   None, "out"),
])

vns = chapter("metaheuristica_vns_tabu/metaheuristic.py", "La metaheurística",
  "VNS con búsqueda tabú: parte de un horario que ya cubre todos los turnos y lo mejora con cambios pequeños, sin pisar nunca un horario infactible.", [
  ("Interfaz", "Los parámetros, a la vista",
   ("class Metaheuristic", "# Interfaz de la plantilla"),
   ["El docstring resume el algoritmo completo: representación, ciclo de la VNS y los cuatro vecindarios. Conviene leerlo en voz alta en la defensa.",
    "El constructor solo guarda parámetros. El más influyente es <code>cand_size</code>, el número de cambios que se prueban en cada paso de la búsqueda tabú.",
    "<code>neighborhood_weights</code> reparte esos candidatos entre los cuatro vecindarios: 40 %, 30 %, 15 % y 15 %."],
   "Los valores por defecto son los que se usarán en el torneo, así que deben salir de los experimentos. De momento se ajustaron en instancias sintéticas.",
   "params"),
  ("Interfaz", "Leer y devolver",
   ("def read_problem_instance", "def run"),
   ["<code>read_problem_instance</code> solo carga el JSON y guarda días, turnos y enfermeras. No hace precálculos, como exige el enunciado.",
    "<code>get_best_solution</code> es <b>el único sitio</b> que traduce la representación interna (números) al formato del torneo: el identificador del turno o «OFF».",
    "Mientras el algoritmo corre, <code>best_solution</code> siempre contiene la mejor solución hasta el momento, por si el torneo la pide antes de tiempo."],
   None, "enc"),
  ("run()", "El esqueleto",
   ("def run", "# Preparación de datos"),
   ["Lee la instancia y fija el instante final, dejando un margen de seguridad: el menor entre 0,5 s y el 5 % del tiempo.",
    "Prepara los datos, crea un generador aleatorio con la semilla (para poder reproducir una ejecución), construye el horario inicial y lanza la VNS.",
    "Si ni siquiera se puede cubrir cada turno, lo anota en <code>termination_reason</code> y termina: la instancia es infactible.",
    "Al final, <code>termination_reason</code> indica si terminó por tiempo o porque llegó a coste 0."],
   None, "vrun"),
  ("Datos", "Todo en enteros",
   ("def _prepare", "# Función objetivo"),
   ["Cada turno se convierte en un número: 0 es libre y <i>i+1</i> es el turno <i>i</i>. La demanda pasa a una tabla de enteros y los fines de semana a pares de días.",
    "Para cada enfermera guarda en <code>_q</code> qué códigos puede tomar, y en <code>_params</code> sus límites, patrones (ya traducidos a números) y peticiones.",
    "También precalcula las probabilidades acumuladas de los vecindarios para elegir uno al azar con una búsqueda binaria."],
   "Comparar enteros es mucho más rápido que comparar cadenas, y en 120 s eso se traduce en miles de iteraciones más.",
   "prep"),
  ("Coste", "El coste de una fila",
   ("def _row_cost", "# Estado de la solución"),
   ["Calcula todas las penalizaciones que dependen de <b>una sola enfermera</b>: rachas de trabajo y descanso, asignaciones, fines de semana, patrones y peticiones.",
    "Recorre la fila una vez, contando rachas sobre la marcha. Un valor centinela al final cierra la última racha.",
    "La demanda (S1) se lleva aparte porque depende de todas las enfermeras a la vez."],
   "Separar el coste por filas es lo que permite la evaluación incremental: un cambio solo obliga a recalcular las filas que toca.",
   "rowcost"),
  ("Estado", "Guardar lo que no cambia",
   ("def _load", "def _evaluate"),
   ["Carga un horario y calcula tres cosas: el coste de cada fila (<code>_rc</code>), cuántas enfermeras hay en cada turno y día (<code>_cnt</code>) y el coste total.",
    "Se llama al empezar y cuando hay que volver a una solución anterior. El resto del tiempo el estado se actualiza de forma incremental."],
   None, "cnt"),
  ("La clave", "Evaluar un cambio sin aplicarlo",
   ("def _evaluate", "def _apply"),
   ["Recibe una lista de cambios <code>(enfermera, día, nuevo_turno)</code> y calcula cuánto variaría el coste <b>sin modificar</b> el horario.",
    "Primero actualiza los contadores de cobertura en una copia. <b>Si algún turno quedaría con menos de una persona, devuelve <code>None</code></b>: el cambio rompe la regla dura y se descarta.",
    "Después suma la variación de la demanda en las celdas afectadas y recalcula solo el coste de las filas que cambian.",
    "Devuelve el delta junto con lo necesario para aplicarlo después sin repetir cálculos."],
   "La búsqueda nunca visita un horario infactible, y cada evaluación cuesta una fracción de recalcular todo. Es lo que permite probar miles de cambios por segundo en Python.",
   "delta"),
  ("Estado", "Aplicar el cambio",
   ("def _apply", "# Construcción inicial"),
   ["Usa los resultados de <code>_evaluate</code> para actualizar los contadores de cobertura, sustituir las filas cambiadas y sus costes, y sumar el delta al total.",
    "No recalcula nada: todo venía hecho de la evaluación."],
   None, "apply"),
  ("Inicio", "Un primer horario que cubre todo",
   ("def _construct", "# Vecindarios"),
   ["Recorre los días uno a uno y cubre primero los turnos con <b>menos candidatas</b> (normalmente el de jefa de enfermería).",
    "Entre las candidatas elige la de menor flexibilidad, la que no pidió librar y la que menos carga lleva, en ese orden, para reservar a las más polivalentes.",
    "Si todas las candidatas de un turno ya están ocupadas, intenta <b>reubicar</b> a una para liberarla: un camino aumentante, como en un emparejamiento bipartito.",
    "Después rellena cada turno hasta la demanda deseada, respetando el máximo de asignaciones y las peticiones de libre."],
   "Un reparto voraz puede atascarse aunque exista una cobertura válida. El camino aumentante garantiza encontrarla si existe.",
   "match"),
  ("Vecindarios", "Cuatro formas de cambiar el horario",
   ("def _gen_cell", "# VNS + búsqueda tabú"),
   ["<b>cell</b> cambia el turno de una celda por otro posible. Es la única que altera cuánta gente trabaja, así que es la que mueve la demanda y las asignaciones.",
    "<b>swap_day</b>: dos enfermeras se intercambian el turno de un mismo día. La cobertura no cambia y redistribuye la carga entre personas.",
    "<b>row_swap</b>: una enfermera intercambia dos de sus días, separados como mucho <code>row_gap_max</code>. No cambia su número de asignaciones y ataca rachas y patrones.",
    "<b>block_swap</b>: dos enfermeras se intercambian varios días seguidos. Mueve rachas y fines de semana enteros de una vez."],
   "Cada vecindario ataca un tipo de penalización distinto. Todos comprueban la cualificación al generar el cambio y la cobertura al evaluarlo.",
   "moves"),
  ("Diversificar", "Agitar para salir del atasco",
   ("def _done", "def _tabu_search"),
   ["<code>_done</code> indica si hay que parar: se ha acabado el tiempo o el coste ya es 0.",
    "<code>_shake</code> aplica unos pocos cambios aleatorios válidos (<code>shake_moves</code>, 2 por defecto) para alejarse de un óptimo local.",
    "Con muchos intentos fallidos se rinde, para no quedarse atascado en una instancia muy restringida."],
   None, "shake"),
  ("Intensificar", "Búsqueda tabú",
   ("def _tabu_search", "def _vns"),
   ["En cada iteración genera <code>cand_size</code> cambios al azar, los evalúa y aplica <b>el mejor que no esté prohibido</b>, aunque empeore el coste.",
    "Tras cambiar una celda, prohíbe devolverle su valor anterior durante un número de iteraciones sorteado entre <code>tenure_min</code> y <code>tenure_max</code>. Eso impide deshacer el cambio enseguida y dar vueltas.",
    "<b>Aspiración:</b> si un cambio prohibido bate la mejor solución global, se permite igualmente.",
    "Para tras <code>ls_patience</code> iteraciones sin mejorar y devuelve la mejor solución local encontrada."],
   "En este problema hay muchísimos cambios que no alteran el coste. Sin la lista tabú, la búsqueda daría vueltas en esas mesetas.",
   "tabu"),
  ("El bucle", "VNS: agitar, mejorar, decidir",
   ("def _vns", None),
   ["Cada ciclo guarda la solución base, la agita con el vecindario <i>k</i> y la mejora con la búsqueda tabú.",
    "Si el resultado no empeora la base, se acepta. Si además la mejora, se vuelve al primer vecindario (<i>k = 0</i>). Si empeora, se deshace y se pasa al siguiente vecindario.",
    "Tras <code>restart_after</code> ciclos sin mejorar la mejor global, hace una agitación fuerte (<code>kick_moves</code> cambios) desde la mejor solución y continúa desde ahí."],
   "Cambiar de vecindario cuando uno se agota es la idea central de la VNS. El reinicio fuerte evita que la búsqueda se estanque en una región durante los 120 s.",
   "cycle"),
])

# Lectura en palabras y símbolos de cada bloque, por índice de paso.
MILP_READ = {
  3: (dict(f="x[n, d, s] ∈ {0, 1}",
           t="Hay una variable por cada combinación de <b>enfermera n</b>, <b>día d</b> y <b>turno s</b>. Vale 1 si esa enfermera hace ese turno ese día, y 0 si no.",
           ex="<code>x[3, 10, E] = 1</code> significa «la enfermera 3 hace el turno E el día 10». Si la enfermera 3 no tiene la habilidad de jefa, <code>x[3, 10, DH]</code> ni siquiera existe."),
      ["n", "d", "s", "x[n,d,s]", "∈", "Q_n"]),
  4: (dict(f="Σ_s x[n,d,s] ≤ 1     ∀ n, d",
           t="Para cada enfermera <b>n</b> y cada día <b>d</b>: si sumas sus variables de todos los turnos <b>s</b> de ese día, el resultado no puede pasar de 1.",
           ex="Enfermera 3, día 10: <code>x[3,10,E] + x[3,10,L] + x[3,10,D] + x[3,10,N] ≤ 1</code>. Puede estar a 1 una de ellas o ninguna, pero nunca dos."),
      ["Σ_s", "x[n,d,s]", "≤ / ≥", "∀"]),
  5: (dict(f="Σ_n x[n,d,s] ≥ 1     ∀ d, s",
           t="Para cada día <b>d</b> y cada turno <b>s</b>: si sumas las variables de todas las enfermeras <b>n</b> (solo existen las cualificadas), el resultado debe ser al menos 1.",
           ex="Día 10, turno N: <code>x[0,10,N] + x[1,10,N] + … + x[48,10,N] ≥ 1</code>. Al menos una enfermera hace el turno de noche ese día."),
      ["Σ_n", "x[n,d,s]", "≤ / ≥", "∀"]),
  6: (dict(f="δ[d,s] ≥ Σ_n x[n,d,s] − dem[d,s]\nδ[d,s] ≥ dem[d,s] − Σ_n x[n,d,s]",
           t="<code>Σ_n x[n,d,s]</code> es cuántas enfermeras hay en el turno <b>s</b> el día <b>d</b>. La desviación <b>δ</b> tiene que ser al menos lo que sobra y al menos lo que falta. Al minimizar, se queda justo en la diferencia.",
           ex="Se quieren 8 personas y hay 6: la primera dice δ ≥ −2 y la segunda δ ≥ 2. El solver elige δ = 2."),
      ["Σ_n", "dem[d,s]", "δ[d,s]"]),
  7: (dict(f="α[n] ≥ mín − Σ_d w[n,d]\nα[n] ≥ Σ_d w[n,d] − máx",
           t="<code>Σ_d w[n,d]</code> son los días que trabaja la enfermera <b>n</b> en todo el horizonte. <b>α</b> es al menos lo que le falta para el mínimo y al menos lo que se pasa del máximo.",
           ex="Mínimo 6, máximo 16 y trabaja 4 días: α ≥ 2 y α ≥ −12, luego α = 2."),
      ["Σ_d", "w[n,d]", "α[n]", "mín / máx"]),
  8: (dict(f="w[n,d] = Σ_s x[n,d,s]",
           t="Para la enfermera <b>n</b> y el día <b>d</b>, se suman sus variables de todos los turnos <b>s</b>. Como H1 permite como mucho un 1, el resultado es <b>1 si trabaja ese día</b> (en el turno que sea) y <b>0 si libra</b>.",
           ex="Día 10: <code>x[3,10,E] = 0</code>, <code>x[3,10,L] = 1</code>, <code>x[3,10,D] = 0</code>, <code>x[3,10,N] = 0</code>. Entonces <code>w[3,10] = 0 + 1 + 0 + 0 = 1</code>: trabaja. Y <code>1 − w[3,10] = 0</code>: no libra."),
      ["n", "d", "s", "x[n,d,s]", "Σ_s", "w[n,d]", "1 − w[n,d]"]),
  9: (dict(f="larga: z ≥ w[n,t] + … + w[n,t+máx] − máx\ncorta: z ≥ w[n,t] + … + w[n,t+l−1] + (1−w[n,t−1]) + (1−w[n,t+l]) − k + 1",
           t="<b>Larga:</b> z vale 1 si los <i>máx + 1</i> días que empiezan en <i>t</i> están todos trabajados. <b>Corta:</b> z vale 1 si se trabajan exactamente <i>l</i> días seguidos y se libra justo antes y justo después.",
           ex="Con máximo 5 y una racha de L = 7 días hay 2 ventanas de 6 días trabajados, luego 2 indicadores a 1 y coste 2 = 7 − 5."),
      ["w[n,d]", "1 − w[n,d]", "L", "l", "mín / máx", "z", "k"]),
  10: (dict(f="c ≥ w_sáb − w_dom,   c ≥ w_dom − w_sáb\nm ≥ x_sáb,s + w_dom − x_dom,s − 1",
            t="<b>c</b> es 1 si trabaja solo uno de los dos días. <b>m</b> es 1 si trabaja el turno <b>s</b> el sábado, trabaja el domingo y el domingo no es el turno <b>s</b>.",
            ex="Sábado E y domingo L, con s = E: 1 + 1 − 0 − 1 = 1, así que m ≥ 1. Sábado E y domingo E: 1 + 1 − 1 − 1 = 0, así que m puede ser 0."),
       ["c", "m", "w_sáb / w_dom", "x_sáb,s", "x_dom,s", "s"]),
  11: (dict(f="z ≥ ℓ₁ + ℓ₂ − 1     (patrón L-D desde el día t)",
            t="Para el patrón «L-D» empezando el día <i>t</i>: <b>ℓ₁</b> es <code>x[n,t,L]</code> y <b>ℓ₂</b> es <code>x[n,t+1,D]</code>. El indicador z vale 1 si se cumplen las dos.",
            ex="Si el patrón tuviera «OFF», el literal sería <code>1 − w[n,t]</code> (libra ese día)."),
       ["ℓ", "z", "x[n,d,s]", "1 − w[n,d]"]),
  12: (dict(f="z ≥ Σ ℓ − k + 1,    z ≤ ℓ  (para cada ℓ)",
            t="Con <b>k</b> literales: la suma solo llega a k si todos valen 1, y entonces z ≥ 1. Si alguno vale 0, su desigualdad <code>z ≤ ℓ</code> obliga a z = 0.",
            ex="k = 3 y literales 1, 1, 0: z ≥ 2 − 3 + 1 = 0 y z ≤ 0, luego z = 0."),
       ["z", "ℓ", "k", "Σ"]),
  13: (dict(f="min  S1 + S2 + … + S9",
            t="El solver busca el horario que hace más pequeña la suma de las nueve penalizaciones, todas con el mismo peso.", ex=None),
       []),
  17: (dict(f="x[n,d,s] > 0,5  →  turno s",
            t="Si la variable de la enfermera <b>n</b>, el día <b>d</b> y el turno <b>s</b> vale casi 1, ese día se escribe el turno <b>s</b>. Si ninguna vale 1, se escribe «OFF».", ex=None),
       ["x[n,d,s]"]),
}
VNS_READ = {
  5: (None, ["_cnt[s][d]"]),
  6: (dict(f="Δ = Δ demanda + Σ (coste nuevo de fila − coste viejo de fila)",
           t="El cambio de coste es la variación de la demanda en las celdas tocadas más la variación del coste de cada fila modificada. Si algún <code>_cnt[s][d]</code> bajaría a 0, no hay Δ: el cambio se descarta.",
           ex="Δ = −2 significa que el coste total bajaría 2 puntos si se aplica."),
      ["Δ", "_cnt[s][d]"]),
}
for ch, table in ((milp, MILP_READ), (vns, VNS_READ)):
    for i, (read, sym) in table.items():
        ch["steps"][i]["read"] = read
        ch["steps"][i]["sym"] = sym

for ch, short, ov in ((milp, "milp.py", "overview_milp"), (vns, "metaheuristic.py", "overview_vns")):
    ch["short"], ch["ov"] = short, ov

data = json.dumps([milp, vns], ensure_ascii=False).replace("</", "<\\/")
html = (HERE / "template.html").read_text(encoding="utf-8").replace("__DATA__", data)
out = HERE / "explorador.html"
out.write_text(html, encoding="utf-8")
for ch in (milp, vns):
    print(ch["file"], [(s["tag"], s["a"], s["b"]) for s in ch["steps"]])
