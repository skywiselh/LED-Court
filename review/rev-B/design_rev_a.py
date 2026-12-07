"""Pin-level definition of the through-hole LED court."""
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import count

V, G = "+5V", "GND"

@dataclass
class Package:
    ref: str
    part: str
    kind: str
    home: str
    title: str = ""
    pins: dict = field(default_factory=dict)
    units: list = field(default_factory=list)
    footprint: str = ""
    datasheet: str = ""

@dataclass
class Unit:
    package: Package
    page: str
    group: str
    number: int
    pins: tuple
    op: str = ""

PAGES = {
    "timing": ("Timing and reset", "RC clock, row phase, frame divider and reset release"),
    "controls": ("Panel controls", "Active-low switches, Schmitt conditioning and clock-domain sampling"),
    "paddles": ("Paddles and opponent", "Position registers, travel limits and single-player tracking"),
    "contact": ("Paddle contact", "Ball position relative to the paddle ends and side boundaries"),
    "ball": ("Ball motion", "Synchronous X and Y counters and direction control"),
    "score": ("Scoreboard", "Two independent digits and first-to-nine latchout"),
    "pixels": ("Column selection", "Row comparisons and open-collector pixel selection"),
    "rows": ("Row selection", "Blanking, open-collector decoders and high-side switches"),
    "matrix": ("LED matrix", "Column resistors and 5 mm LED subarrays"),
    "power": ("Power and bypass", "Regulated 5 V input and local decoupling"),
}

for tile_y in range(2):
    for tile_x in range(3):
        PAGES[f"tile{tile_y}{tile_x}"] = (
            f"LED subarray {tile_y + 1}.{tile_x + 1}",
            f"Rows {8 * tile_y}-{8 * tile_y + 7}, columns {8 * tile_x}-{8 * tile_x + 7}",
        )

GATES = {
    "04": ("INV", ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))),
    "06": ("OCINV", ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))),
    "14": ("SCHMITT", ((1, 2), (3, 4), (5, 6), (9, 8), (11, 10), (13, 12))),
    "00": ("NAND", ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))),
    "02": ("NOR", ((2, 3, 1), (5, 6, 4), (8, 9, 10), (11, 12, 13))),
    "08": ("AND", ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))),
    "10": ("NAND", ((1, 2, 13, 12), (3, 4, 5, 6), (9, 10, 11, 8))),
    "20": ("NAND", ((1, 2, 4, 5, 6), (9, 10, 12, 13, 8))),
    "32": ("OR", ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))),
    "86A": ("XOR", ((1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11))),
}
DFF_PINS = ((2, 3, 4, 1, 5, 6), (12, 11, 10, 13, 9, 8))
CT_DATA = (3, 4, 5, 6)
CT_Q = (14, 13, 12, 11)
LS174_D = (3, 4, 6, 11, 13, 14)
LS174_Q = (2, 5, 7, 10, 12, 15)
CMP_A, CMP_B = (10, 12, 13, 15), (9, 11, 14, 1)
ADD_A, ADD_B, ADD_Q = (5, 3, 14, 12), (6, 2, 15, 11), (4, 1, 13, 10)
DEC_Q = (1, 2, 3, 4, 5, 6, 7, 9, 10, 11)
SINK_SEG = (13, 12, 11, 10, 9, 15, 14)
DIGIT_SEG = (7, 6, 4, 2, 1, 9, 10)

RES_FP = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
PINS_FP = "Connector_PinHeader_2.54mm:PinHeader_1x{:02d}_P2.54mm_Vertical"
film = "Capacitor_THT:C_Rect_L7.2mm_W2.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2"
disk = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm"
ec = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
tp = "TestPoint:TestPoint_THTPad_D1.5mm_Drill0.7mm"

DATA_URLS = {
    "2N3906": "https://www.onsemi.com/pdf/datasheet/2n3906-d.pdf",
    "1N5817": "https://www.vishay.com/docs/88525/1n5817.pdf",
    "WP7113SURDK": "https://www.kingbrightusa.com/images/catalog/SPEC/WP7113SURDK.pdf",
    "SA56-11SURKWA": "https://www.kingbrightusa.com/images/catalog/SPEC/SA56-11SURKWA.pdf",
}

class Circuit:
    def __init__(self):
        self.packages = []
        self.pages = defaultdict(list)
        self.counters = defaultdict(lambda: count(1))
        self.pool = defaultdict(list)
        self.negated = {}

    def add(self, prefix, part, kind, page, title="", footprint="", datasheet=""):
        ref = f"{prefix}{next(self.counters[prefix])}"
        p = Package(ref, part, kind, page, title, footprint=footprint, datasheet=datasheet)
        self.packages.append(p)
        return p

    def place(self, p, group, pins, op="", number=1, page=None):
        page = page or p.home
        assert not any(pin in p.pins for pin in pins), (p.ref, pins)
        u = Unit(p, page, group, number, tuple(pins), op)
        p.pins.update(pins)
        p.units.append(u)
        self.pages[page].append(u)
        return p

    def ic(self, num, page, group, pins=None, op="", dip=16):
        p = self.add("U", f"SN74LS{num}N", f"LS{num}", page, group,
                     f"Package_DIP:DIP-{dip}_W7.62mm",
                     f"https://www.ti.com/lit/gpn/sn74ls{num.lower()}")
        if pins is not None:
            full = {**pins, dip: V, dip // 2: G}
            assert len(full) == dip, (num, full)
            self.place(p, group, full, op=op)
        return p

    def gate(self, page, group, num, args, out):
        op, channels = GATES[num]
        assert len(args) == len(channels[0]) - 1
        # Pack by type, including scattered gates on different functional sheets.
        pool = self.pool[num]
        if not pool or pool[-1][1] == len(channels):
            pool.append([self.ic(num, page, group, dip=14), 0])
        p, i = pool[-1]
        pool[-1][1] += 1
        self.place(p, group, dict(zip(channels[i], (*args, out))), op, i + 1, page)
        return out

    def inv(self, page, group, arg, out=None):
        cached = self.negated.get(arg)
        if cached is not None and out is None:
            return cached
        out = out or arg + "_N"
        val = self.gate(page, group, "04", [arg], out)
        self.negated[arg] = val
        self.negated[val] = arg
        return val

    def ff(self, page, group, d, clk, q, qn=None, pre=V, clr=V):
        pool = self.pool["74A"]
        if not pool or pool[-1][1] == 2:
            pool.append([self.ic("74A", page, group, dip=14), 0])
        p, i = pool[-1]
        pool[-1][1] += 1
        return self.place(p, group, dict(zip(DFF_PINS[i], (d, clk, pre, clr, q, qn))),
                          "DFF", i + 1, page)

    def counter(self, page, group, typ, clk, q, data, enp, ent, load, first, cascade=None):
        assert len(q) == len(data) == 4
        pins = {1: first, 2: clk, 7: enp, 9: load, 10: ent, 15: cascade,
                **dict(zip(CT_DATA, data)), **dict(zip(CT_Q, q))}
        return self.ic(typ, page, group, pins, "COUNT")

    def comp(self, page, group, a, b, gt=None, eq=None, lt=None):
        return self.ic("85", page, group, {**dict(zip(CMP_A, a)), **dict(zip(CMP_B, b)),
                                           2:G, 3:V, 4:G, 5:gt, 6:eq, 7:lt}, "CMP")

    def adder(self, page, group, a, b, q):
        return self.ic("283", page, group, {**dict(zip(ADD_A, a)), **dict(zip(ADD_B, b)),
                                            **dict(zip(ADD_Q, q)), 7:G, 9:None}, "ADD")

    def dec(self, page, group, b, q):
        return self.ic("145", page, group, {**dict(zip((15,14,13,12), b)),
                                            **dict(zip(DEC_Q, q))}, "DEC")

    def physical(self, page, group, prefix, part, kind, pins, footprint, title=""):
        p = self.add(prefix, part, kind, page, title or group, footprint, DATA_URLS.get(part,""))
        return self.place(p, group, pins)

    def res(self, page, group, value, a, b, title=""):
        return self.physical(page, group, "R", value, "R", {1:a, 2:b}, RES_FP, title)

    def cap(self, page, group, value, a, b, footprint=disk, polar=False, title=""):
        return self.physical(page, group, "C", value, "CP" if polar else "C",
                             {1:a, 2:b}, footprint, title)

    def pnp(self, page, group, b, c, title=""):
        return self.physical(page, group, "Q", "2N3906", "PNP",
                             {1:V, 2:b, 3:c}, "Package_TO_SOT_THT:TO-92_Inline", title)

    def test(self, page, group, name):
        return self.physical(page, group, "TP", name, "TP", {1:name}, tp)

    def finish(self):
        for part, packed in self.pool.items():
            for p, used in packed:
                if part == "74A":
                    all_pins, op = DFF_PINS, "DFF"
                else:
                    op, all_pins = GATES[part]
                for k, pins in enumerate(all_pins[used:], start=used + 1):
                    if op == "DFF":
                        vals = (G, G, V, V, None, None)
                    else:
                        vals = (*([G] * (len(pins)-1)), None)
                    self.place(p, "Unused sections", dict(zip(pins, vals)), op,
                               k, "power")
                supplies = {14:V, 7:G}
                if part == "20":
                    supplies.update({3:None, 11:None})
                self.place(p, "IC supplies", supplies, "PSU",
                           len(all_pins) + 1, "power")
        for p in tuple(self.packages):
            if p.ref.startswith("U"):
                self.cap("power", "Bypass", "100 nF", V, G, title=f"Place at {p.ref}")

def bits(name, n=4):
    return tuple(f"{name}{i}" for i in range(n))

def const(val, n=4):
    return tuple(V if val & (1 << i) else G for i in range(n))

def make_circuit():
    c = Circuit()
    b = lambda x, n=4: bits(x, n)
    X, Y, RY = b("BX", 5), b("BY"), b("ROW_ADDR")
    L, R, LE, RE = map(b, ("LP", "RP", "L_END", "R_END"))
    LQ, RQ = b("LS"), b("RS")
    ROWS, K, SINK = b("ANODE", 16), b("CATHODE", 24), b("COL_SINK", 24)
    CLK, CLK_N, RAW, RUN, TICK = "MASTER", "MASTER_N", "RESET_N", "RUN", "GAME_CLK"
    ACTIVE = "PLAY"

    p, s = "timing", "RC oscillator"
    c.gate(p, s, "14", ["OSC_RC"], CLK)
    c.gate(p, s, "06", [CLK], "OSC_OC")
    c.pnp(p, s, "OSC_BASE", "OSC_CHARGE")
    c.res(p, s, "680", "OSC_OC", "OSC_BASE")
    c.res(p, s, "1k", V, "OSC_BASE")
    c.res(p, s, "330", "OSC_CHARGE", "OSC_RC")
    c.res(p, s, "680", "OSC_RC", G)
    c.cap(p, s, "56 nF", "OSC_RC", G, film, title="Clock speed set")
    c.test(p, s, CLK)

    s = "Reset filter"
    c.res(p, s, "10k", V, "RESET_RC")
    c.cap(p, s, "47 uF", "RESET_RC", G, ec, True)
    c.physical(p, s, "D", "1N5817", "D", {1:V, 2:"RESET_RC"},
               "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal", "Power-off discharge")
    c.res(p, s, "220", "RESET_SW", "RESET_RC")
    c.gate(p, s, "14", ["RESET_RC"], "RESET_INVERTED")
    c.gate(p, s, "14", ["RESET_INVERTED"], RAW)

    s = "Scan dividers"
    u0 = c.counter(p,s,"161A",CLK,(None,"PH1",RY[0],RY[1]),const(0),V,V,V,RAW,"CARRY4")
    u1 = c.counter(p,s,"161A",CLK,(RY[2],RY[3],None,None),const(0),V,"CARRY4",V,RAW,"CARRY8")
    u2 = c.counter(p,s,"161A",CLK,(None,TICK,None,None),const(0),V,"CARRY8",V,RAW)
    for title, u in zip(("Master bits 0-3", "Master bits 4-7", "Master bits 8-11"), (u0,u1,u2)):
        u.title = title
    c.test(p,s,TICK)

    s = "Blanking and reset release"
    c.ff(p,s,c.inv(p,s,"PH1"),CLK,"SHOW",clr=RAW)
    c.ff(p,s,V,TICK,"RESET_STAGE",clr=RAW)
    c.ff(p,s,"RESET_STAGE",TICK,RUN,clr=RAW)
    c.test(p,s,"SHOW")
    c.test(p,s,RUN)

    s = "Game cadence"
    c.ff(p,s,"PHYS_PHASE_N",TICK,"PHYS_PHASE","PHYS_PHASE_N",clr=RUN)
    c.ff(p,s,c.gate(p,s,"86A",["PHYS_PHASE","AI_DIV"],"AI_DIV_D"),TICK,"AI_DIV",clr=RUN)
    c.gate(p,s,"08",["AI_DIV","PHYS_PHASE_N"],"AI_PHASE")

    p, s = "controls", "Switches and filters"
    commands = ("L_UP", "L_DN", "R_UP", "R_DN", "SOLO")
    sw_nets = tuple(f"SW_{a}" for a in commands)
    c.physical(p, s, "J", "PANEL / 7-pin", "PANEL",
               dict(enumerate((*sw_nets, "RESET_SW", G), 1)), PINS_FP.format(7),
               "External switches to pin 7")
    schmitt = []
    for signal, sw in zip(commands, sw_nets):
        rc = f"RC_{signal}"
        out = f"BTN_{signal}"
        c.res(p,s,"220",sw,rc,title=signal)
        c.res(p,s,"10k",V,rc,title=signal)
        c.cap(p,s,"2.2 uF",rc,G,ec,True,title=signal)
        c.gate(p,s,"14",[rc],out)
        schmitt.append(out)

    s = "Synchronizers"
    c.inv(p,s,CLK,CLK_N)
    stages = tuple(f"SAMPLE_{a}" for a in commands) + (None,)
    for i, (inp, outputs) in enumerate(((tuple(schmitt) + (G,), stages), (stages[:-1]+(G,), (*commands,None)))):
        u = c.ic("174",p,s,{1:RAW,9:CLK_N,**dict(zip(LS174_D,inp)),**dict(zip(LS174_Q,outputs))},"SYNC")
        u.title = f"Input sampling stage {i + 1}"

    p = "paddles"
    s = "Opponent and mode"
    c.gate(p,s,"32",[X[3],X[4]],"RIGHT_HALF")
    c.gate(p,s,"10",["RIGHT_HALF","DX","AI_PHASE"],"AI_TRACK_N")
    c.inv(p,s,"AI_TRACK_N","AI_TRACK")
    c.gate(p,s,"08",["AI_TRACK","R_ABOVE"],"AI_UP")
    c.gate(p,s,"08",["AI_TRACK","R_BELOW"],"AI_DN")
    c.ic("157",p,s,{1:"SOLO",2:"R_UP",3:"AI_UP",4:"RIGHT_UP",5:"R_DN",6:"AI_DN",7:"RIGHT_DN",
                     9:None,10:G,11:G,12:None,13:G,14:G,15:G},"MUX")

    for title, yl, ye, cup, cdn in (("Left",L,LE,"L_UP","L_DN"),("Right",R,RE,"RIGHT_UP","RIGHT_DN")):
        s = title + " paddle"
        stem = title[0]
        min0, max12 = stem+"_AT_ZERO", stem+"_AT_12"
        up_n, dn_n = c.inv(p,s,cup), c.inv(p,s,cdn)
        at_zero_n = c.gate(p,s,"20",[c.inv(p,s,a) for a in yl],min0+"_N")
        at_max_n = c.gate(p,s,"00",yl[2:],max12+"_N")
        go_up_n = c.gate(p,s,"10",[cup,dn_n,at_zero_n],stem+"_UP_OK_N")
        go_dn_n = c.gate(p,s,"10",[cdn,up_n,at_max_n],stem+"_DN_OK_N")
        allow = c.gate(p,s,"00",[go_up_n,go_dn_n],stem+"_CAN_MOVE")
        enable = c.gate(p,s,"00",[ACTIVE,allow],stem+"_PAD_ENABLE_N")
        c.counter(p,s,"169B",TICK,yl,const(6),G,enable,RUN,cdn).title = stem + " paddle top"
        c.adder(p,s,yl,const(3),ye).title = stem + " paddle bottom"

    p = "contact"
    for side, yl, ye in (("L",L,LE),("R",R,RE)):
        s = ("Left" if side == "L" else "Right") + " contact"
        c.comp(p,s,Y,yl,eq=f"{side}_TOP_EQ",lt=f"{side}_ABOVE").title = "Ball vs. paddle top"
        c.comp(p,s,Y,ye,gt=f"{side}_BELOW",eq=f"{side}_BOTTOM_EQ").title = "Ball vs. paddle bottom"
        c.gate(p,s,"32",[f"{side}_ABOVE",f"{side}_BELOW"],f"{side}_MISS_Y")
    s = "Approach to end columns"
    xb0, xb1, xb2, xb3, xb4 = X
    dx_n = c.inv(p,s,"DX")
    l_x_n = c.gate(p,s,"20",[c.inv(p,s,xb) for xb in X[1:]],"LEFT_X_MASK_N")
    c.gate(p,s,"10",[c.inv(p,s,l_x_n),xb0,dx_n],"TOWARD_LEFT_N")
    c.inv(p,s,"TOWARD_LEFT_N","TOWARD_LEFT")
    r_x_n = c.gate(p,s,"20",[xb4,c.inv(p,s,xb3),xb2,xb1],"RIGHT_X_MASK_N")
    c.gate(p,s,"10",[c.inv(p,s,r_x_n),c.inv(p,s,xb0),"DX"],"TOWARD_RIGHT_N")
    c.inv(p,s,"TOWARD_RIGHT_N","TOWARD_RIGHT")
    c.gate(p,s,"00",["TOWARD_LEFT_N","TOWARD_RIGHT_N"],"AT_SIDE")

    s = "Point awards"
    for loser, toward, winner in (("L","TOWARD_LEFT","R"),("R","TOWARD_RIGHT","L")):
        g = c.gate(p,s,"10",["BALL_STEP",toward,loser+"_MISS_Y"],f"POINT_{winner}_N")
        c.inv(p,s,g,f"POINT_{winner}")
    c.gate(p,s,"00",["POINT_L_N","POINT_R_N"],"POINT")
    c.gate(p,s,"02",["POINT",c.inv(p,s,RUN)],"BALL_LOAD_N")

    p, s = "ball", "Ball update and X direction"
    c.gate(p,s,"08",[ACTIVE,"PHYS_PHASE"],"BALL_STEP")
    c.inv(p,s,"BALL_STEP","BALL_ENABLE_N")
    c.gate(p,s,"08",["BALL_STEP",c.inv(p,s,"POINT")],"BALL_TRAVEL")
    c.gate(p,s,"08",["BALL_TRAVEL","AT_SIDE"],"DX_TOGGLE")
    c.gate(p,s,"86A",["DX","AT_SIDE"],"X_UP")
    c.gate(p,s,"86A",["DX","DX_TOGGLE"],"DX_NEXT")
    c.ff(p,s,"DX_NEXT",TICK,"DX",pre=RUN)
    s = "Y direction and aim"
    for which in ("TOP","BOTTOM"):
        aims = [c.gate(p,s,"00",[toward,f"{side}_{which}_EQ"],f"{side}_AIM_{which}_N")
                for side,toward in (("L","TOWARD_LEFT"),("R","TOWARD_RIGHT"))]
        c.gate(p,s,"00",aims,f"AIM_{which}")
    c.gate(p,s,"32",["DY","AIM_BOTTOM"],"DOWN_OR_BOTTOM_HIT")
    c.gate(p,s,"08",["DOWN_OR_BOTTOM_HIT",c.inv(p,s,"AIM_TOP")],"Y_DOWN_WANTED")
    c.gate(p,s,"20",Y,"NOT_BOTTOM_WALL")
    c.gate(p,s,"20",[c.inv(p,s,y) for y in Y],"NOT_TOP_WALL")
    c.gate(p,s,"32",["Y_DOWN_WANTED",c.inv(p,s,"NOT_TOP_WALL","TOP_WALL")],"DOWN_OR_TOP_WALL")
    c.gate(p,s,"08",["DOWN_OR_TOP_WALL","NOT_BOTTOM_WALL"],"Y_DOWN")
    c.gate(p,s,"00",["BALL_TRAVEL","Y_DOWN"],"DY_MOVE_N")
    c.gate(p,s,"00",[c.inv(p,s,"BALL_TRAVEL"),"DY"],"DY_HOLD_N")
    c.gate(p,s,"00",["DY_MOVE_N","DY_HOLD_N"],"DY_NEXT")
    c.ff(p,s,"DY_NEXT",TICK,"DY",pre=RUN)

    s = "Ball registers"
    c.counter(p,s,"169B",TICK,X[:4],const(11),"BALL_ENABLE_N","BALL_ENABLE_N",
              "BALL_LOAD_N","X_UP","X_CARRY_N").title = "Ball X, low nibble"
    c.counter(p,s,"169B",TICK,(X[4],None,None,None),const(0),"BALL_ENABLE_N","X_CARRY_N",
              "BALL_LOAD_N","X_UP").title = "Ball X, high nibble"
    c.counter(p,s,"169B",TICK,Y,const(7),G,"BALL_ENABLE_N",
              "BALL_LOAD_N","Y_DOWN").title = "Ball Y"

    p = "score"
    for side, qs in (("L",LQ),("R",RQ)):
        s = ("Left" if side == "L" else "Right") + " score"
        c.counter(p,s,"161A",TICK,qs,const(0),f"POINT_{side}",V,V,RUN).title = f"{side} score count"
        segs = tuple(f"{side}_SEG_{a}" for a in "abcdefg")
        leds = tuple(f"{side}_LED_{a}" for a in "abcdefg")
        bi = f"{side}_BI_N"
        c.ic("47",p,s,{1:qs[1],2:qs[2],3:V,4:bi,5:V,6:qs[3],7:qs[0],
                       **dict(zip(SINK_SEG,segs))},"7SEG")
        c.res(p,s,"4.7k",V,bi,"BI/RBO pull-up")
        for a,inpt,outpt in zip("abcdefg",segs,leds):
            c.res(p,s,"470",inpt,outpt,a)
        c.physical(p,s,"DS","SA56-11SURKWA","DIGIT",
                   {**dict(zip(DIGIT_SEG,leds)),3:V,8:V,5:None},
                   "Court:SA56-11SURKWA",f"{side} score")
    s = "Match over"
    c.gate(p,s,"00",[LQ[0],LQ[3]],"LEFT_9_N")
    c.gate(p,s,"00",[RQ[0],RQ[3]],"RIGHT_9_N")
    c.gate(p,s,"08",["LEFT_9_N","RIGHT_9_N"],"NO_WINNER")
    c.gate(p,s,"08",[RUN,"NO_WINNER"],ACTIVE)
    c.test(p,s,ACTIVE)

    p = "pixels"
    s = "Ball row compare"
    c.comp(p,s,RY,Y,eq="BALL_ROW").title = "Scanned row equals ball Y"
    for side, yl, ye, col in (("L",L,LE,0),("R",R,RE,23)):
        s = ("Left" if side == "L" else "Right") + " paddle pixels"
        c.comp(p,s,RY,yl,lt=side+"_SCAN_ABOVE").title = "Scanned row vs. paddle top"
        c.comp(p,s,RY,ye,gt=side+"_SCAN_BELOW").title = "Scanned row vs. paddle bottom"
        c.gate(p,s,"02",[side+"_SCAN_ABOVE",side+"_SCAN_BELOW"],side+"_PADDLE_PIXEL")
        c.gate(p,s,"06",[side+"_PADDLE_PIXEL"],SINK[col])
    for k in range(3):
        s = f"Ball columns {8*k}-{8*k+7}"
        kill = c.gate(p,s,"10",["BALL_ROW",X[3] if k==1 else c.inv(p,s,X[3]),
                                X[4] if k==2 else c.inv(p,s,X[4])],f"COL_KILL{k}")
        ci = c.gate(p,s,"32",[X[2],kill],f"COL_C{k}")
        taps = list(SINK[8*k:8*k+8]) + [None,None]
        if k==0:
            taps[0] = None
        elif k==2:
            taps[7] = None
        c.dec(p,s,(*X[:2],ci,kill),taps).title = f"Open-collector columns, bank {k}"

    p = "rows"
    for k in range(2):
        s = f"Row decoder {k}"
        bank = RY[3] if k else c.inv(p,s,RY[3])
        kill = c.gate(p,s,"10",["SHOW",RUN,bank],f"ROW_KILL{k}")
        ci = c.gate(p,s,"32",[RY[2],kill],f"ROW_C{k}")
        c.dec(p,s,(*RY[:2],ci,kill),(*[f"ROW_SELECT_N{i}" for i in range(8*k,8*k+8)],None,None))
    for i in range(16):
        s = f"Row {i}"
        base = f"ROW_BASE{i}"
        c.res(p,s,"680",f"ROW_SELECT_N{i}",base)
        c.res(p,s,"1k",V,base)
        c.pnp(p,s,base,ROWS[i])
        c.res(p,s,"4.7k",ROWS[i],G)
    c.cap("rows","Row supply","47 uF",V,G,ec,True)

    p = "matrix"
    for i in range(24):
        c.res(p,"Column current limits","240",SINK[i],K[i],f"Column {i}")
    for y in range(16):
        for x in range(24):
            page = f"tile{y // 8}{x // 8}"
            c.physical(page,"5 mm LEDs","D","WP7113SURDK","LED5",
                       {1:K[x], 2:ROWS[y]}, "LED_THT:LED_D5.0mm",f"X={x}, Y={y}")

    p, s = "power", "5 V supply"
    c.physical(p,s,"J","5 V REGULATED IN","SUPPLY",{1:V,2:G},
               "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal")
    c.cap(p,s,"470 uF",V,G,"Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",True, "Input bulk capacitance")
    c.test(p,s,V)
    c.test(p,s,G)
    c.finish()
    return c

if __name__ == "__main__":
    from collections import Counter
    c = make_circuit()
    print(Counter(p.part for p in c.packages if p.ref.startswith("U")))
    for p,units in c.pages.items():
        print(p,len(units),dict(Counter(u.group for u in units)))
