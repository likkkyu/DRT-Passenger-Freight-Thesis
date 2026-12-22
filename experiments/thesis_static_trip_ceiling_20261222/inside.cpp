// Evaluate a restricted trip. Hours as in the frozen simulator, distances in km.
// No access to models or scores. Each state ends after service at "at".
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <limits>
#include <tuple>
#include <unordered_map>
#include <vector>
using namespace std;
using Mask=uint32_t;
using Objective=tuple<int,double,double>;
constexpr int N=26;
constexpr double eps=1e-12;
struct Stop { int pax,kg,sign,parent; double lo,hi,old; };
struct Label { double time,km,late; int count; };
struct Search {
 int n,mode;
 Stop v[N];
 double d[N][N],depart,limit,cap;
 Mask need[N],full;
 long long calls=0;
 Objective best;
 array<int,N> prefix{},winner{};
 unordered_map<uint64_t,vector<Label>> seen;
 static bool better(Label a,Label b){
    return a.time<=b.time && a.km<=b.km &&
       (a.count<b.count || (a.count==b.count && a.late<=b.late));
 }
 void dfs(Mask mask,int at,int h,int f,int onboard,Label a,int pos){
    ++calls;
    if (a.count>get<0>(best) || (a.count==get<0>(best) && a.late>get<1>(best))) return;
    if (mask==full){
       double km=a.km+d[at][0];
       if(a.time+d[at][0]/25>limit+eps || km>cap+1.e-9)return;
       Objective score(a.count,a.late,km);
       if(score<best){best=score;winner=prefix;}
       return;
    }
    if (a.km>cap+1e-9 || a.time>limit+eps) return;
    auto &front=seen[(uint64_t(mask)<<5)+at];
    for(const auto &b:front)if(better(b,a))return;
    front.erase(remove_if(front.begin(),front.end(),[&](Label b){return better(a,b);}),front.end());
    front.push_back(a);
    Mask left=full^mask;
    while(left){
       int k=__builtin_ctz(left);
       Mask bit=1u<<k;
       left^=bit;
       if((need[k]&mask)!=need[k])continue;
       Stop s=v[k];
       if(h+s.pax>15 || f+s.kg>20 || onboard+s.sign>6)continue;
       double arr=a.time+d[at][k]/25, start=max(arr,s.lo);
       Label z=a;
       if(s.pax){
          if(start>s.old+eps)continue;
          start=s.old;
       }else if(s.sign>0){
          if(start>s.hi+eps)continue;
       }else{
          if(mode<2 && start>s.old+eps)continue;
          z.count+=int(arr>s.hi);
          z.late+=max(0.,arr-s.hi)*60;
       }
       z.time=start+.05;
       z.km+=d[at][k];
       prefix[pos]=k;
       dfs(mask|bit,k,h+s.pax,f+s.kg,onboard+s.sign,z,pos+1);
    }
 }
 void solve(){
    assert(n>0 && n<N);
    double end,maxkm;
    cin>>depart>>end>>maxkm;
    for(int j=1;j<=n;j++){
       auto &s=v[j];
       cin>>s.pax>>s.kg>>s.sign>>s.parent>>s.lo>>s.hi>>s.old;
       assert(s.parent>=0 && s.parent<j);
    }
    for(int i=0;i<=n;i++)for(int j=0;j<=n;j++)cin>>d[i][j];
    assert(cin);
    full=(1u<<(n+1))-2;
    for(mode=0;mode<3;mode++){
       calls=0;
       best=Objective(1000,1.e10,1.e10);
       seen.clear();
       cap=mode==2?1.e10:maxkm;
       limit=min(16.,depart+3.);
       if(mode!=2)limit=min(limit,end);
       Mask prev=0;
       for(int j=1;j<=n;j++){
          need[j]=v[j].parent?(1u<<v[j].parent):0u;
          if(v[j].pax || (mode==0 && v[j].sign==1)){
             need[j]|=prev;
             prev=1u<<j;
          }
       }
       dfs(0,0,0,0,0,{depart,0,0,0},0);
       assert(get<0>(best)<1000);
       cout<<calls<<' '<<get<0>(best)<<' '<<get<1>(best)<<' '<<get<2>(best);
       for(int i=0;i<n;i++)cout<<' '<<winner[i];
       cout<<'\n';
    }
 }
};
int main(){
 ios::sync_with_stdio(false);
 cin.tie(nullptr);
 cout<<setprecision(17);
 Search s;
 while(cin>>s.n)s.solve();
}
