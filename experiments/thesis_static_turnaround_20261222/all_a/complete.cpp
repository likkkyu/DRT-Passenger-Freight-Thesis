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
struct Route{int mask; double duration,delay;int bus;double km,e,dep,ret;vector<int> goods;vector<double> late;};
struct Plan{
    int mask=31; double duration=0,delay=0; int k=0,peak=0,f=0;double km=0,e=0;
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
Plan limit;
const int N=5;
double caps[]={0.,5.,10.,15.,20.,30.,60.,180.};
Plan opt[N][2][2][8],thresholds[N][2];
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
        a.mask&=r.mask;a.duration+=r.duration;a.delay=max(a.delay,r.delay);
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
        if(a.peak>limit.peak)return;
        for(int k:a.paths)cerr<<k<<" ";
        cerr<<"\n";
        int z=0;
        while(z<8&&a.delay>caps[z]+1e-7)z++;
        assert(z<8);
        for(int k=0;k<N;k++)if(a.mask&(1<<k)){
            for(int h=0;h<2;h++){
                if(h==1 && a.duration>limit.duration+1e-7)continue;
                auto &s=thresholds[k][h];
                if(make_pair(a.k,a.delay)<make_pair(s.k,s.delay))s=a;
                else if(a.k==s.k && a.delay==s.delay)update(s,a,false);
                for(int order=0;order<2;order++)update(opt[k][h][order][z],a,order);
            }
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
void solve(const Plan&cap){
    limit=cap;
    for(int k=0;k<N;k++)for(int h=0;h<2;h++){
        thresholds[k][h]=cap;
        for(int order=0;order<2;order++)for(auto &v:opt[k][h][order])v=cap;
    }
    nodes=solutions=0;stop=false;
    auto &live=memory[0];fill(live.begin(),live.end(),0ull);
    for(int i=0;i<len;++i){
        auto &r=routes[i];
        bool ok=true;
        for(int j=0;j<(int)r.late.size();j++)if(r.late[j]>cap.times[r.goods[j]]+1e-8)ok=false;
        if(ok)live[i/64]|=1ull<<(i%64);
    }
    visit(0,0,0.,0.);
    cout<<nodes<<" "<<solutions<<" "<<stop;
    for(int k=0;k<N;k++)for(int h=0;h<2;h++){
        print(thresholds[k][h]);
        for(int order=0;order<2;order++){
            auto &v=opt[k][h][order];
            for(int z=0;z<8;z++){
                if(z>0)update(v[z],v[z-1],order);
                print(v[z]);
            }
        }
    }
    cout<<endl;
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
            cin>>r.mask>>r.duration>>r.delay>>r.bus>>r.km>>r.e>>r.dep>>r.ret>>h;
            assert(h>=1&&r.km>=-1e-8&&r.e>=-1e-8);
            r.goods.resize(h);r.late.resize(h);
            for(int j=0;j<h;++j)cin>>r.goods[j]>>r.late[j];
            if(r.bus>=0)r.goods.push_back(n+r.bus);
            for(int g:r.goods)col[g][i/64]|=1ull<<(i%64);
        }
        for(int i=0;i<len;i++)for(int g:routes[i].goods)for(int j=0;j<words;j++)ban[i][j]|=col[g][j];
        vector<int> base;
        for(int j=0;j<start;j++){int x;cin>>x;assert(x>=0&&x<len&&routes[x].bus<0);base.push_back(x);}
        solve(make(base));
    }
}
