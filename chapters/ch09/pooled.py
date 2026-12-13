from itertools import product

def solve(local):
    feasible = []
    for a, b in product(range(0, 61, 10), range(0, 41, 10)):
        cash_a, cash_b = 60 - a, 40 - b
        if cash_a + cash_b < 45:
            continue
        if local and (cash_a < 25 or cash_b < 20):
            continue
        income_hundredths = 5 * a + 4 * b + 2 * (cash_a + cash_b)
        feasible.append((income_hundredths, a, b))
    return max(feasible)

pooled, local = solve(False), solve(True)
assert pooled == (350, 50, 0) and local == (330, 30, 20)
print(f"Pooled income {pooled[0]/100:.2f}, locally feasible income {local[0]/100:.2f}")
