from rotovator_study import *
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares

def free_tip(L,omega0,phi0,tc):
    def rhs(t,y):
        phi,omega=y
        c=R*np.array([cos(N*t),sin(N*t)])
        arm=L*np.array([cos(phi),sin(phi)])
        tip=c+arm
        dg=-MU*tip/(np.linalg.norm(tip)**3)+MU*c/(R**3)
        # no transverse tether force; pure tension along radial arm
        accel=(arm[0]*dg[1]-arm[1]*dg[0])/(L*L)
        return [omega,accel]
    sol=solve_ivp(rhs,(0,tc),[phi0,omega0],method='DOP853',rtol=4e-10,atol=1e-12,max_step=160.)
    phi,omega=sol.y[:,-1]
    tip=R*np.array([cos(N*tc),sin(N*tc)])+L*np.array([cos(phi),sin(phi)])
    vt=VC*np.array([-sin(N*tc),cos(N*tc)]) +L*omega*np.array([-sin(phi),cos(phi)])
    return tip,vt,phi,omega

def dynamical(L,omega0,phi0,tc,D=12,lift=0):
    r0,v0=rotator(L,omega0,phi0,0)
    el=elements(r0,v0)
    if el is None:return None
    a,e,w,M,n,rp,ra=el
    tp=(2*pi-M)/n
    if tp>tc:return None
    rpvec,vp=prop_orb(el,tp)
    uv=vp/np.linalg.norm(vp)
    vv=vp -D/1000*uv + lift/1000*np.array([uv[1],-uv[0]])
    elp=elements(rpvec,vv)
    if elp is None:return None
    rs,vs=prop_orb(elp,tc-tp)
    rt,vt,phic,wc=free_tip(L,omega0,phi0,tc)
    dr=rs-rt;dv=vs-vt
    return dict(dr=dr,dv=dv,miss=np.linalg.norm(dr),vrel=np.linalg.norm(dv)*1e3,rp=rp-RE,tc=tc,phi0=phi0,omega0=omega0,omegac=wc,phic=phic,tipmin=200-L)

if __name__=='__main__':
    for lift in [0,12,-12]:
        print('LIFT',lift,flush=True)
        seeds=[[73.545,-.001403,3.933,4416.38],[68.56,-.0014177,4.044,4444.65],[78.85,-.00139,3.83,4383.3],[60,-N,2.5,5000],[90,-N,2.5,4900]]
        LB=np.array([20,-.004,0,.65*T]);UB=np.array([114,.004,2*pi,T]);SC=UB-LB
        def eq(z):
            x=LB+z*SC
            s=dynamical(*x,lift=lift)
            if s is None:return np.ones(5)*100
            return np.r_[s['dr']/10,s['dv']*100,(s['rp']-85)/20]
        for i,seed in enumerate(seeds):
            q=np.clip((np.array(seed)-LB)/SC,1e-8,1-1e-8)
            sol=least_squares(eq,q,bounds=(np.zeros(4),np.ones(4)),max_nfev=100,diff_step=1e-5,xtol=1e-9,ftol=1e-9,gtol=1e-9)
            x=LB+sol.x*SC;s=dynamical(*x,lift=lift)
            print('j',i,'quality',round(np.linalg.norm(sol.fun),4),'x',np.round(x,5),'miss',round(s['miss'],3) if s else 'invalid','vrel',round(s['vrel'],3) if s else 'invalid','rp',round(s['rp'],3) if s else 'invalid','wc',s and round(s['omegac'],7),flush=True)
