// Enumerate all earliest-service routes at one of the retained departure times.
// A route's downstream influence in the master problem is its order set and km.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <map>
#include <iostream>
#include <iomanip>
using namespace std;
using Mask=uint64_t;
int scene,nv,n,v[51],load[101],k; long long visited,solutions;
double d[101][101],m[101][101],sp[101][101],lo[101],hi[101],b[101],due[101],endtime;
vector<int> path;
map<Mask,pair<double,vector<int>>> pool;
void dfs(int u,double t,int on,Mask used,Mask riding,double km){
 ++visited;
 if(visited>50000000){cerr<<"limit "<<scene<<" "<<k<<endl;exit(2);}
 if(t+sp[u][0]>endtime+1e-9)return;
 for(Mask a=riding;a;a&=a-1){
  int x=__builtin_ctzll(a);
  if(t+sp[u][x+50]>due[x]+1e-9)return;
 }
 if(!riding&&__builtin_popcountll(used)>=4&&t+m[u][0]<=endtime){
  ++solutions;
  double l=km+d[u][0];auto it=pool.find(used);
  if(it==pool.end()||l<it->second.first||(l==it->second.first&&path<it->second.second))pool[used]={l,path};
 }
 for(Mask a=riding;a;a&=a-1){
  int x=__builtin_ctzll(a);int y=x+50;
  double start=max(lo[y],t+m[u][y]);
  if(start>due[x])continue;
  path.push_back(y);dfs(y,start+3,on-load[x],used,riding^(1ULL<<x),km+d[u][y]);path.pop_back();
 }
 if(__builtin_popcountll(riding)>=6)return;
 for(int j=0;j<n;j++){
  int x=v[j];Mask bit=1ULL<<x;
  if((used&bit)||on+load[x]>15)continue;
  double start=max(lo[x],t+m[u][x]);if(start>hi[x])continue;
  double prev=due[x];due[x]=start+3+b[x]+.006;
  path.push_back(x);dfs(x,start+3,on+load[x],used|bit,riding|bit,km+d[u][x]);path.pop_back();
  due[x]=prev;
 }
}
int main(){
 cout<<setprecision(17);
 while(cin>>scene>>nv>>n){
  vector<int> stops{0};vector<double> dep(nv);
  for(double& t:dep)cin>>t;
  for(int j=0;j<n;j++){
   int x;cin>>x;v[j]=x;stops.push_back(x);stops.push_back(x+50);
   cin>>load[x]>>lo[x]>>hi[x]>>b[x]>>lo[x+50];
  }
  for(int x:stops)for(int y:stops){cin>>d[x][y]>>m[x][y];sp[x][y]=m[x][y];}
  for(int h:stops)for(int x:stops)for(int y:stops)sp[x][y]=min(sp[x][y],sp[x][h]+sp[h][y]);
  for(k=0;k<nv;k++){
   pool.clear();visited=solutions=0;endtime=min(360.,dep[k]+180)+.006;
   dfs(0,dep[k],0,0,0,0);
   cerr<<scene<<" "<<k<<" "<<visited<<" "<<solutions<<" "<<pool.size()<<endl;
   for(auto &kv:pool){cout<<scene<<" "<<k<<" "<<kv.second.first;for(int x:kv.second.second)cout<<" "<<x;cout<<"\n";}
  }
 }
}
