import time
import copy
import json
import sys
from collections import deque, defaultdict

# --- utilidade de ordem ---
ORDER = {"H1": 1, "H2": 2, "H3": 3}

# --- constraints como funções (binárias, se necessario) ---
def constraint_pair(Xi, val_i, Xj, val_j, params):
    return True

# --- consistência total (verifica C1, C2, e outros) ---
def is_consistent(assignment, params):
    # C1: diferença máxima de horários <= Δ
    delta = params.get("Delta", 0)
    horarios = {k: v for k, v in assignment.items() if k in ["V1", "V2", "V3"]}
    if len(horarios) > 1:
        hs = [ORDER[v] for v in horarios.values()]
        if max(hs) - min(hs) > delta:
            return False

    # C2: capacidade máxima por horário
    cap_max = params.get("CapMax", 3)  # 3 linhas no mesmo horário
    count_por_horario = {}
    for var, val in horarios.items():
        count_por_horario[val] = count_por_horario.get(val, 0) + 1
        if count_por_horario[val] > cap_max:
            return False

    return True

# --- helpers para neighbors ---
neighbors = defaultdict(set)

# --- AC-3 ---
def revise(domains, Xi, Xj, params):
    revised = False
    for a in domains[Xi][:]:
        supported = False
        for b in domains[Xj]:
            if constraint_pair(Xi, a, Xj, b, params):
                supported = True
                break
        if not supported:
            domains[Xi].remove(a)
            revised = True
    return revised

def AC3(domains, params):
    queue = deque()
    for Xi in domains:
        for Xj in neighbors[Xi]:
            queue.append((Xi, Xj))
    while queue:
        Xi, Xj = queue.popleft()
        if revise(domains, Xi, Xj, params):
            if len(domains[Xi]) == 0:
                return False
            for Xk in neighbors[Xi]:
                if Xk != Xj:
                    queue.append((Xk, Xi))
    return True

# --- heurísticas ---
def select_var(domains, assignment):
    unassigned = [v for v in domains if v not in assignment]
    unassigned.sort(key=lambda v: (len(domains[v]), -len(neighbors[v])))
    return unassigned[0]

def order_values(var, domains, params):
    def impact(val):
        cnt = 0
        for nb in neighbors[var]:
            for val_nb in domains[nb]:
                if not constraint_pair(var, val, nb, val_nb, params):
                    cnt += 1
        return cnt
    return sorted(domains[var], key=impact)

# --- backtracking search ---
nodes = 0
backtracks = 0
def backtrack(assignment, domains, params, ac3_after_assign=False):
    global nodes, backtracks
    nodes += 1
    if len(assignment) == len(domains):
        return assignment
    var = select_var(domains, assignment)
    for val in order_values(var, domains, params):
        assignment[var] = val
        if is_consistent(assignment, params):
            saved_domains = copy.deepcopy(domains)
            domains[var] = [val]
            ok = True
            if ac3_after_assign:
                ok = AC3(domains, params)
            if ok:
                result = backtrack(assignment, domains, params, ac3_after_assign)
                if result is not None:
                    return result
            domains = saved_domains
        del assignment[var]
    backtracks += 1
    return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python3 solver.py instancia.json [--no-ac3]")
        sys.exit(1)

    with open(sys.argv[1], "r") as f:
        data = json.load(f)

    domains = data["domains"]
    params = data.get("parameters", {})
    force = data.get("force", {})

    assignment = {}
    for var, val in force.items():
        assignment[var] = val
        domains[var] = [val]

    use_ac3 = True
    if len(sys.argv) > 2 and sys.argv[2] == "--no-ac3":
        use_ac3 = False

    start = time.time()
    domains_copy = copy.deepcopy(domains)

    ok = True
    if use_ac3:
        ok = AC3(domains_copy, params)

    solution = None
    if ok:
        solution = backtrack(assignment, domains_copy, params, ac3_after_assign=use_ac3)
    end = time.time()

    print("solution:", solution if solution else "FAIL")
    print("time_ms:", (end - start) * 1000,
          "nodes:", nodes, "backtracks:", backtracks)
