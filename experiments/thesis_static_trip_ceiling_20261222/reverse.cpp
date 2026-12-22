// Different check: try to serve with strictly fewer late parcels.
// Work backward in minutes. Every delivery must either meet its deadline
// or use one allowance. Relax bounds by a small amount for roundoff.
#include <algorithm>
#include <vector>
#include <cassert>
#include <iostream>
#include <unordered_map>
using namespace std;
const double E=2.e-8;
struct Label{int left;double length,start;};
struct Visit{int type,persons,mass,order;double early,due,fixed;};
struct Back{
    int n,mode,goal;
    double dist[26][26],t0,t1,km;
    Visit stop[26];
    int block[26];
    unordered_map<long long,vector<Label>> history;
    long long calls;
    bool feasible(int rest,int follow,double upper,int count,double len,int seats,int mass,int num){
        ++calls;
        if(upper<t0+dist[0][follow]*2.4-E || len+dist[0][follow]>km+E)return false;
        if(!rest)return true;
        // Every unvisited predecessor must still be able to reach follow
        // even if it takes a direct trip there. Use only lower bounds.
        if(upper<t0+3*__builtin_popcount(unsigned(rest))+dist[0][follow]*2.4-E)return false;
        for(int k=rest;k;k&=k-1){
            int v=__builtin_ctz(k);
            double ready=stop[v].persons?stop[v].fixed:stop[v].early;
            if(ready+3+dist[v][follow]*2.4>upper+E)return false;
        }
        long long key=rest*32LL+follow;
        auto &seen=history[key];
        for(auto p:seen)if(p.start>=upper && p.length<=len && p.left>=count)return false;
        seen.push_back({count,len,upper});
        int scan=rest;
        while(scan){
            int v=__builtin_ctz(scan);scan&=scan-1;
            if(block[v]&rest)continue;
            auto a=stop[v];
            int h=seats-a.persons,f=mass-a.mass,q=num-a.type;
            if(q>6||h>15||f>20||q<0||h<0||f<0)continue;
            double t=upper-dist[v][follow]*2.4-3;
            if(a.persons){
                if(t<a.fixed-E)continue;
                t=a.fixed;
            }else if(a.type==1)t=min(t,a.due+E);
            else if(mode<2)t=min(t,a.fixed+E);
            if(t<a.early-E)continue;
            double length=len+(mode==2?0.:dist[v][follow]);
            int next=rest^(1<<v);
            if(!a.persons && a.type<0 && t>a.due+E){
                if(feasible(next,v,a.due+E,count,length,h,f,q))return true;
                if(!count)continue;
                if(feasible(next,v,t,count-1,length,h,f,q))return true;
            }else if(feasible(next,v,t,count,length,h,f,q))return true;
        }
        return false;
    }
    void run(){
        int goals[3];double ret,orig;
        cin>>t0>>ret>>orig;
        for(int &i:goals)cin>>i;
        for(int i=1;i<=n;i++){
            auto &a=stop[i];
            cin>>a.type>>a.persons>>a.mass>>a.order>>a.early>>a.due>>a.fixed;
        }
        for(int i=0;i<=n;i++)for(int j=0;j<=n;j++)cin>>dist[i][j];
        assert(cin && n<26);
        for(mode=0;mode<3;mode++){
            goal=goals[mode]-1;
            calls=0;history.clear();
            t1=mode==2?min(t0+180,960.):ret;
            km=mode==2?1e10:orig;
            for(int i=1;i<=n;i++){
                auto core=[&](int k){return stop[k].persons!=0 || (mode==0 && stop[k].type==1);};
                block[i]=0;
                for(int j=i+1;j<=n;j++){
                    if(stop[i].order==stop[j].order || (core(i)&&core(j)))block[i]|=1<<j;
                }
            }
            bool better=goal>=0 && feasible((1<<(n+1))-2,0,t1,goal,0.,0,0,0);
            cout<<better<<' '<<calls<<' ';
        }
        cout<<'\n';
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    Back b;
    while(cin>>b.n)b.run();
}
