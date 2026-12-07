"""Exercise the revision B netlist with ideal 74LS device functions (stdlib only).

The reference behaviour (world_step and the rendering rule) is copied unchanged from
revision A's verify.py. Only the state encoding differs: paddle tops are stored as
15 - top, the cadence bits come from the master divider, and SOLO is sampled active-low.
"""
from functools import reduce
from itertools import product
from operator import and_, or_

from design import *

def AND(seq):
    return reduce(and_, seq)
def OR(seq):
    return reduce(or_, seq)

# External inputs and their idle levels (None = logic one of the batch).
REV_B_INPUTS = {"MASTER": 0, "RESET_INVERTED": 0, "BTN_L_UP": 0, "BTN_L_DN": 0,
                "BTN_R_UP": 0, "BTN_R_DN": 0, "SW_SOLO": None}

class Model:
    def __init__(self, circuit, inputs=REV_B_INPUTS):
        self.c = circuit
        self.inputs = inputs
        self.regs = []
        self.seeds = {}
        self.zero = {}
        pending = []
        drivers = {V, G, *inputs}
        for pg in circuit.pages.values():
            for u in pg:
                k = u.op
                if not k or k in {"PSU","SCHMITT","7SEG"}:
                    continue
                pn = {n: u.package.pins[n] for n in u.pins}
                key = u.package.ref, u.number
                if k in {"COUNT","DFF","SYNC"}:
                    if k == "COUNT":
                        q = CT_Q
                        ck = 2
                    elif k == "DFF":
                        _,ck,_,_,qn,qbar = u.pins
                        q = (qn,)
                    else:
                        q = LS174_Q
                        ck = 9
                    regq = tuple(pn[n] or f"_{key[0]}_{n}" for n in q)
                    self.regs.append((key,u,pn,ck,regq))
                    for i,net in enumerate(regq):
                        self.seeds[net] = key,i
                    drivers.update(regq)
                    self.zero[key] = (0,)*len(q)
                    if k=="COUNT" and pn[15] is not None:
                        typ = u.package.kind
                        ins = (*regq,pn[10],*([pn[1]] if typ=="LS169B" else []))
                        pending.append(("CARRY_"+typ,ins,(pn[15],)))
                    if k=="DFF" and pn[qbar] is not None:
                        pending.append(("INV",regq,(pn[qbar],)))
                    continue
                if k=="CMP":
                    ins = tuple(pn[n] for n in (*CMP_A,*CMP_B,2,3,4))
                    outs = tuple(pn[n] for n in (5,6,7))
                elif k=="ADD":
                    ins = tuple(pn[n] for n in (*ADD_A,*ADD_B,7))
                    outs = tuple(pn[n] for n in (*ADD_Q,9))
                elif k=="MUX":
                    # Each 74LS157 channel is independent; evaluate them separately.
                    for a,b,y in ((2,3,4),(5,6,7),(11,10,9),(14,13,12)):
                        if pn[y] is not None:
                            pending.append(("MUX",(pn[1],pn[15],pn[a],pn[b]),(pn[y],)))
                    continue
                elif k=="DEC":
                    ins = tuple(pn[n] for n in (15,14,13,12))
                    outs = tuple(pn[n] for n in DEC_Q)
                else:
                    ins = tuple(pn[n] for n in u.pins[:-1])
                    outs = (pn[u.pins[-1]],)
                if any(outs):
                    pending.append((k,ins,outs))
        self.logic = []
        while pending:
            ready, later = [], []
            for op, ins, outs in pending:
                (ready if all(i in drivers for i in ins) else later).append((op,ins,outs))
            if not ready:
                raise AssertionError(later)
            for op, ins, outs in ready:
                self.logic.append((op,ins,outs))
                drivers.update(o for o in outs if o)
            pending = later

    def state_from(self, nets):
        state = {k:list(q) for k,q in self.zero.items()}
        for k,val in nets.items():
            reg,i = self.seeds[k]
            state[reg][i] = val
        return {k:tuple(q) for k,q in state.items()}

    def eval(self, state, extern=None, one=1):
        vals = {n: (one if d is None else d) for n,d in self.inputs.items()}
        vals.update({V:one, G:0, **(extern or {})})
        for key,_,_,_,qnet in self.regs:
            vals.update(zip(qnet,state[key]))
        for op,ins,outs in self.logic:
            i = [vals[n] for n in ins]
            if op in {"INV","OCINV"}: result = (one ^ i[0],)
            elif op == "AND": result = (AND(i),)
            elif op == "NAND": result = (one ^ AND(i),)
            elif op == "OR": result = (OR(i),)
            elif op == "NOR": result = (one ^ OR(i),)
            elif op == "XOR": result = (i[0]^i[1],)
            elif op == "CARRY_LS161A": result = (AND(i),)
            elif op == "CARRY_LS169B":
                result = (i[4] | (one ^ AND([bit ^ (one ^ i[5]) for bit in i[:4]])),)
            elif op == "ADD":
                carry = i[8]
                sm = []
                for a,b in zip(i[:4],i[4:8]):
                    sm.append(a ^ b ^ carry)
                    carry = (a & b) | ((a ^ b) & carry)
                result = (*sm,carry)
            elif op == "CMP":
                less, eq, greater = i[8:]
                for a,b in zip(i[:4],i[4:8]):
                    same = one ^ (a ^ b)
                    less = ((one ^ a) & b) | (same & less)
                    greater = (a & (one ^ b)) | (same & greater)
                    eq &= same
                result = (greater,eq,less)
            elif op == "MUX":
                result = tuple((one ^ i[1]) & (((one ^ i[0]) & a) | (i[0] & b))
                               for a,b in zip(i[2::2],i[3::2]))
            elif op == "DEC":
                result = tuple(one ^ AND([q if n & (1 << j) else one ^ q for j,q in enumerate(i)])
                               for n in range(10))
            else:
                raise AssertionError(op)
            vals.update((n,v) for n,v in zip(outs,result) if n)
        return vals

    def next(self, reg, q, v, one, clocked=True):
        key,u,pins,_,_ = reg
        d = lambda n: v[pins[n]]
        if u.op=="DFF":
            p,cl,pre,clr,_,_ = u.pins
            assert not (((one ^ d(pre)) & (one ^ d(clr))))
            return (((d(p) if clocked else q[0]) & d(clr)) | (one ^ d(pre)),)
        if u.op=="SYNC":
            return tuple((d(n) if clocked else old) & d(1) for n,old in zip(LS174_D,q))
        if u.op=="COUNT":
            down = 0 if u.package.kind=="LS161A" else one ^ d(1)
            enable = (d(7)&d(10)) if u.package.kind=="LS161A" else one ^ (d(7)|d(10))
            load = d(9)
            clear_n = d(1) if u.package.kind=="LS161A" else one
            if not clocked:
                return tuple(bit & clear_n for bit in q)
            new = []
            carry = enable
            for pin,bit in zip(CT_DATA,q):
                new.append(((load & (bit ^ carry)) | ((one ^ load) & d(pin))) & clear_n)
                carry &= bit ^ down
            return tuple(new)
        raise AssertionError(u.op)

    def clocked(self,state,v,name,one):
        return {reg[0]:self.next(reg,state[reg[0]],v,one) if reg[2][reg[3]]==name else state[reg[0]]
                for reg in self.regs}

    def transition(self,state,previous,extern):
        v = self.eval(state,extern)
        while True:
            after = {}
            for reg in self.regs:
                key,_,pins,clk,_=reg
                edge = v[pins[clk]] and not previous.get(pins[clk],0)
                after[key] = self.next(reg,state[key],v,1,edge)
            if after==state:
                return state,v
            previous = v
            state = after
            v = self.eval(state,extern)

def pack(values):
    return int.from_bytes(bytes(values),"little")

def num(nets,bitspec,shift):
    positions = bits(*bitspec)
    return sum(((nets[n]>>shift)&1) << i for i,n in enumerate(positions))

def world_step(a):
    """Reference game step, unchanged from revision A."""
    x,y,dx,dy,l,r,ls,rs,phase,ia,solo,lu,ld,ru,rd = a
    if max(ls,rs)==9:
        return x,y,dx,dy,l,r,ls,rs
    if solo:
        track=(not phase) and ia and dx and x>=8
        ru,rd=track and y<r,track and y>r+3
    def paddle(p,u,d):
        return min(12,max(0,p+int(d)-int(u)))
    lp,rp=paddle(l,lu,ld),paddle(r,ru,rd)
    if not phase:
        return x,y,dx,dy,lp,rp,ls,rs
    edge = ((x==1 and not dx) or (x==22 and dx))
    if edge:
        top = r if dx else l
        if not top <= y <= top+3:
            return 11,7,dx,dy,lp,rp,ls+dx,rs+(not dx)
        dx = 1-dx
        if y==top: dy=0
        if y==top+3: dy=1
    if y==0: dy=1
    if y==15: dy=0
    return x+2*dx-1,y+2*dy-1,dx,dy,lp,rp,ls,rs

# How each world_step field is stored in revision B: (net stem, width, encode).
FIELDS = (("BX",5,int), ("BY",4,int), ("DX",0,int), ("DY",0,int),
          ("LPN",4,lambda t: 15 - t), ("RPN",4,lambda t: 15 - t),
          ("LS",4,int), ("RS",4,int), ("PHYS_PHASE",0,int), ("AI_DIV_N",0,lambda a: 1 - a),
          ("SOLO_N",0,lambda s: 1 - s), ("L_UP",0,int), ("L_DN",0,int), ("R_UP",0,int),
          ("R_DN",0,int))

def nets_of(stem, width):
    return bits(stem, width) if width else (stem,)

def batch_game(model, cases=None):
    if cases is None:
        cases = []
        # Every ball cell, both directions on each axis and every relevant paddle height.
        for x,y,dx,dy,p in product(range(1,23),range(16),range(2),range(2),range(13)):
            other = (x + y + p) % 13
            l,r=(other,p) if dx else (p,other)
            cases.append((x,y,dx,dy,l,r,8,8,1,0,0,0,0,0,0))
        # Both phase speeds, top/bottom limits, AI comparisons, opposing buttons, finish lockout.
        for x,y,phase,ia,p,up,down,mode in product((7,8,16,22),(0,3,7,12,15),range(2),range(2),
                                                   range(13),range(2),range(2),range(3)):
            cases.append((x,y,1,1,p,p,8 if mode!=2 else 9,3,phase,ia,int(mode==1),up,down,up,down))
    n = len(cases)
    one = pack([1]*n)
    saved = {"RUN":one}
    for i,(stem,width,enc) in enumerate(FIELDS):
        for j,q in enumerate(nets_of(stem,width)):
            saved[q] = pack((enc(case[i])>>j)&1 for case in cases)
    start = model.state_from(saved)
    v0 = model.eval(start,one=one)
    new = model.clocked(start,v0,"GAME_CLK",one)
    v1 = model.eval(new,one=one)
    want = list(map(world_step,cases))
    for i,(stem,width,enc) in enumerate(FIELDS[:8]):
        for j,q in enumerate(nets_of(stem,width)):
            expect = pack((enc(w[i])>>j)&1 for w in want)
            if v1[q] != expect:
                diff = v1[q] ^ expect
                ix = (diff.bit_length()-1)//8
                raise AssertionError((q,cases[ix],want[ix],bool(v1[q] & (1<<(8*ix)))))
    print(f"Game: {n:,} independent next-state cases passed")

def scan_pixels(model, cases=None):
    if cases is None:
        cases = list(product(range(16),range(1,23),(0,6,15),(0,6,12),(0,6,12),range(2)))
    one = pack([1]*len(cases))
    setup = {"RUN":one}
    for col,name,size,enc in ((0,"ROW_ADDR",4,int),(1,"BX",5,int),(2,"BY",4,int),
                              (3,"LPN",4,lambda t: 15-t),(4,"RPN",4,lambda t: 15-t),
                              (5,"SHOW",0,int)):
        for i,net in enumerate(nets_of(name,size)):
            setup[net] = pack((enc(a[col])>>i)&1 for a in cases)
    v = model.eval(model.state_from(setup),one=one)
    for j in range(16):
        assert v[f"ROW_SELECT_N{j}"] == pack(int(not (row==j and show))
                                           for row,x,y,l,r,show in cases)
    for j in range(24):
        assert v[f"COL_SINK{j}"] == pack(int(not ((j==x and y==row) or
                                           (j==0 and l<=row<=l+3) or (j==23 and r<=row<=r+3)))
                                        for row,x,y,l,r,show in cases)
    print(f"Rendering: {len(cases):,} row/column cases passed")

def cadence(model):
    s=model.zero.copy(); old={}
    for m in range(0,4097):
        ext = {"MASTER":0,"RESET_INVERTED":int(m==0),
               "SW_SOLO":int(m<2700),"BTN_L_UP":int(m>=2700)}
        s,old = model.transition(s,old,ext)
        ext["MASTER"]=1
        s,v = model.transition(s,old,ext)
        if not m:
            assert not v["SHOW"] and not v["GAME_CLK"] and not v["RUN"]
            assert all(v[f"ROW_SELECT_N{j}"] for j in range(16))
        else:
            run = m >= 512
            assert v["RUN"]==int(run), m
            # Rows are dark until RUN, then active in phases 1 and 2 of every row slot.
            assert v["SHOW"] == int(run and m%4 in (1,2)), m
            assert num(v,("ROW_ADDR",4),0)==(m//4)%16
            assert v["GAME_CLK"]==(m>>9)&1
            assert v["PHYS_PHASE"]==(m>>10)&1 and v["AI_DIV_N"]==(m>>11)&1
            assert v["PLAY"]==int(run)
            if not run:
                assert all(v[f"ROW_SELECT_N{j}"] for j in range(16)), m
            if m==512:
                # First GAME_CLK edge after release loads every game register.
                assert (num(v,("BX",5),0),num(v,("BY",4),0),v["DX"],v["DY"])==(11,7,1,1)
                assert (num(v,("LPN",4),0),num(v,("RPN",4),0))==(9,9)
                assert (num(v,("LS",4),0),num(v,("RS",4),0))==(0,0)
            if m==1536:
                # First ball step: right and down from the centre.
                assert (num(v,("BX",5),0),num(v,("BY",4),0))==(12,8)
            if m==2700:
                assert v["SOLO_N"] and not v["L_UP"]
            if m==2701:
                # Inputs are sampled on the next rising edge of master bit 0.
                assert not v["SOLO_N"] and v["L_UP"]
            if m==3584:
                # Left paddle moved up one row; ball took its second step.
                assert num(v,("LPN",4),0)==10
                assert (num(v,("BX",5),0),num(v,("BY",4),0))==(13,9)
        old=v
    print("Timing: 4,096 master periods checked, including startup, blanking and input sampling")

if __name__=="__main__":
    c=make_circuit()
    model=Model(c)
    batch_game(model)
    scan_pixels(model)
    cadence(model)
