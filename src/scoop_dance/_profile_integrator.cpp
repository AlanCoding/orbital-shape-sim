// Optional fixed-step RK4 shooting accelerator; final validation uses Python DOP853.
// SI units throughout. This translation unit has no mutable global state.
// y[0:6]   = attached-assembly CM position/velocity, angle, angular rate
// y[6:14]  = reserved free-collector slots (collector() propagates them separately)
// y[14:20] = drag impulse/work/torque, engine work/torque, reel work
// y[20:22] = ACTUAL half-span and its radial rate, including when slack
// stroke   = start time, duration, then 8 local polynomial coefficients
// p        = mother half mass, collector mass, total thrust, reference drag,
//            lift/drag, atmosphere reference altitude, scale height
// gravity_fraction is a numerical continuation parameter; only 1 is physical.
// In a slack interval T is identically zero. No coordinate or velocity is reset.

#include <algorithm>
#include <cmath>
#include <cstring>
static constexpr double MU=3.986004418e14, RE=6378137., SPIN=7.2921159e-5;
static double norm(double x,double y){return std::hypot(x,y);}
static void points(const double*y,double mm,double mp,double *rm,double*vm,double*rp,double*vp){
 double u[2]={std::cos(y[4]),std::sin(y[4])},f=mp/(mm+mp),L=2*y[20],Ld=2*y[21];
 for(int j=0;j<2;j++){double n=j==0?-u[1]:u[0],rel=Ld*u[j]+L*y[5]*n;
 rm[j]=y[j]-f*L*u[j];rp[j]=y[j]+(1-f)*L*u[j];vm[j]=y[2+j]-f*rel;vp[j]=y[2+j]+(1-f)*rel;}
}
static void polynomial(const double*s,double t,double&r,double&v,double&a){
 double z=(t-s[0])/s[1];r=s[9];v=0.;
 for(int j=6;j>=0;j--)r=r*z+s[j+2];
 for(int j=7;j>=1;j--)v=v*z+j*s[j+2];v/=s[1];a=0.;for(int j=7;j>=2;j--)a=a*z+j*(j-1)*s[j+2];a/=(s[1]*s[1]);
}
static bool rhs(double t,const double*y,const double*s,const double*p,bool attached,int sign,double*d,double*stats=nullptr,bool slack=false,double gravity_fraction=1.){
 double m=p[0],ms=p[1],F=p[2],mm=m+(attached&&sign<0?ms:0),mp=m+(attached&&sign>0?ms:0),M=mm+mp;
 double r=y[20],rd=y[21],cmd,cmdv,cmda; if(r<1000||!std::isfinite(r))return false;
 double rm[2],vm[2],rp[2],vp[2];points(y,mm,mp,rm,vm,rp,vp);
 double center=norm(y[0],y[1]);
 double am[2],ap[2],fm[2],fp[2],nm=norm(rm[0],rm[1]),np=norm(rp[0],rp[1]);
 if(std::min(nm,np)<RE+60000)return false;
 for(int j=0;j<2;j++){
 fm[j]=F/2*(j==0?-rm[1]:rm[0])/nm;fp[j]=F/2*(j==0?-rp[1]:rp[0])/np;
 double common=-MU*y[j]/(center*center*center);am[j]=(1-gravity_fraction)*common-gravity_fraction*MU*rm[j]/(nm*nm*nm)+fm[j]/mm;ap[j]=(1-gravity_fraction)*common-gravity_fraction*MU*rp[j]/(np*np*np)+fp[j]/mp;
 d[j]=y[j+2];d[j+2]=(mm*am[j]+mp*ap[j])/M;
 }
 double ux=std::cos(y[4]),uy=std::sin(y[4]),dx=ap[0]-am[0],dy=ap[1]-am[1];
 polynomial(s,t,cmd,cmdv,cmda);
 double natural=(ux*dx+uy*dy+2*r*y[5]*y[5])/2,reduced=mm*mp/M;
 // Signed constraint force. Negative values are rejected by the design audit.
 double T=slack?0.:2*reduced*(natural-cmda);cmdv=rd;
 d[4]=y[5];d[5]=(-uy*dx+ux*dy)/(2*r)-2*rd*y[5]/r;
 d[20]=rd;d[21]=(ux*dx+uy*dy+2*r*y[5]*y[5]-T*M/(mm*mp))/2;
 if(stats){stats[0]=std::min(stats[0],std::min(nm,np)-RE);stats[1]=std::max(stats[1],std::abs(d[21])*2*std::max(mm,mp)/M);stats[2]=std::max(stats[2],T);stats[3]=std::min(stats[3],r);stats[4]=std::max(stats[4],r);stats[5]=std::min(stats[5],T);}
 // Free collectors are integrated separately by collector(), so the pair
 // flow leaves these unused state slots constant.
 for(int j=6;j<17;j++)d[j]=0.;
 d[17]=fm[0]*vm[0]+fm[1]*vm[1]+fp[0]*vp[0]+fp[1]*vp[1];
 d[18]=rm[0]*fm[1]-rm[1]*fm[0]+rp[0]*fp[1]-rp[1]*fp[0];d[19]=-2*T*cmdv;
 return true;
}
static void hermite(const double*a,const double*b,double h,double z,double*out){
 for(int j=0;j<2;j++){
 out[j]=(2*z*z*z-3*z*z+1)*a[j]+(z*z*z-2*z*z+z)*h*a[j+2]+(-2*z*z*z+3*z*z)*b[j]+(z*z*z-z*z)*h*b[j+2];
 out[j+2]=(6*z*z-6*z)*a[j]/h+(3*z*z-4*z+1)*a[j+2]+(-6*z*z+6*z)*b[j]/h+(3*z*z-2*z)*b[j+2];
 }
}
extern "C" int flow(const double*initial,const double*stroke,const double*p,double dt,int sign,int attached,double*end,double*stats){
 double y[22];std::memcpy(y,initial,22*sizeof(double));stats[0]=1e99;stats[1]=stats[2]=stats[4]=0.;stats[3]=1e99;stats[5]=1e99;
 int steps=std::max(1,(int)std::ceil(stroke[1]/dt));double h=stroke[1]/steps;
 for(int i=0;i<steps;i++){
  double t=stroke[0]+i*h,k1[22],k2[22],k3[22],k4[22],q[22],next[22];
  if(!rhs(t,y,stroke,p,attached,sign,k1,stats))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k1[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k2))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k2[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k3))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k3[j];
  if(!rhs(t+h,q,stroke,p,attached,sign,k4))return 1;
  for(int j=0;j<22;j++)next[j]=y[j]+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  std::memcpy(y,next,22*sizeof(double));
 }
 std::memcpy(end,y,22*sizeof(double));return 0;
}
extern "C" int flow_grid(const double*initial,const double*stroke,const double*p,double dt,int sign,int attached,int samples,double*end,double*grid){
 double stats[6];double y[22];std::memcpy(y,initial,22*sizeof(double));stats[0]=1e99;stats[1]=stats[2]=stats[4]=0.;stats[3]=1e99;stats[5]=1e99;
 int per=std::max(1,(int)std::ceil(stroke[1]/dt/(samples-1)));int steps=per*(samples-1);double h=stroke[1]/steps;
 for(int i=0;i<steps;i++){
  double t=stroke[0]+i*h,k1[22],k2[22],k3[22],k4[22],q[22],next[22];
  double instant[6]={1e99,0.,0.,1e99,0.,1e99};
  if(!rhs(t,y,stroke,p,attached,sign,k1,instant))return 1;
  if(i%per==0){int k=i/per;grid[5*k]=instant[0];grid[5*k+1]=k1[21]*(attached?2*(p[0]+p[1])/(2*p[0]+p[1]):1);grid[5*k+2]=instant[5];grid[5*k+3]=y[20];grid[5*k+4]=y[21];}
  for(int j=0;j<22;j++)q[j]=y[j]+h*k1[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k2))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k2[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k3))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k3[j];
  if(!rhs(t+h,q,stroke,p,attached,sign,k4))return 1;
  for(int j=0;j<22;j++)next[j]=y[j]+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  std::memcpy(y,next,22*sizeof(double));
 }
 double d[22],instant[6]={1e99,0.,0.,1e99,0.,1e99};
 if(!rhs(stroke[0]+stroke[1],y,stroke,p,attached,sign,d,instant))return 1;
 int k=samples-1;grid[5*k]=instant[0];grid[5*k+1]=d[21]*(attached?2*(p[0]+p[1])/(2*p[0]+p[1]):1);grid[5*k+2]=instant[5];grid[5*k+3]=y[20];grid[5*k+4]=y[21];
 std::memcpy(end,y,22*sizeof(double));return 0;
}
extern "C" int gravity_flow_grid(const double*initial,const double*stroke,const double*p,double dt,int sign,int attached,double gravity_fraction,int samples,double*end,double*grid){
 double stats[6];double y[22];std::memcpy(y,initial,22*sizeof(double));stats[0]=1e99;stats[1]=stats[2]=stats[4]=0.;stats[3]=1e99;stats[5]=1e99;
 int per=std::max(1,(int)std::ceil(stroke[1]/dt/(samples-1)));int steps=per*(samples-1);double h=stroke[1]/steps;
 for(int i=0;i<steps;i++){
  double t=stroke[0]+i*h,k1[22],k2[22],k3[22],k4[22],q[22],next[22];
  double instant[6]={1e99,0.,0.,1e99,0.,1e99};
  if(!rhs(t,y,stroke,p,attached,sign,k1,instant,false,gravity_fraction))return 1;
  if(i%per==0){int k=i/per;grid[5*k]=instant[0];grid[5*k+1]=k1[21]*(attached?2*(p[0]+p[1])/(2*p[0]+p[1]):1);grid[5*k+2]=instant[5];grid[5*k+3]=y[20];grid[5*k+4]=y[21];}
  for(int j=0;j<22;j++)q[j]=y[j]+h*k1[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k2,nullptr,false,gravity_fraction))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k2[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k3,nullptr,false,gravity_fraction))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k3[j];
  if(!rhs(t+h,q,stroke,p,attached,sign,k4,nullptr,false,gravity_fraction))return 1;
  for(int j=0;j<22;j++)next[j]=y[j]+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  std::memcpy(y,next,22*sizeof(double));
 }
 double d[22],instant[6]={1e99,0.,0.,1e99,0.,1e99};
 if(!rhs(stroke[0]+stroke[1],y,stroke,p,attached,sign,d,instant,false,gravity_fraction))return 1;
 int k=samples-1;grid[5*k]=instant[0];grid[5*k+1]=d[21]*(attached?2*(p[0]+p[1])/(2*p[0]+p[1]):1);grid[5*k+2]=instant[5];grid[5*k+3]=y[20];grid[5*k+4]=y[21];
 std::memcpy(end,y,22*sizeof(double));return 0;
}
static void hybrid_sample(double t,const double*y,const double*stroke,const double*p,int sign,int attached,int slack,double*grid){
 double cr,cv,ca,d[22],actual[6]={1e99,0.,0.,1e99,0.,1e99},required[6]={1e99,0.,0.,1e99,0.,1e99};
 polynomial(stroke,t,cr,cv,ca);rhs(t,y,stroke,p,attached,sign,d,actual,slack);rhs(t,y,stroke,p,attached,sign,d,required,false);
 grid[0]=actual[0];grid[1]=ca*(attached?2*(p[0]+p[1])/(2*p[0]+p[1]):1);grid[2]=actual[5];grid[3]=y[20];grid[4]=y[21];grid[5]=cr-y[20];grid[6]=cv-y[21];grid[7]=required[5];
}
extern "C" int hybrid_flow_grid(const double*initial,const double*stroke,const double*p,double dt,int sign,int attached,int slack,int samples,double*end,double*grid){
 double y[22];std::memcpy(y,initial,22*sizeof(double));
 int per=std::max(1,(int)std::ceil(stroke[1]/dt/(samples-1))),steps=per*(samples-1);double h=stroke[1]/steps;
 for(int i=0;i<steps;i++){
  double t=stroke[0]+i*h,k1[22],k2[22],k3[22],k4[22],q[22],next[22];
  if(!rhs(t,y,stroke,p,attached,sign,k1,nullptr,slack))return 1;
  if(i%per==0)hybrid_sample(t,y,stroke,p,sign,attached,slack,grid+8*(i/per));
  for(int j=0;j<22;j++)q[j]=y[j]+h*k1[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k2,nullptr,slack))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k2[j]/2;
  if(!rhs(t+h/2,q,stroke,p,attached,sign,k3,nullptr,slack))return 1;
  for(int j=0;j<22;j++)q[j]=y[j]+h*k3[j];
  if(!rhs(t+h,q,stroke,p,attached,sign,k4,nullptr,slack))return 1;
  for(int j=0;j<22;j++)next[j]=y[j]+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  std::memcpy(y,next,22*sizeof(double));
 }
 hybrid_sample(stroke[0]+stroke[1],y,stroke,p,sign,attached,slack,grid+8*(samples-1));
 std::memcpy(end,y,22*sizeof(double));return 0;
}
static bool collector_rhs(const double*y,const double*p,double*d){
 double radius=norm(y[0],y[1]);if(radius<RE+60000)return false;
 double rx=y[2]+SPIN*y[1],ry=y[3]-SPIN*y[0],v=norm(rx,ry);
 double drag=p[3]*std::exp(std::clamp((p[5]-(radius-RE))/p[6],-100.,40.))*(v/7500)*(v/7500);
 double ax=drag*(-rx+p[4]*ry)/v,ay=drag*(-ry-p[4]*rx)/v;
 d[0]=y[2];d[1]=y[3];d[2]=-MU*y[0]/(radius*radius*radius)+ax;d[3]=-MU*y[1]/(radius*radius*radius)+ay;
 d[4]=p[1]*drag;d[5]=p[1]*(ax*y[2]+ay*y[3]);d[6]=p[1]*(y[0]*ay-y[1]*ax);return true;
}
extern "C" int collector(const double*initial,double duration,const double*p,double dt,double*end,double*peri){
 double y[7]={};std::memcpy(y,initial,4*sizeof(double));int count=std::max(1,(int)std::ceil(duration/dt));double h=duration/count;int peris=0;
 for(int i=0;i<count;i++){
 double k1[7],k2[7],k3[7],k4[7],q[7],next[7];
 if(!collector_rhs(y,p,k1))return 1;
 for(int j=0;j<7;j++)q[j]=y[j]+h*k1[j]/2;if(!collector_rhs(q,p,k2))return 1;
 for(int j=0;j<7;j++)q[j]=y[j]+h*k2[j]/2;if(!collector_rhs(q,p,k3))return 1;
 for(int j=0;j<7;j++)q[j]=y[j]+h*k3[j];if(!collector_rhs(q,p,k4))return 1;
 for(int j=0;j<7;j++)next[j]=y[j]+h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
 if(y[0]*y[2]+y[1]*y[3]<0&&next[0]*next[2]+next[1]*next[3]>=0){
 double lo=0,hi=1,qperi[4];for(int j=0;j<32;j++){double z=(lo+hi)/2;hermite(y,next,h,z,qperi);if(qperi[0]*qperi[2]+qperi[1]*qperi[3]>0)hi=z;else lo=z;}
 peri[0]=(i+(lo+hi)/2)*h;hermite(y,next,h,(lo+hi)/2,peri+1);peris++;
 }std::memcpy(y,next,7*sizeof(double));
 }std::memcpy(end,y,7*sizeof(double));return peris==1?0:2;
}
