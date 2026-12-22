// Enumerate exactly the insertion neighborhoods of dynamic_suffix.py for N=50.
// Python independently certifies every option returned by this accelerated screen.
#include <algorithm>
#include <vector>
#include <cmath>
using namespace std;
using Route=vector<int>;
struct RouteCost {
 double rt=0,km=0;
 Route r;
 bool operator<(const RouteCost &b) const {
    if(rt!=b.rt)return rt<b.rt;
    if(km!=b.km)return km<b.km;
    return r<b.r;
 }
};
struct Screen {
 const double *d,*m,*a,*st,*live;
 int left;
 static constexpr double tol=.0060001;
 // All input suffixes are complete, precedence-correct and unique by construction.
 bool ok(const Route &r, RouteCost &out) const {
   double t=st[0],p=st[2],f=st[3],pick[51];
   int u=int(st[4]),n=int(st[5]);
   copy(live,live+51,pick);
   for(int v:r) {
     double start=max(t+m[u*101+v],a[5*v]);out.km+=d[u*101+v];u=v;
     if(v<=50){
       if(start>a[5*v+1]+tol)return false;
       pick[v]=start+3.;++n;
     }else{
       --n;
       if(a[5*v+2]!=0. && start-pick[v-50]>a[5*(v-50)+4]+tol)return false;
     }
     p+=a[5*v+2];f+=a[5*v+3];
     if(n>6||p<-.0001||p>1.0001||f<-.0001||f>1.0001)return false;
     t=start+3.;
   }
   out.rt=t+m[u*101];out.km+=d[u*101];
   return out.rt<=360.+tol&&out.rt-st[1]<=180.+tol;
 }
 void insert(const Route& base,int v,vector<RouteCost>& out) {
   int k=base.size();
   Route r;r.reserve(k+2);
   for(int x=0;x<=k&&left>0;x++){
     r.assign(base.begin(),base.end());
     r.insert(r.begin()+x,v);
     for(int y=x+1;y<=k+1&&left>0;y++){
       r.insert(r.begin()+y,v+50);
       --left;
       RouteCost q;
       if(ok(r,q)&&left>0){q.r=r;out.push_back(move(q));}
       r.erase(r.begin()+y);
     }
   }
 }
};
extern "C" int search(const double *d,const double *m,const double *a,const double *st,
 const double *live,const int *route,int k,int v,int policy,int *budget,int *out) {
 Screen s{d,m,a,st,live,*budget};
 Route original(route,route+k);
 vector<RouteCost> cand;
 if(policy!=4)s.insert(original,v,cand);
 if(policy==3||policy==4) {
  for(int old=1;old<=50&&s.left>0;old++){
    if(old==v||find(original.begin(),original.end(),old)==original.end())continue;
    Route base;
    for(int w:original)if(w!=old&&w!=old+50)base.push_back(w);
    vector<RouteCost> first;
    s.insert(base,v,first);sort(first.begin(),first.end());
    for(auto &q:first){if(!s.left)break;s.insert(q.r,old,cand);}
  }
 }
 sort(cand.begin(),cand.end());
 int n=0;const Route *prev=nullptr;
 for(auto &q:cand){
   if(prev&&q.r==*prev)continue;
   copy(q.r.begin(),q.r.end(),out+n*(k+2));n++;prev=&q.r;
 }
 *budget=s.left;
 return n;
}
