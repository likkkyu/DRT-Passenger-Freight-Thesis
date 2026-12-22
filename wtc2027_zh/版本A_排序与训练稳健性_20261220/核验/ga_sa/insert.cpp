// WTC supplementary CPU test. Instances are checked in compare.py.
// C++17. Indices 1..n and n+1..2n. Insertion and return both timed.
#include <cmath>
#include <algorithm>
#include <array>
#include <vector>
using namespace std;
namespace {
constexpr int M=401;
struct Measure{
  double e=0,p=0,q=0;
  Measure operator+(Measure b)const{return {e+b.e,p+b.p,q+b.q};}
  Measure operator-(Measure b)const{return {e-b.e,p-b.p,q-b.q};}
};
struct Route {
  int m=0; array<int,M> nodes{}; Measure cost;
};
struct Context{
  int n,k;
  double d[M][M],l[M],r[M],h[M],f[M],limit[M],coef[4];
  bool pax[M];
  Context(int n,const double *a,const double *b): n(n),k((n+5)/6){
    for(int i=0;i<4;i++)coef[i]=b[i];
    for(int i=0;i<=2*n;i++){
      l[i]=a[7*i+2];r[i]=a[7*i+3];h[i]=a[7*i+4];f[i]=a[7*i+5];pax[i]=(a[7*i+6]==1);
      for(int j=0;j<=2*n;j++) d[i][j]=10*hypot(a[7*i]-a[7*j],a[7*i+1]-a[7*j+1]);
      if(i<=n)limit[i]=min(70./60,d[i][i+n]/25+.5);
    }
  }
  inline double price(Measure z,int k)const{
    return z.e*coef[0]+z.p*coef[1]+(.06*z.q+.12*max(0.,z.q-30)+.18*max(0.,z.q-60))*coef[2]+k*coef[3];
  }
  bool check(const int* v,int m,Measure &out)const{
    double open[201],H=0,F=0;
    double dep=max(10.,l[v[0]]-d[0][v[0]]/25), t=dep, end=min(dep+3,16.)+1e-12;
    int u=0, load=0;
    for(int j=0;j<m;j++){
      int x=v[j];double km=d[u][x],arr=t+km/25,start=max(l[x],arr);
      t=start+.05;
      if(t>end)return false;
      if(x<=n){
        if(start>r[x]+1e-12||++load>6)return false;
        open[x]=t;
      }else{
        --load;
        if(pax[x]){
          if(start-open[x-n]>limit[x-n]+1e-12)return false;
          out.p+=max(0.,arr-r[x])*60;
        }else out.q+=max(0.,arr-r[x])*60;
      }
      out.e+=km*.18*(1+(975*H+20*F)/10000.);
      H+=h[x];F+=f[x];u=x;
      if(H>1.0001||F>1.0001||H<-.0001||F<-.0001)return false;
    }
    if(t+d[u][0]/25>end)return false;
    out.e+=d[u][0]*.18;
    return true;
  }
  double solve(const int* perm,int* actions) const{
    Route routes[35];int used=0,done=0;Measure sum;
    vector<int> retry;
    auto add=[&](int x,bool allowMore){
      int best=-1;double value=1e100;Route cand,win;
      for(int a=0;a<used+(allowMore&&used<k);a++){
        auto &old=routes[a];int m=old.m;auto base=sum-old.cost;
        cand.m=m+2;
        for(int i=0;i<=m;i++){
          auto dest=cand.nodes.begin(),src=old.nodes.begin();
          copy_n(src,i,dest);dest[i]=x;copy(src+i,src+m,dest+i+2);
          for(int j=i+1;j<=m+1;j++){
            if(j>i+1)dest[j-1]=src[j-2];
            dest[j]=x+n;
            Measure z;
            if(!check(cand.nodes.data(),m+2,z))continue;
            double cost=price(base+z,used+(a==used));
            if(cost<value){
              best=a;value=cost;win.m=cand.m;copy_n(dest,m+2,win.nodes.begin());win.cost=z;
            }
          }
        }
      }
      if(best>=0){
        sum=sum-routes[best].cost+win.cost;routes[best]=win;done++;if(best==used)used++;
      }else if(allowMore)retry.push_back(x);
    };
    for(int i=0;i<n;i++)add(perm[i],true);
    int w=0;
    for(int a=0;a<used;a++){
      auto &s=routes[a];
      if(s.m>=8){routes[w++]=s;continue;}
      sum=sum-s.cost;done-=s.m/2;
      for(int j=0;j<s.m;j++)if(s.nodes[j]<=n)retry.push_back(s.nodes[j]);
    }
    used=w;
    for(int x:retry)add(x,false);
    int cnt=1;
    for(int i=0;i<used;i++){
      auto &s=routes[i];
      for(int j=0;j<s.m;j++)actions[cnt++]=s.nodes[j];
      actions[cnt++]=0;
    }
    for(int j=done;j<n;j++)actions[cnt++]=2*n+1;
    actions[0]=cnt-1;
    return price(sum,used)+575*(n-done);
  }
};
}
extern "C" void* make_engine(int n,const double*data,const double*b){return new Context(n,data,b);}
extern "C" double solve(void*ctx,const int*perm,int*actions){return ((Context*)ctx)->solve(perm,actions);}
extern "C" void release_engine(void*ctx){delete (Context*)ctx;}
