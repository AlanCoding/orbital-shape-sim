import sys,math,numpy as np
from rotovator_spincontrol import sim5,motion_tip
from rotovator_study import MU,RE,R,VC,N,T
candidates={
    'no_lift':np.array([73.5450544,-.00140326934,3.93316951,4.72958490e-8,4416.38219]),
    'outward_lift':np.array([68.5595563,-.00141769388,4.04411083,4.33843501e-8,4444.65262]),
    'inward_lift':np.array([78.8515936,-.00139043326,3.83055634,4.95301772e-8,4383.32014])
}
for kind,x in candidates.items():
    lift=0 if kind=='no_lift' else (12 if kind=='outward_lift' else -12)
    s=sim5(x,lift=lift)
    L,w0,phi,alpha,tc=x
    wC=w0+alpha*tc
    h=T-tc
    phiC=phi+w0*tc+0.5*alpha*tc**2
    print('\n',kind)
    print('s', {k:v for k,v in s.items() if isinstance(v,(float,np.floating))})
    print('first phase change',phiC-phi,'deg',math.degrees(phiC-phi),'remaining h',h, 'omegaC',wC)
    for k in [-2,-1,0]:
        target=phi+2*math.pi*k
        dphi=target-phiC
        a1=4*(dphi-wC*h)/h**2 -(w0-wC)/h
        a2=2*(w0-wC)/h-a1
        wm=wC+a1*h/2
        print('rotations by next orbit k',k,'rem phase',dphi,'a1,a2',a1,a2,'omega_mid',wm,'tipacc1 m/s2',a1*L*1000,'tipacc2',a2*L*1000,'spincentrip0/C/mid',w0*w0*L*1000,wC*wC*L*1000,wm*wm*L*1000,'combined max',max(math.hypot(a1*L*1000, wC*wC*L*1000),math.hypot(a2*L*1000, wm*wm*L*1000)))
    rs,vs=motion_tip(L,w0,phi,alpha,tc)
    cm=R*np.array([math.cos(N*tc),math.sin(N*tc)])
    rho=rs-cm
    ug=rho/np.linalg.norm(rho)
    g_s=-MU*rs/(np.linalg.norm(rs)**3)
    g_m=-MU*cm/(R**3)
    an= (g_m-wC**2*rho+alpha*np.array([-rho[1],rho[0]])-g_s)*1000
    arad=np.dot(an,ug)
    aperp=(ug[0]*an[1]-ug[1]*an[0])
    print('required tether force acc at catch m/s2 radial outward',arad,'inward',-arad,'perp',aperp,'norm',np.linalg.norm(an),'tension 500t N',max(0,-arad)*500000)
