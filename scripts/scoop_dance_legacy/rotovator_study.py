import numpy as np
from math import sin,cos,sqrt,pi,atan2,acos
from scipy.optimize import differential_evolution,least_squares
MU=398600.4418
RE=6378.137
R=RE+200
VC=sqrt(MU/R)
N=sqrt(MU/R**3)
T=2*pi/N
RP=RE+85

def elements(r,v):
    rad=np.linalg.norm(r)
    eps=np.dot(v,v)/2-MU/rad
    if eps>=0: return None
    a=-MU/(2*eps)
    h=(r[0]*v[1]-r[1]*v[0])
    ev=np.array([v[1]*h,-v[0]*h])/MU-r/rad
    e=np.linalg.norm(ev)
    if e>=1:return None
    w=atan2(ev[1],ev[0])
    f=(atan2(r[1],r[0])-w)%(2*pi)
    E=atan2(sqrt(1-e**2)*sin(f),e+cos(f))%(2*pi)
    M=(E-e*sin(E))%(2*pi)
    n=sqrt(MU/a**3)
    return a,e,w,M,n,a*(1-e),a*(1+e)

def prop_orb(el,t):
    a,e,w,M0,n,*_=el
    M=M0+n*t
    E=M
    for j in range(14): E-= (E-e*sin(E)-M)/(1-e*cos(E))
    c,s=cos(E),sin(E)
    ca,sa=cos(w),sin(w)
    xy=np.array([a*(c-e),a*sqrt(1-e*e)*s]);
    v=np.array([-a*n*s/(1-e*c),a*n*sqrt(1-e*e)*c/(1-e*c)])
    return np.array([ca*xy[0]-sa*xy[1],sa*xy[0]+ca*xy[1]]),np.array([ca*v[0]-sa*v[1],sa*v[0]+ca*v[1]])

def rotator(L,omega,phi,t):
    theta=phi+omega*t
    center=R*np.array([cos(N*t),sin(N*t)])
    cvel=VC*np.array([-sin(N*t),cos(N*t)])
    arm=L*np.array([cos(theta),sin(theta)])
    av=omega*L*np.array([-sin(theta),cos(theta)])
    return center+arm,cvel+av

def simulate(L,omega,phi,t_c,D=12,lift=12):
    # inertial omega rad/s, L km, phi initial arm angle from radial outward direction
    r,v=rotator(L,omega,phi,0)
    el=elements(r,v)
    if el is None:return None
    a,e,w,M,n,rp,ra=el
    tp=(2*pi-M)/n
    if tp>t_c:return None
    # state at peri (before aero)
    rpvec,vp=prop_orb(el,tp)
    vhat=vp/np.linalg.norm(vp)
    # outward lift at perigee (prograde) right normal v
    uL=np.array([vhat[1],-vhat[0]])
    vpost=vp -D/1000*vhat +lift/1000*uL
    ep=elements(rpvec,vpost)
    if ep is None: return None
    rf,vf=prop_orb(ep,t_c-tp)
    rt,vt=rotator(L,omega,phi,t_c)
    d=rf-rt
    dv=vf-vt
    return dict(r=d,v=dv,dist=np.linalg.norm(d),speed=np.linalg.norm(dv)*1000,
                sep_start=L,perigee=rp-RE,apogee=ra-RE, tp=tp,delta_t=t_c,
                center_start_alt=200.,tip_min_alt=200-L,
                vtip=abs(omega)*L*1000,
                centrip=omega**2*L*1000,omega=omega, phi=phi, t_c=t_c,
                r_start=r,v_start=v,r_final=rf,v_final=vf,r_tip=rt,v_tip=vt,postapogee=ep[-1]-RE)

if __name__=='__main__':
    r=np.array([.630,-87])*1000; v=np.array([-41.15,2.35])
    omega=(r[0]*v[1]-r[1]*v[0])/(r@r)
    residual=np.dot(r,v)/np.linalg.norm(r)
    print('N',N,'T',T/60,'omega_inertial_catch',omega,'omega_rel',omega-N,'spin period relative min',2*pi/abs(omega-N)/60,'radial mismatch',residual,'atip',omega*omega*np.linalg.norm(r),'min alt',200-np.linalg.norm(r)/1000)
    import time
    st=__import__('time').time()
    best=[];rng=np.random.default_rng(753)
    for i in range(5500):
        L=rng.uniform(25,115);o=rng.uniform(-.0028,.0028);ph=rng.uniform(0,2*pi);t=rng.uniform(.73*T,T)
        s=simulate(L,o,ph,t)
        if s is not None and s['perigee']>40 and s['perigee']<125 and s['centrip']<.981:
            # scaled cost pos dist/km and vel m/s and peri km
            cost=np.linalg.norm([s['dist']/15,s['speed']/12,(s['perigee']-85)/20])
            best.append((cost,L,o,ph,t,s))
    print('sample elapsed',__import__('time').time()-st,'valid',len(best))
    for cost,L,o,ph,t,s in sorted(best)[:12]:
        print('seed',round(cost,2),'L',round(L,2),'omega',round(o,6),'phi',round(ph,3),'t/T',round(t/T,3),'miss',round(s['dist'],1),'speed',round(s['speed'],1),'rp',round(s['perigee'],1))

    from scipy.optimize import least_squares
    allopt=[]
    for cost,L,o,ph,t,s in sorted(best)[:16]:
        def loss(x):
            LL,oo,pp,tt=x
            ss=simulate(LL,oo,pp,tt)
            if ss is None:return np.ones(5)*500
            return np.r_[ss['r']/10,ss['v']*100, (ss['perigee']-85)/20]
        fit=least_squares(loss,[L,o,ph,t],bounds=([1,-.004,0,.65*T],[114,.004,2*pi,1.005*T]),max_nfev=100,diff_step=1e-5,ftol=1e-10,xtol=1e-10,gtol=1e-10)
        ss=simulate(*fit.x)
        if ss:
            allopt.append((np.linalg.norm(fit.fun),fit.x,ss))
    print('fit elapsed',__import__('time').time()-st)
    for loss,x,s in sorted(allopt)[:12]:
        print('fit',round(loss,5),'L,omega,phi,t/T',np.round(x[:3],6),round(x[3]/T,5),'miss',round(s['dist'],3),'vcap',round(s['speed'],3),'perigee',round(s['perigee'],3),'peakcentrip',round(s['centrip'],3))
