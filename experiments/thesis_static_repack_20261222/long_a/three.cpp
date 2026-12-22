// Search for two cargo tours. Violations may enter the search, never the accepted routes.
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <random>
#include <vector>
using namespace std;
using Route=vector<int>;
using Plan=vector<Route>;
mt19937 g;
double tw[201],endtw[201],km[201][201];
int wt[201],freeStart;
long long calls;
double u(){return g()/4294967296.;}
struct Value {double viol,dist;double eval(double w){return dist*w+viol;}};
Value assess(const Route &r){
    ++calls;
    if(r.empty())return {0,0};
    double d=freeStart?600.:max(600.,tw[r[0]]-km[0][r[0]]*2.4);
    int m=0,h=0,a=0;
    double dist=0,raw=0,t=d,v=0,latest=(freeStart?960:d);
    for(int b:r){
        dist+=km[a][b];
        raw+=km[a][b]*2.4;
        t=max(t+km[a][b]*2.4,tw[b]);
        v+=max(0.,t-endtw[b]);
        latest=min(latest,endtw[b]-raw);
        t+=3;raw+=3;
        m+=(b>100?-1:1);
        h+=wt[b];
        v+=max(0,m-6)*4+max(0,h-20)*4;
        a=b;
    }
    t+=km[a][0]*2.4;dist+=km[a][0];raw+=km[a][0]*2.4;
    return {v+max({0.,t-960.,t-latest-180.,raw-180.}),dist};
}
double value(Plan &p,double w){
    double s=0;
    for(auto &r:p)s+=assess(r).eval(w)+max(0,4-int(r.size()/2))*30.;
    return s;
}
void refill(Plan &p,Route removed,double noise,double w){
    shuffle(removed.begin(),removed.end(),g);
    for(int b:removed){
        double best=1e30;
        int chosen=0;
        Route save;
        for(int j=0;j<3;j++){
            auto &r=p[j];
            int l=r.size();
            double prev=assess(r).eval(w);
            for(int i=0;i<=l;i++){
                Route q=r;
                q.insert(q.begin()+i,b);
                q.insert(q.begin()+i+1,b+100);
                for(int z=i+1;z<=l+1;z++){
                    if(z>i+1)swap(q[z],q[z-1]);
                    double a=assess(q).eval(w)-prev+u()*noise;
                    if(a<best){best=a;save=q;chosen=j;}
                }
            }
        }
        p[chosen]=save;
    }
}
int main(){
    int n,seed,steps;
    while(cin>>seed>>n>>steps>>freeStart){
        g.seed(seed);
        Route ids(n);
        for(int &z:ids)cin>>z;
        for(int i=0;i<=200;i++)cin>>tw[i]>>endtw[i]>>wt[i];
        for(auto &r:km)for(auto &x:r)cin>>x;
        double best=1e30;Plan win,cur;int it=-1;
        for(int i=0;i<steps&&best>1e-10;i++){
            Plan cand(3);
            Route removed;
            double warm=1.-(i%1800)/1800.;
            double w=.02+.25*warm;
            if(i%1800==0)removed=ids;
            else{
                cand=cur;
                if(i%1800==900&&u()<.6)cand=win;
                int count=1+g()%5;
                shuffle(ids.begin(),ids.end(),g);
                removed.assign(ids.begin(),ids.begin()+count);
                for(int b:removed)for(auto &r:cand){
                    auto at=find(r.begin(),r.end(),b);
                    if(at==r.end())continue;
                    r.erase(at);
                    r.erase(find(r.begin(),r.end(),b+100));
                }
            }
            refill(cand,removed,warm*u()*8,w);
            double v=value(cand,0.);
            if(v<best){best=v;win=cand;it=i;}
            if(i%1800==0||u()<exp((value(cur,w)-value(cand,w))/(.01+warm*6)))cur=cand;
        }
        cout<<setprecision(16)<<best<<" "<<calls<<" "<<it;
        for(auto &r:win){cout<<" "<<r.size();for(int b:r)cout<<" "<<b;}
        cout<<endl;
    }
}
