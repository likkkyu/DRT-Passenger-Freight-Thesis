// Independent forward traversal. No single-order placement screen.
// All time values are minutes, all vertices (including depot) keep archived IDs.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <map>
#include <vector>
#include <cmath>
#include <cassert>
using namespace std;
using Mask=uint64_t;
double time_arc[101][101],open_at[101],close_at[101],dep,deadline,eps,lim,planned[101],on[101],latest[102];
int loadp[101],loadf[101],n,route[101];
vector<int> freight;
map<Mask,int> sets;
long long countStates;
void expand(int k,int u,double t,int pax,int units,int live,Mask picked,Mask dropped,int good){
 ++countStates;
 if (t+time_arc[u][route[k]]>latest[k]+1e-8) return;
 if(k==n && picked==dropped){
   sets[picked]=max(sets[picked],good);
   return;
 }
 // Without any additional stop, the vehicle must be able to return on time.
 if (t+3.0*(n-k+__builtin_popcountll(picked^dropped))+time_arc[u][0]>deadline+1.e-3)return;
 if(k<n){
   int v=route[k];double s=max(open_at[v],t+time_arc[u][v]);
   if(s<=latest[k]+1e-8){
    if(v<=50 && live<6 && pax+loadp[v]<=15 && s<=min(close_at[v],planned[v]+lim)+eps+1e-9){
     double old=on[v];on[v]=s+3;
     expand(k+1,v,s+3,pax+loadp[v],units,live+1,picked,dropped,good);
     on[v]=old;
    } else if(v>50){
     int i=v-50;
     double cap=min({70.,time_arc[i][v]+30,planned[v]-planned[i]-3+lim});
     if(s-on[i]<=cap+eps+1e-9)expand(k+1,v,s+3,pax+loadp[v],units,live-1,picked,dropped,good);
    }
   }
 }
 for(int i:freight){
  Mask b=Mask(1)<<(i-1);
  if(dropped&b)continue;
  if(picked&b){
   int v=i+50; double ar=t+time_arc[u][v];double s=max(ar,open_at[v]);
   if(s+3+time_arc[v][route[k]]<=latest[k]+1e-8)
    expand(k,v,s+3,pax,units+loadf[v],live-1,picked,dropped|b,good+int(ar<=close_at[v]+eps));
  }else if(live<6 && units+loadf[i]<=20){
   double s=max(t+time_arc[u][i],open_at[i]);
   if(s<=close_at[i]+eps+1e-9 && s+3+time_arc[i][route[k]]<=latest[k]+1e-8 && s+6+time_arc[i][i+50]+time_arc[i+50][0]<=deadline+1e-8)
    expand(k,i,s+3,pax,units+loadf[i],live+1,picked|b,dropped,good);
  }
 }
}
int main(){
 ios::sync_with_stdio(false);cin.tie(nullptr);
 int scene,trips;
 while(cin>>scene>>trips){
  freight.clear();
  for(int i=0;i<=100;i++){
   cin>>open_at[i]>>close_at[i]>>loadp[i]>>loadf[i];
   if(loadf[i]>0)freight.push_back(i);
   for(int j=0;j<=100;j++)cin>>time_arc[i][j];
  }
  // A skipped intermediate vertex saves three minutes of service. Verify it
  // dominates any triangle-inequality error before using direct arc bounds.
  for(int i=0;i<=100;i++)for(int j=0;j<=100;j++)for(int k=0;k<=100;k++)
   assert(time_arc[i][j]<=time_arc[i][k]+time_arc[k][j]+1.e-4);
  for(int trip=0;trip<trips;trip++){
   cin>>n;for(int i=0;i<n;i++)cin>>route[i];route[n]=0;
   dep=max(0.,open_at[route[0]]-time_arc[0][route[0]]);
   double t=dep;int u=0;
   for(int i=0;i<n;i++){
    int v=route[i];planned[v]=max(open_at[v],t+time_arc[u][v]);t=planned[v]+3;u=v;
   }
   double back=t+time_arc[u][0];
   for(int m=0;m<4;m++){
    eps=m<2?.006:0.;lim=m%2?5.:0.;
    sets.clear();countStates=0;
    latest[n]=deadline=min({back,dep+180.,360.})+eps;
    for(int i=n-1;i>=0;i--){
     int v=route[i];
     double upper=v<=50? min(close_at[v],planned[v]+lim)+eps :planned[v]+2*(lim+eps);
     latest[i]=min(upper,latest[i+1]-3-time_arc[v][route[i+1]]);
    }
    expand(0,0,dep,0,0,0,0,0,0);
    cout<<scene<<" "<<trip<<" "<<m<<" "<<countStates<<" "<<sets.size();
    for(auto &item:sets)cout<<" "<<item.first<<" "<<item.second;
    cout<<"\n";
   }
  }
  cout.flush();
 }
}
