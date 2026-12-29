#!/usr/bin/env python3
"""Independent, standard-library audit of Green CP tables and figure data.
Run --check for numerical tests. Put Green_CP.tex beside this script to also
verify the four result tables. The manuscript is required only for --sync.
Use --export DIR for CSVs or --sync to refresh the numerical rows in the TeX.
The named AC efficiencies come from Reick et al. (2021), Table 8.
All other numerical scenarios are assumptions. No safety claims are tested.
"""
import argparse
import csv
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from math import floor, isclose

ROOT = Path(__file__).resolve().parent
PAPER = ROOT / 'Green_CP.tex'
F, speed, gb, gg = 40, 40, 250, 350
q = D('0.05')
# Battery watts, dynamic grid watts, decimal kB, frequency in Hz, edge flag.
modes = {'O': (0,0,0,0,0), 'B': (4,0,2,5,0), 'S': (30,0,60,10,0),
         'D': (70,0,250,10,0), 'E': (22,22,250,10,1), 'U': (12,14,60,10,1)}
policies = {'No CP':'OOO','Always dense V2V':'DDD','Always sparse V2V':'SSS',
            'Always dense MEC':'EEE','Adaptive V2V':'BSD','Adaptive hybrid':'BSE'}
def fmt(x, digits=3):
    return str(D(str(x)).quantize(D(1).scaleb(-digits), rounding=ROUND_HALF_UP))

def evaluate(code, n=4, dedicated=0, cruise=D('.7'), blind=q):
    weights = (cruise, 1-cruise-blind, blind)
    if min(weights)<0 or n<1 or dedicated<0:
        raise ValueError('Check time shares and session counts')
    b=g=r=D(0)
    for p,mode in zip(weights,code):
        v,w,size,hz,edge=modes[mode]
        b+=p*v
        g+=p*(w+(D(F)/n if edge and not dedicated else 0))
        r+=p*8*hz*((2+edge)*size+10*edge)/1000
    if dedicated and any(modes[k][-1] for k in code):
        g+=D(F)/dedicated
    return b,g,r

def burdens(code,eta='1',emb='0',dedicated=0):
    b,g,r = evaluate(code,dedicated=dedicated)
    h=D(eta)
    wall=(b/h+g)/speed
    carbon=(gb*b/h+gg*g)/(1000*speed)+D(emb)
    return wall,carbon,h*wall,1000*h*carbon/gb

def link(edge,size,pc=100,ul=120,dl=30):
    # Synchronized, distinct 10 Hz streams per radio domain.
    loads=[(size*3*.08,ul),(.8,dl)] if edge else [(size*2*.08,pc)]
    serial=100*sum(rate/cap for rate,cap in loads)
    limit=floor(min(cap/rate for rate,cap in loads))
    return limit,min(limit,floor(70/serial)),30+serial,30+2*serial

def occupancy(m):
    if m<=0 or m%4:
        raise ValueError('Subscriber count must be a positive multiple of four')
    a=4*(1-(1-q)**(m//4))/m
    base=D('13.8')-26*a
    return 100*(1-a/q),base+F*(1-(1-q)**m)/m,base+D(F)/m

def rows():
    out = {'policy':[], 'threshold':[], 'radio':[], 'occupancy':[]}
    for name,code in policies.items():
        b,g,r=evaluate(code)
        wall,c,_,_=burdens(code)
        out['policy'].append([name,fmt(b,1),fmt(g,1),fmt(r),fmt(wall),fmt(c,5)])
    for name,code,d in [('Adaptive V2V','BSD',0),('Hybrid, active','BSE',0),
                        ('Hybrid, dedicated','BSE',4)]:
        for h,e in [('1','0'),('0.8721','0'),('0.7958','0'),('0.8721','0.010')]:
            w,c,t,u=burdens(code,h,e,d)
            out['threshold'].append([name,h,e,fmt(w,4),fmt(t,4),fmt(u,4)])
    for name,edge,payload,cap in [('PC5 dense',0,250,100),('PC5 dense',0,250,80),
            ('Uu dense',1,250,120),('Uu dense',1,250,80),
            ('PC5 sparse',0,60,100),('Uu sparse',1,60,120)]:
        k,j,t,u=link(edge,payload,pc=cap,ul=cap)
        out['radio'].append([name,str(cap),str(k),str(j),fmt(t,1),fmt(u,1)])
    for m in [8,20,40,80,160]:
        loss,u,d=occupancy(m)
        out['occupancy'].append([str(m),fmt(m*q,1),fmt(loss,1),fmt(u),fmt(d)])
    return out

headers={'policy':'policy,battery_W,grid_W,Mbit_s,wall_Wh_km,gCO2e_km',
         'threshold':'policy,eta,embodied_g_km,wall_Wh_km,T_E_Wh_km,T_C_Wh_km',
         'radio':'mode,PC5_or_UL_Mbit_s,capacity_limit,joint_limit,L1_ms,L2_ms',
         'occupancy':'subscribers,mean_requests,overflow_pct,active_W,dedicated_W'}

def more():
    yield 'placement',['sessions','fixed_W','delta_W'],[
        [n,f,fmt(q*(D(f)/n-26),4)] for n in (1,2,4,8) for f in range(0,121,5)]
    yield 'carbon',['eta','grid_g_kWh','delta_g_km'],[
        [h,y,fmt(q*(32*y-48*gb/D(h))/(1000*speed),7)]
        for h in ('1','0.8721','0.7958') for y in range(200,601,5)]
    yield 'context',['cruise_pct','direct_W','hybrid_W','hybrid_Mbit_s'],[
        [x,fmt(b+g+D('.8')),fmt(b+g),fmt(r)] for x in range(0,96)
        for b,g,r in [evaluate('BSE',cruise=D(x)/100)]]

def tests():
    assert evaluate('BSE')==(D('11.4'),D('1.6'),D('5.552'))
    assert evaluate('BSD')==(D('13.8'),0,D('4.512'))
    assert sum(evaluate('BSE',dedicated=4)[:2])==D('22.5')
    assert sum(evaluate('BUD',n=16)[:2])==D('13.425')
    assert burdens('BSE')[2:]==(D('.325'),D('.341'))
    assert 48*gb/32==375 and 15+39==22+22+F/4
    assert link(0,250)[:2]==(2,1) and link(1,250)[:2]==(2,1)
    assert link(0,60)[1]==7 and link(1,60)[1]==4
    assert link(1,250,ul=80)[1]==0
    # Isolated radio batches with and without common-scene reuse.
    assert fmt(30 + 1000 * (6 / 120 + .16 / 30), 1) == '85.3'
    assert 30 + 1000 * 6 / 100 == 90
    assert fmt(30 + 400 * (60/120 + .8/30), 1) == '240.7'
    assert evaluate('BUD', n=16)[2] == D('5.912')
    assert fmt(375 / .8721, 1) == '430.0'
    assert burdens('BSD')[1] - burdens('BSE')[1] == D('.001')
    assert fmt(burdens('BSE', '0.8721', '0.010')[3], 4) == '0.3687'
    assert burdens('BSE')[3] / D('.05') == D('6.82')
    assert fmt(100*(1-13/30),1) == '56.7'
    assert fmt(100*(1-5.552/9.6),1) == '42.2'
    assert fmt(100*(1-13/70),1) == '81.4'
    assert fmt(100*(1-5.552/40),1) == '86.1'
    # Independent check by enumeration of a single cell's binomial distribution.
    from math import comb
    for m in [8,20,40,80,160]:
        k=m//4
        probs=[comb(k,i)*q**i*(1-q)**(k-i) for i in range(k+1)]
        accepted=4*sum(probs[1:])/m
        loss,u,d=occupancy(m)
        assert isclose(float(accepted/q),float(1-loss/100))
        assert isclose(float(d-u),float(F*probs[0]**4/m))
    for x,w,r in [(20,26,'10.272'),(50,18.2,'7.440'),(70,13,'5.552'),(90,7.8,'3.664')]:
        b,g,rate=evaluate('BSE',cruise=D(x)/100)
        assert b+g==D(str(w)) and rate==D(r)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Test the model and compare tables if Green_CP.tex is present')
    parser.add_argument('--sync', action='store_true', help='Rewrite four marked result tables in Green_CP.tex')
    parser.add_argument('--export', type=Path, metavar='DIR', help='Write seven CSV files to DIR')
    opt=parser.parse_args()
    tables=rows()
    if opt.check or opt.sync:
        if not __debug__: raise RuntimeError('Run without -O')
        tests()
        if not PAPER.exists():
            if opt.sync:
                parser.error('--sync requires Green_CP.tex beside the script')
            print('PASS: numerical checks')
            print('SKIP: manuscript table comparison (Green_CP.tex not found)')
        else:
            tex=PAPER.read_text(encoding='utf-8')
            for key,data in tables.items():
                body=''.join(' & '.join(row)+r' \\'+'\n' for row in data)
                start,end='% BEGIN '+key+'\n','% END '+key
                if tex.count(start)!=1 or tex.count(end)!=1: raise ValueError(key)
                pre,rest=tex.split(start)
                old,post=rest.split(end)
                if old!=body and not opt.sync: raise ValueError('Mismatched rows: '+key)
                tex=pre+start+body+end+post
            if opt.sync: PAPER.write_text(tex,encoding='utf-8')
            print('PASS: numerical checks and four embedded result tables')
    for key,head,data in [(k,headers[k].split(','),v) for k,v in tables.items()]+list(more()):
        if opt.export:
            opt.export.mkdir(exist_ok=True,parents=True)
            with (opt.export/(key+'.csv')).open('w',newline='',encoding='utf-8') as fp:
                csv.writer(fp).writerows([head]+data)
        if key in tables:
            print(','.join(head))
            for row in data: print(','.join(row))
if __name__=='__main__': main()
