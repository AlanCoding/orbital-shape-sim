import sys,time
from rotovator_study import *
from scipy.optimize import least_squares,differential_evolution
seeds=[[74.36256,-.001381,3.919268,.79409*T,12],[63.9487,-.00122,.960293,.87291*T,12],[95.60243,-N,2.73203,.997*T,12],[70,-.00135,3.5,.8*T,0]]
LB=np.array([15,-.003,0,.64*T,-12.]);UB=np.array([114.9,.003,2*pi,T,12.]);
SC=UB-LB

def eq(z):
  x=LB+z*SC
  s=simulate(x[0],x[1],x[2],x[3],D=12,lift=x[4])
  if s is None:return np.ones(5)*100
  return np.r_[s['r']/10,s['v']*100,(s['perigee']-85)/20]

for j,x in enumerate(seeds):
    z=np.clip((np.array(x)-LB)/SC,1e-6,1-1e-6)
    fit=least_squares(eq,z,bounds=(np.zeros(5),np.ones(5)),max_nfev=300,diff_step=1e-5,xtol=1e-11,gtol=1e-11,ftol=1e-11)
    xf=LB+fit.x*SC;s=simulate(*xf[:4],D=12,lift=xf[4]);q=np.linalg.norm(eq(fit.x))
    print('j',j,'quality',round(q,6),'x',xf,'miss',s['dist'],'vel m/s',s['speed'],'peri',s['perigee'],'tipminalt',s['tip_min_alt'],'centrip',s['centrip'],flush=True)
