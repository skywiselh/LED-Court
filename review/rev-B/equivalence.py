"""Exhaustive next-state and rendering equivalence between revision A and revision B.

Needs design_rev_a.py (revision A's design.py, unchanged) next to this file.
Game: every X 1-22, Y 0-15, DX, DY and paddle pair 0-12, for all 16 button combinations,
both modes, all four cadence states and four score situations (121,856,000 cases).
Rendering: every row, ball cell, paddle pair and SHOW level (1,903,616 cases).
"""
from itertools import product
from time import time

import design as rev_b
import design_rev_a as rev_a
from verify import Model, pack, bits

REV_A_INPUTS = {"MASTER": 0, "RESET_N": None, "BTN_L_UP": 0, "BTN_L_DN": 0,
                "BTN_R_UP": 0, "BTN_R_DN": 0, "BTN_SOLO": 0}

def planes(cases, columns):
    """columns: (index, net stem, width, encode) -> {net: packed bit plane}."""
    out = {}
    for col, stem, width, enc in columns:
        names = bits(stem, width) if width else (stem,)
        for j, net in enumerate(names):
            out[net] = pack((enc(c[col]) >> j) & 1 for c in cases)
    return out

def same(name, a, b):
    if a != b:
        diff = a ^ b
        raise AssertionError((name, (diff.bit_length() - 1) // 8))

def game(model_a, model_b):
    base = list(product(range(1, 23), range(16), range(2), range(2), range(13), range(13)))
    n = len(base)
    one = pack([1] * n)
    inv = lambda t: 15 - t
    common = planes(base, ((0, "BX", 5, int), (1, "BY", 4, int), (2, "DX", 0, int), (3, "DY", 0, int)))
    plane_a = {**common, **planes(base, ((4, "LP", 4, int), (5, "RP", 4, int)))}
    plane_b = {**common, **planes(base, ((4, "LPN", 4, inv), (5, "RPN", 4, inv)))}
    const = lambda bit: one if bit else 0
    total = 0
    for phase, ia, solo, lu, ld, ru, rd, (ls, rs) in product(
            range(2), range(2), range(2), range(2), range(2), range(2), range(2),
            ((0, 0), (8, 8), (9, 3), (3, 9))):
        scores = {**{f"LS{j}": const(ls >> j & 1) for j in range(4)},
                  **{f"RS{j}": const(rs >> j & 1) for j in range(4)}}
        buttons = {"L_UP": const(lu), "L_DN": const(ld), "R_UP": const(ru), "R_DN": const(rd)}
        sa = {**plane_a, **scores, **buttons, "RUN": one, "PHYS_PHASE": const(phase),
              "AI_DIV": const(ia), "SOLO": const(solo)}
        sb = {**plane_b, **scores, **buttons, "RUN": one, "PHYS_PHASE": const(phase),
              "AI_DIV_N": const(1 - ia), "SOLO_N": const(1 - solo)}
        after = []
        for model, seeds in ((model_a, sa), (model_b, sb)):
            start = model.state_from(seeds)
            v0 = model.eval(start, one=one)
            after.append(model.eval(model.clocked(start, v0, "GAME_CLK", one), one=one))
        va, vb = after
        for net in (*bits("BX", 5), *bits("BY", 4), "DX", "DY", *bits("LS", 4), *bits("RS", 4)):
            same(net, va[net], vb[net])
        for j in range(4):
            same(f"LP{j}", va[f"LP{j}"], one ^ vb[f"LPN{j}"])
            same(f"RP{j}", va[f"RP{j}"], one ^ vb[f"RPN{j}"])
        total += n
    print(f"Game equivalence: {total:,} next-state cases identical")

def rendering(model_a, model_b):
    cases = list(product(range(16), range(1, 23), range(16), range(13), range(13), range(2)))
    one = pack([1] * len(cases))
    inv = lambda t: 15 - t
    common = planes(cases, ((0, "ROW_ADDR", 4, int), (1, "BX", 5, int), (2, "BY", 4, int),
                            (5, "SHOW", 0, int)))
    sa = {**common, **planes(cases, ((3, "LP", 4, int), (4, "RP", 4, int))), "RUN": one}
    sb = {**common, **planes(cases, ((3, "LPN", 4, inv), (4, "RPN", 4, inv))), "RUN": one}
    va = model_a.eval(model_a.state_from(sa), one=one)
    vb = model_b.eval(model_b.state_from(sb), one=one)
    for j in range(24):
        same(f"COL_SINK{j}", va[f"COL_SINK{j}"], vb[f"COL_SINK{j}"])
    for j in range(16):
        same(f"ROW_SELECT_N{j}", va[f"ROW_SELECT_N{j}"], vb[f"ROW_SELECT_N{j}"])
    print(f"Rendering equivalence: {len(cases):,} row/column cases identical")

if __name__ == "__main__":
    t = time()
    model_a = Model(rev_a.make_circuit(), REV_A_INPUTS)
    model_b = Model(rev_b.make_circuit())
    rendering(model_a, model_b)
    game(model_a, model_b)
    print(f"({time() - t:.0f} s)")
