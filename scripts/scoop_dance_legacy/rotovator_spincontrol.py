from rotovator_study import *
from scipy.optimize import least_squares

# spin with uniform angular acceleration over independent coast
# x = [L_km, initial_spin rad/s, initial_phi_rad, ang_acc rad/s2, t_c_s]
def motion_tip(L,omega0,phi0,alpha,t):
    omega=omega0+alpha*t
    ph=phi0+omega0*t+.5*alpha*t*t
    center=R*np.array([cos(N*t),sin(N*t)])
    cvel=VC*np.array([-sin(N*t),cos(N*t)])
    arm=L*np.array([cos(ph),sin(ph)])
    av=omega*L*np.array([-sin(ph),cos(ph)])
    return center+arm,cvel+av

def sim5(x,D=12,lift=12):
    L,w,ph,alpha,t=x
    r0,v0=motion_tip(L,w,ph,alpha,0)
    el=elements(r0,v0)
    if el is None:return None
    a,e,wperi,M,n,rp,ra=el
    tp=(2*pi-M)/n
    if tp>t: return None
    rpvec,vp=prop_orb(el,tp)
    vhat=vp/np.linalg.norm(vp)
    vpost=vp-D/1000*vhat+lift/1000*np.array([vhat[1],-vhat[0]])
    ep=elements(rpvec,vpost)
    if ep is None:return None
    rs,vs=prop_orb(ep,t-tp)
    rt,vt=motion_tip(L,w,ph,alpha,t)
    dr=rs-rt;dv=vs-vt
    return dict(dist=np.linalg.norm(dr),vrel=np.linalg.norm(dv)*1000,dr=dr,dv=dv,peri=rp-RE,tp=tp,t=t,omega0=w,omegac=w+alpha*t,alpha=alpha,L=L,phi=ph,phic=ph+w*t+0.5*alpha*t*t,tip_cap_alt=np.linalg.norm(rt)-RE,tip_rel_ign=np.linalg.norm(vt),tip_start_alt=np.linalg.norm(r0)-RE,tipmin=200-L,peri_post=ep[-2]-RE,apo=ra-RE)

LB=np.array([20.,-.004,0.,-1.5e-6,.55*T]);UB=np.array([114.,.004,2*pi,1.5e-6,1.005*T]);S=UB-LB

def f(z,lift):
    x=LB+S*z
    s=sim5(x,lift=lift)
    if s is None:return np.ones(5)*100
    return np.r_[s['dr']/10,s['dv']*100,(s['peri']-85)/20]

if __name__=='__main__':
    seeds=[[74.36256,-.00138051,3.919268,0,.79409*T],[63.06994,-.00110648,1.283319,0,.95357*T],[63.94871,-.00122,.960293,0,.87291*T], [95.60243,-N,2.73203,0,.997*T],[90,-.001,2,0,.9*T]]
    for lift in [12,-12,0]:
        print('\nLIFT',lift,flush=True)
        for i,x in enumerate(seeds):
            z=np.clip((np.array(x)-LB)/S,1e-9,1-1e-9)
            sol=least_squares(lambda p:f(p,lift),z,bounds=(np.zeros(5),np.ones(5)),max_nfev=250,diff_step=1e-5,xtol=5e-12,gtol=5e-12,ftol=5e-12)
            xx=LB+S*sol.x;s=sim5(xx,lift=lift);quality=np.linalg.norm(f(sol.x,lift))
            print('case',i,'q',quality,'x',xx,'miss',s and s['dist'],'speed',s and s['vrel'],'peri',s and s['peri'],'tipmin',s and s['tipmin'],'alpha_tip_acc',s and abs(s['alpha'])*s['L']*1000,'omega_tip_acc',s and max(s['omega0']**2,s['omegac']**2)*s['L']*1000,flush=True)
