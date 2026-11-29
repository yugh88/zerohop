"""Discrete-event simulation of one resolver team: FIFO vs size-aware priority with an SLA guard."""
import heapq, random, statistics as st
def lognorm(rng, mean, cv):
    import math
    s2=math.log(1+cv*cv); return rng.lognormvariate(math.log(mean)-s2/2, math.sqrt(s2))
def sim(policy, rho=0.85, c=5, n=60000, seed=1, pred_acc=0.9, guard_h=8.0):
    rng=random.Random(seed)
    mix=[("quick",0.55,0.5),("medium",0.30,2.0),("long",0.15,5.0)]   # (class, share, mean work h)
    ES=sum(p*m for _,p,m in mix); lam=rho*c/ES
    t=0; jobs=[]
    for i in range(n):
        t+=rng.expovariate(lam)
        k=rng.choices(range(3),[p for _,p,_ in mix])[0]
        pred=k if rng.random()<pred_acc else rng.choice([0,1,2])   # intent-based size estimate, 10% wrong
        jobs.append((t,lognorm(rng,mix[k][2],1.0),mix[pred][2],k))
    free=[0.0]*c; heapq.heapify(free); queue=[]; done=[]; ji=0; now=0
    # event loop: next event = next arrival or next free agent
    waiting=[]
    while ji<n or waiting:
        nf=free[0]
        if ji<n and (jobs[ji][0]<=nf or not waiting):
            waiting.append(jobs[ji]); ji+=1
            if free[0] > waiting[-1][0]: continue
            now=waiting[-1][0]
        else:
            now=max(nf, min(w[0] for w in waiting)) if waiting else nf
        # an agent is free at time >= free[0]; dispatch if any job has arrived
        avail=[w for w in waiting if w[0]<=max(now,free[0])]
        if not avail: continue
        start=max(heapq.heappop(free), min(w[0] for w in avail))
        avail=[w for w in waiting if w[0]<=start]
        if policy=="fifo":
            j=min(avail,key=lambda w:w[0])
        else:  # shortest predicted work first, but anything waiting > guard goes first (oldest)
            over=[w for w in avail if start-w[0]>guard_h]
            j=min(over,key=lambda w:w[0]) if over else min(avail,key=lambda w:(w[2],w[0]))
        waiting.remove(j)
        end=start+j[1]; heapq.heappush(free,end); done.append((end-j[0], start-j[0], j[3]))
    soj=[d[0] for d in done[5000:]]; wt=[d[1] for d in done[5000:]]
    q=sorted(soj); p=lambda v,x: sorted(v)[int(x*(len(v)-1))]
    by={k: st.mean(d[0] for d in done[5000:] if d[2]==k) for k in range(3)}
    return st.mean(soj), p(soj,0.9), st.mean(wt), max(wt), by
for rho in (0.75,0.85,0.92):
    for pol in ("fifo","size-aware+guard"):
        m,p90,w,mx,by=sim(pol,rho=rho)
        print(f"rho={rho:.2f} {pol:17s} mean {m:5.2f} h  P90 {p90:5.2f} h  mean wait {w:5.2f} h  max wait {mx:5.1f} h  quick/med/long {by[0]:.1f}/{by[1]:.1f}/{by[2]:.1f} h")
