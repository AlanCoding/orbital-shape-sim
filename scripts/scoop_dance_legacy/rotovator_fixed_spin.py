import sys,time
from rotovator_study import *
from scipy.optimize import differential_evolution,least_squares
for k in [-3,-2,-1,1,2,3]:
    o=k*N
    maxL=min(114.99,.980665/(o*o*1000))
    if maxL<20:continue
    print('spin harmonic k',k,'omega',o,'maxL',maxL,flush=True)
    def resid(x):
        L,phi,t=x
        s=simulate(L,o,phi,t)
        if s is None:return np.ones(5)*100
        return np.r_[s['r']/10,s['v']*100,(s['perigee']-85)/20]
    def objective(x):return np.dot(resid(x),resid(x))
    z=differential_evolution(objective,[(5,maxL),(0,2*pi),(.55*T,1.005*T)],maxiter=70,popsize=10,seed=11,polish=True,tol=1e-7)
    s=simulate(z.x[0],o,z.x[1],z.x[2])
    print('best',round(z.fun,6),'x',np.round(z.x,5),'r',np.round(s['r'],3),'v',np.round(s['v']*1000,2),'speed',round(s['speed'],2),'peri',round(s['perigee'],3),'min tip alt',round(s['tip_min_alt'],2), 'centrip',round(s['centrip'],3),flush=True)
