// Fixed passenger set, fixed route count. One candidate is a move, possibly a rejected move.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <random>
#include <vector>
#include <iomanip>
using namespace std;
using R=vector<int>;
using Plan=vector<R>;
double km[101][101],cal[101][101],orig[101][101],a[101][5],promise[51];
int arm; mt19937 rng;
int draw(int n){return rng()%n;}
double unit(){return rng()/4294967296.;}
struct Cost{
 double bad=0,soft=0;
 double total(double w)const{return w*bad+soft;}
};
Cost eval(const R&r,bool init=false){
 auto &m=(arm==0||arm==4)?orig:cal;
 double st=max(0.,a[r[0]][0]-m[0][r[0]]),t=st,p[51],loss=0,length=0,delay=0,v=0;
 int u=0,load=0,open=0;
 for(int j:r){
  double arr=t+m[u][j];length+=km[u][j];u=j;
  t=max(arr,a[j][0]);
  load+=int(a[j][2]);
  v+=max(0,load-15)*5;
  if(j<=50){
   open++;v+=5*max(0,open-6);
   p[j]=t+3;
   if(init)promise[j]=t;
   double slack=a[j][1]-t;
   v+=max(0.,-slack-.006);
   if(arm>=2)loss+=max(0.,5-slack);
   delay+=max(0.,t-promise[j]-5);
   if(arm==3)v+=max(0.,t-promise[j]-5.006);
  }else{
   open--;double slack=a[j-50][4]-(t-p[j-50]);
   v+=max(0.,-slack-.006);
   if(arm>=2)loss+=max(0.,5-slack);
   delay+=max(0.,arr-a[j][1]);
  }
  t+=3;
 }
 length+=km[u][0];t+=m[u][0];
 double slack=min(360.-t,180.-(t-st));
 v+=max(0.,-slack-.006);
 if(arm>=2)loss+=max(0.,10-slack);
 return {v,length+.25*delay+2*loss};
}
Cost assess(const Plan&rs){
 Cost x;
 for(auto &r:rs){auto y=eval(r);x.bad+=y.bad;x.soft+=y.soft;}
 return x;
}
int remove1(R&r){
 int j=(r[draw(r.size())]-1)%50+1;
 r.erase(find(r.begin(),r.end(),j));r.erase(find(r.begin(),r.end(),j+50));return j;
}
void place(R&r,int j,double w){
 double best=1e30; int aa=0,bb=1;int n=r.size();
 for(int x=0;x<=n;x++){
  r.insert(r.begin()+x,j);
  for(int y=x+1;y<=n+1;y++){
   r.insert(r.begin()+y,j+50);
   double val=eval(r).total(w);
   if(val<best){best=val;aa=x;bb=y;}
   r.erase(r.begin()+y);
  }
  r.erase(r.begin()+x);
 }
 r.insert(r.begin()+aa,j);r.insert(r.begin()+bb,j+50);
}
Plan improve(Plan base,int seed,int steps){
 rng.seed(seed);Plan win=base;Cost best=assess(win);int K=base.size();
 for(int phase=0;phase<4;phase++){
  Plan rs=phase==0||phase==2?base:win;auto cur=assess(rs);
  for(int q=0;q<steps/4;q++){
   double f=4.*q/steps,w=1.5+f*f*f*250,temp=12*exp(-6*f);
   int x=draw(K),y=(x+1+draw(K-1))%K;
   R rx=rs[x],ry=rs[y];
   int op=draw(100);
   if(op<30){
    if(rx.size()<=8)continue;
    int j=remove1(rx);place(ry,j,w);
   }else if(op<62){
    int j=remove1(rx),k=remove1(ry);
    place(rx,k,w);place(ry,j,w);
   }else if(op<78){
    int j=remove1(rx);place(rx,j,w);
   }else{
    int i=draw(rx.size()),j=rx[i];rx.erase(rx.begin()+i);
    if(j>50){int b=find(rx.begin(),rx.end(),j-50)-rx.begin()+1;rx.insert(rx.begin()+b+draw(rx.size()+1-b),j);}
    else{int b=find(rx.begin(),rx.end(),j+50)-rx.begin();rx.insert(rx.begin()+draw(b+1),j);}
   }
   swap(rs[x],rx);swap(rs[y],ry);
   auto res=assess(rs);
   if(res.bad<best.bad-1e-9||(abs(res.bad-best.bad)<1e-9&&res.soft<best.soft)){win=rs;best=res;}
   if(res.total(w)<=cur.total(w)||unit()<exp((cur.total(w)-res.total(w))/temp))cur=res;
   else{swap(rs[x],rx);swap(rs[y],ry);}
  }
 }
 return win;
}
int main(int argc,char**argv){
 int id,K,steps=stoi(argv[1]);arm=stoi(argv[2]);
 while(cin>>id>>K){
  Plan base(K);
  for(auto &r:base){int n;cin>>n;r.resize(n);for(int &j:r)cin>>j;}
  for(auto &r:km)for(double &v:r)cin>>v;
  for(auto &r:cal)for(double &v:r)cin>>v;
  for(auto &r:orig)for(double &v:r)cin>>v;
  for(auto &r:a)for(double &v:r)cin>>v;
  int flag=arm;arm=0;for(auto&r:base)eval(r,true);arm=flag;
  auto win=improve(base,261212+id+1000*(argc>3?stoi(argv[3]):0),steps);Cost res=assess(win);
  cout<<id<<" "<<res.bad<<" "<<res.soft;
  for(auto &r:win){cout<<" "<<r.size();for(auto j:r)cout<<" "<<j;}
  cout<<endl;
 }
}
