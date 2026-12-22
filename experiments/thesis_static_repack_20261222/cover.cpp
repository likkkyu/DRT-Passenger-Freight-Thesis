// Set partition in a finite route pool. One primary column per parcel, one secondary per fixed passenger service.
#include <algorithm>
#include <cmath>
#include <cassert>
#include <vector>
#include <iostream>
#include <tuple>
using namespace std;
using U=unsigned long long;
constexpr int MAX=512;
struct Route{int bus;double km,e,dep,ret;vector<int> goods;vector<double> late;};
struct Plan{
    int k=0,peak=0,f=0;double km=0,e=0;
    vector<int> paths;
    vector<double> times;
};
vector<Route> routes;
int n,nb,len,words;
long long budget,nodes,solutions;
bool stop;
vector<vector<U>> col,ban,memory;
vector<vector<int>> remain;
vector<int> selection;
Plan limit,best,loadbest,freebest;
int overlap(const vector<int>&chosen){
    int ans=0;
    for(int i:chosen)if(routes[i].bus<0){
        int k=0;
        for(int j:chosen)if(routes[j].bus<0&&routes[j].dep<=routes[i].dep&&routes[j].ret+5./60>routes[i].dep+1e-12)++k;
        ans=max(ans,k);
    }
    return ans;
}
Plan make(const vector<int>&v){
    Plan a;
    a.paths=v;
    sort(a.paths.begin(),a.paths.end());
    a.times.assign(n,-1.);
    for(int id:a.paths){
        auto &r=routes[id];
        a.km+=r.km;a.e+=r.e;
        if(r.bus<0)++a.k;else a.f+=(int)r.goods.size()-1;
        for(int t=0;t<(int)r.late.size();t++){
            int j=r.goods[t];assert(a.times[j]<0);
            a.times[j]=r.late[t];
        }
    }
    for(auto t:a.times)assert(t>=0);
    a.peak=overlap(a.paths);
    return a;
}
void update(Plan&b,const Plan&a,bool first){
    auto key=[&](const Plan&p){
        long long km=llround(p.km*1e8);
        return make_tuple(p.k,first?-p.f:km,first?km:-p.f,p.paths);
    };
    if(key(a)<key(b))b=a;
}
void visit(int depth,int trips,double km,double energy){
    if(++nodes>budget){stop=true;return;}
    if(trips>limit.k||km>limit.km+1e-8||energy>limit.e+1e-8)return;
    auto &live=memory[depth];auto &need=remain[depth];
    if(need.empty()){
        solutions++;
        Plan a=make(selection);
        update(freebest,a,false);
        if(a.peak<=limit.peak){
            update(best,a,false);
            update(loadbest,a,true);
        }
        return;
    }
    int chosen=-1,small=len+1;
    for(int g:need){
        int q=0;
        for(int j=0;j<words&&q<small;j++)q+=__builtin_popcountll(live[j]&col[g][j]);
        if(q==0)return;
        if(q<small){small=q;chosen=g;}
    }
    for(int w=0;w<words;w++){
        U options=live[w]&col[chosen][w];
        while(options){
            int i=w*64+__builtin_ctzll(options);options&=options-1;
            auto &r=routes[i];
            if(r.bus<0&&trips==limit.k)continue;
            auto &now=memory[depth+1];
            for(int j=0;j<words;j++)now[j]=live[j]&~ban[i][j];
            auto &other=remain[depth+1];other.clear();
            for(int g:need)if(!(col[g][w]&(1ull<<(i&63))))other.push_back(g);
            selection.push_back(i);
            visit(depth+1,trips+int(r.bus<0),km+r.km,energy+r.e);
            selection.pop_back();
            if(stop)return;
        }
    }
}
void print(const Plan&a){
    cout<<" "<<a.paths.size();
    for(int i:a.paths)cout<<" "<<i;
}
void solve(const Plan&cap,bool share){
    limit=best=loadbest=freebest=cap;
    nodes=solutions=0;stop=false;
    auto &live=memory[0];fill(live.begin(),live.end(),0ull);
    for(int i=0;i<len;++i){
        auto &r=routes[i];if(!share&&r.bus>=0)continue;
        bool ok=true;
        for(int j=0;j<(int)r.late.size();j++)if(r.late[j]>cap.times[r.goods[j]]+1e-8)ok=false;
        if(ok)live[i/64]|=1ull<<(i%64);
    }
    visit(0,0,0.,0.);
    cout<<nodes<<" "<<solutions<<" "<<stop;
    print(best);print(loadbest);print(freebest);cout<<endl;
}
int main(){
    int start;
    while(cin>>n>>nb>>len>>start>>budget){
        assert(n>0&&n<MAX&&len>0);
        words=(len+63)/64;
        routes.clear();routes.resize(len);col.assign(n+nb,vector<U>(words));
        ban.assign(len,vector<U>(words));memory.assign(n+1,vector<U>(words));
        remain.assign(n+1,{});for(int j=0;j<n;j++)remain[0].push_back(j);
        for(int i=0;i<len;i++){
            auto &r=routes[i];int h;
            cin>>r.bus>>r.km>>r.e>>r.dep>>r.ret>>h;
            assert(h>=1&&r.km>=-1e-8&&r.e>=-1e-8);
            r.goods.resize(h);r.late.resize(h);
            for(int j=0;j<h;++j)cin>>r.goods[j]>>r.late[j];
            if(r.bus>=0)r.goods.push_back(n+r.bus);
            for(int g:r.goods)col[g][i/64]|=1ull<<(i%64);
        }
        for(int i=0;i<len;i++)for(int g:routes[i].goods)for(int j=0;j<words;j++)ban[i][j]|=col[g][j];
        vector<int> base;
        for(int j=0;j<start;j++)base.push_back(j);
        Plan init=make(base);
        solve(init,false);Plan pure=best;
        solve(init,true);
        solve(pure,true);
    }
}
