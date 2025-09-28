import time
import copy
import json
import sys
from collections import deque, defaultdict

# --- utilidade de ordem ---
ORDER = {"H1": 1, "H2": 2, "H3": 3}

def constraint_pair(Xi, val_i, Xj, val_j, params):
    # Usado para AC-3: verifica se (Xi=val_i, Xj=val_j) é consistente
    return True

def is_consistent(assignment, params, domains):
    delta = params.get("Delta", 0)
    cap_max = params.get("CapMax", 3)
    enforce_c4 = params.get("enforce_C4", False)
    enforce_c6 = params.get("enforce_C6", False)
    enforce_c7 = params.get("enforce_C7", False)

    # horarios já atribuídos (V1,V2,V3)
    schedules = {k: v for k, v in assignment.items() if k in ("V1", "V2", "V3")}
    # frotas já atribuídas (V4,V5,V6)
    fleets_assigned = {k: v for k, v in assignment.items() if k in ("V4", "V5", "V6")}

    # ---- C1: |V1 - V2| >= Delta  (aplica só quando V1 e V2 atribuídos) ----
    if "V1" in assignment and "V2" in assignment:
        if abs(ORDER[assignment["V1"]] - ORDER[assignment["V2"]]) < delta:
            return False

    # ---- C2 / C8: no max de partidas simultaneas por horario (checa so atribuídos) ----
    for hk in ("H1", "H2", "H3"):
        cnt = sum(1 for v in ("V1", "V2", "V3") if assignment.get(v) == hk)
        if cnt > cap_max:
            return False

    # ---- C3: soma frotas V4+V5+V6 <= 3 (usa min possivel para não atribuídos) ----
    sum_assigned = sum(assignment.get(v, 0) for v in ("V4", "V5", "V6") if v in assignment)
    min_unassigned = 0
    for v in ("V4", "V5", "V6"):
        if v not in assignment:
            dom = domains.get(v)
            if not dom:
                return False
            try:
                min_val = min(dom)
            except Exception:
                min_val = 1
            min_unassigned += min_val
    if sum_assigned + min_unassigned > 3:
        return False

    # ---- C4: L1 deve partir antes de L2 (opcional: regra de pico) ----
    if enforce_c4:
        if "V1" in assignment and "V2" in assignment:
            if ORDER[assignment["V1"]] >= ORDER[assignment["V2"]]:
                return False

    # ---- C5: L3 não pode partir em H1 ----
    if "V3" in assignment and assignment["V3"] == "H1":
        return False

    # ---- C6: Se V2 == H3 então V5 == 2 ----
    if enforce_c6:
        if "V2" in assignment and assignment["V2"] == "H3":
            if "V5" in assignment:
                if assignment["V5"] != 2:
                    return False
            else:
                dom_v5 = domains.get("V5", [])
                if 2 not in dom_v5:
                    return False
    else:
        if "V2" in assignment and assignment["V2"] == "H3" and "V5" in assignment:
            if assignment["V5"] != 2:
                return False

    # ---- C7: Se V1 == H1 então V4 == 2 ----
    if enforce_c7:
        if "V1" in assignment and assignment["V1"] == "H1":
            if "V4" in assignment:
                if assignment["V4"] != 2:
                    return False
            else:
                dom_v4 = domains.get("V4", [])
                if 2 not in dom_v4:
                    return False
    else:
        if "V1" in assignment and assignment["V1"] == "H1" and "V4" in assignment:
            if assignment["V4"] != 2:
                return False

    return True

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
        # solução completa: valida de forma final
        if is_consistent(assignment, params, domains):
            return dict(assignment)
        else:
            backtracks += 1
            return None

    var = select_var(domains, assignment)
    for val in order_values(var, domains, params):
        assignment[var] = val
        if is_consistent(assignment, params, domains):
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

def print_solution(solution):
    if not solution or solution == "FAIL":
        print("Nenhuma solução encontrada.")
        return
    
    print("=== SOLUÇÃO ENCONTRADA ===")
    for var in sorted(solution.keys()):
        val = solution[var]
        if var in ("V1", "V2", "V3"):
            print(f"Linha {var[-1]} → {val}")
        elif var in ("V4", "V5", "V6"):
            print(f"Frota {var[-1]} → {val}")
        else:
            print(f"{var} → {val}")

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

    print_solution(solution if solution else "FAIL")
    print("time_ms:", (end - start) * 1000,
          "nodes:", nodes, "backtracks:", backtracks)
