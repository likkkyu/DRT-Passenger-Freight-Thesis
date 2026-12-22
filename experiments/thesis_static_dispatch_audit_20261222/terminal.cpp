// Exhaustive audit of the stored cargo-only route bank. No changes to policy.
// Fixed n=50 protocol. Enumerate every allowed route sequence below reference K,
// and replay the archived post-insertion logic for terminal and early-stop cases.
#include <iostream>
#include <string>
#include <vector>
#include <map>
#include <unordered_map>
#include <unordered_set>
#include <cmath>
#include <algorithm>
#include <cassert>
using namespace std;
using Mask=unsigned long long;
Mask bit(int a){return 1ULL<<((a-1)%50+1);}
struct Route{
    string path;
    double energy=0,delay=0;
    Mask goods=0,late=0;
};
struct Audit{
    double d[101][101],lo[101],hi[101],weight[101],en,fee;
    vector<string> bank;
    vector<int> order;
    int scene,K;
    Mask must,due;
    unordered_map<string,vector<Route>> memo;
    unordered_map<Mask,vector<Route>> choices;
    using Plan=vector<Route>;
    long long all[2]={},wins[2]={};
    bool route(const string &path,Route& r)const{
        int prev=0,count=0;
        double start=max(10.,lo[int(path[0])]-d[0][int(path[0])]/25.);
        double t=start,load=0;
        for(int x:path){
            auto km=d[prev][x];
            r.energy+=km*.18*(1+load*20/10000);
            auto arrival=t+km/25.;
            t=max(lo[x],arrival);
            if(x<=50){
                if(t>hi[x]+1e-4)return false;
                r.goods|=bit(x);
                ++count;
            }else{
                if(arrival>hi[x]+1e-4)r.late|=bit(x);
                r.delay+=max(0.,arrival-hi[x])*60;
                --count;
            }
            load+=weight[x];
            t+=.05;
            if(count>6 || load>1+1e-4 || t>16+1e-4)return false;
            prev=x;
        }
        double end=t+d[prev][0]/25.;
        if(end>16+1e-4 || end-start>3+1e-4)return false;
        r.energy+=d[prev][0]*.18*(1+load*20/10000);
        r.path=path;
        return true;
    }
    const vector<Route>& options(Mask used){
        auto it=choices.try_emplace(used);
        auto &out=it.first->second;
        if(it.second){
            unordered_set<string> seen;
            for(const auto& source:bank){
                string z;
                for(int a:source)if(!(bit(a)&used))z+=char(a);
                Route r;
                if(z.size()>=8 && seen.insert(z).second && route(z,r))out.push_back(r);
            }
        }
        return out;
    }
    const vector<Route>& inserts(const string& path,int k){
        string key=path+char(k);
        auto it=memo.try_emplace(key);
        auto &out=it.first->second;
        if(it.second){
            int n=path.size();
            for(int i=0;i<=n;++i){
                string p=path;
                p.insert(i,1,char(k));
                for(int j=i+1;j<=n+1;++j){
                    string q=p;
                    q.insert(j,1,char(k+50));
                    Route r;
                    if(route(q,r))out.push_back(r);
                }
            }
        }
        return out;
    }
    // Persist original route, pickup and delivery enumeration order on ties.
    bool finish(Mask used,Plan z){
        for(auto k:order){
            if(used&bit(k))continue;
            double best=1e99;
            int pos=-1;
            Route choice;
            for(int j=0;j<int(z.size());++j){
                for(auto& r:inserts(z[j].path,k)){
                    double energy=0,t=0;
                    int served=0;
                    for(int u=0;u<int(z.size());++u){
                        auto& q=(u==j?r:z[u]);
                        energy+=q.energy;
                        t+=q.delay;
                        served+=q.path.size()/2;
                    }
                    double delay=min(t,30.)*.06+max(0.,min(t,60.)-30.)*.18+max(0.,t-60.)*.36;
                    double score=energy/en+2.5*(delay/fee)+60.*z.size()/180.+575.*(50-served);
                    if(score<best){best=score;choice=r;pos=j;}
                }
            }
            if(pos<0){
                if(must&bit(k))return false;
            }else{
                if(choice.late&due)return false;
                z[pos]=choice;
                used|=bit(k);
            }
        }
        return (used&must)==must;
    }
    void walk(Mask shared,Mask used,Plan& z){
        const auto& more=options(used);
        if(!z.empty() || (used&must)==must){
            int optional=!more.empty();
            ++all[optional];
            if(finish(used,z)){
                ++wins[optional];
                cout<<"W "<<scene<<" "<<optional<<" "<<shared;
                for(auto& a:z){
                    cout<<" ";
                    for(int u:a.path)cout<<u<<",";
                }
                cout<<"\n";
            }
        }
        if(int(z.size())+1<K){
            for(auto& q:more){
                if(q.late&due)continue;
                z.push_back(q);
                walk(shared,used|q.goods,z);
                z.pop_back();
            }
        }
    }
    void solve(){
        int n,h;
        cin>>K>>must>>due>>en>>fee;
        for(auto& row:d)for(double& x:row)cin>>x;
        for(int j=1;j<=100;++j)cin>>lo[j]>>hi[j]>>weight[j];
        cin>>n;
        order.resize(n);
        for(int &a:order)cin>>a;
        cin>>n;
        while(n--){
            cin>>h;
            string v;
            while(h--){int u;cin>>u;v+=char(u);}
            bank.push_back(v);
        }
        cin>>n;
        Plan z;
        while(n--){
            Mask g;cin>>g;
            walk(g,g,z);
        }
        cout<<"C "<<scene<<" "<<all[0]<<" "<<all[1]<<" "<<wins[0]<<" "<<wins[1]<<" "<<memo.size()<<"\n";
    }
};
int main(){
    ios_base::sync_with_stdio(false);
    cin.tie(nullptr);
    int i;
    while(cin>>i){
        Audit a;
        a.scene=i;a.solve();
        assert(!cin.fail());
    }
}
