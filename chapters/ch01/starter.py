from fractions import Fraction

def allocate(minimum_cash):
    feasible = []
    for bonds in range(101):
        cash = 100 - bonds
        duration = Fraction(4 * bonds, 100)
        if cash >= minimum_cash and duration <= 2:
            yield_percent = Fraction(2 * cash + 5 * bonds, 100)
            feasible.append((yield_percent, cash, bonds))
    return max(feasible)

first, tighter = allocate(30), allocate(60)
assert first == (Fraction(7, 2), 50, 50)
assert tighter == (Fraction(16, 5), 60, 40)
print(f"Cash/bonds {first[1:]}, yield {float(first[0]):.1f}%; tighter floor {tighter[1:]}, yield {float(tighter[0]):.1f}%")
