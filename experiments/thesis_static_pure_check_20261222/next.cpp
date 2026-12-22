// Enumerate relaxed single-trip obstructions. Time in 1/1000 minute, outward rounding by driver.
#include <iostream>
#include <vector>
#include <algorithm>
#include <random>
#include <cassert>
#include <array>
using namespace std;
using M=unsigned;
int n,L[64],H[64],T[64][64],nodes,cap;
M all;
long long work;
int pc(M x){return __builtin_popcount(x);}
int pos(M x){return __builtin_ctz(x);}
const int B=180001,END=360001;
struct Info{int u,t,d;}; // no-wait duration, earliest completion, latest departure
Info extend(Info w,int at,int a){
    int u=w.u+T[at][a],t=max(L[a],w.t+T[at][a]);
    if(t>H[a])return {B+1,0,-1};
    return {u+3000,t+3000,min(w.d,H[a]-u)};
}
bool can(Info z,int lb){return z.d>=0&&z.u+lb<=B&&z.t+lb<=min(END,z.d+B);}
struct Candidate{int cost,a; Info w;};
// Within one call, a previously failed prefix at the same physical state
// with no longer run time, no later earliest service and a wider temporal domain
// also excludes a dominated prefix. Collisions only evict a cache slot.
struct Slot{unsigned long long id;int run;Info w;};
Slot tab[1<<17];int serial=0;
int rec(M pick,M aboard,int at,Info w){
    if(++nodes>cap)return 2;
    if(!can(w,T[at][0]))return 0;
    if(!(pick|aboard))return 1;
    unsigned long long id=(((unsigned long long)pick<<24)|aboard)*64+at;
    auto &old=tab[(id*11400714819323198485ull)>>(64-17)];
    if(old.run==serial&&old.id==id&&old.w.u<=w.u&&old.w.t<=w.t&&old.w.d>=w.d)return 0;
    old={id,serial,w};
    Candidate list[32];int count=0;
    // Test earliest possible delivery after shortcutting to each unfinished order.
    long long todo=pick|aboard;
    bool full=pc(aboard)>=6;
    int finalLeg=1000000;
    while(todo){
        int k=pos(todo);todo&=todo-1;
        bool fresh=pick>>k&1;
        int dest=k+n+1,a=fresh?k+1:dest;
        // The integer direct-distance matrix is a lower bound on real distances.
        // Necessary checks use that matrix on shortcuts of a real-valued witness.
        auto z=extend(w,at,a);
        auto end=fresh?extend(z,a,dest):z;
        if(!can(end,T[dest][0]))return 0;
        finalLeg=min(finalLeg,T[dest][0]);
        if(!fresh||!full)list[count++]={T[at][a]*3+H[a]/4+max(0,L[a]-w.t),a,z};
    }
    // Sum of minimum inbound lengths plus a return leg, excluding self-arcs.
    int remain=0;
    int q[64],sz=0;
    for(M v=pick;v;v&=v-1)q[sz++]=pos(v)+1;
    for(M v=pick|aboard;v;v&=v-1)q[sz++]=pos(v)+1+n;
    int prefix=0,by[64];
    int latest=min(w.d+B,END);
    for(int j=0;j<sz;j++){
        int a=q[j],d=T[at][a];
        for(int h=0;h<sz;h++)if(h!=j&&q[h]!=a+n)d=min(d,T[q[h]][a]);
        by[j]=d+3000;
        remain+=d+3000;
    }
    if(!can(w,remain+finalLeg))return 0;
    for(int z=0;z<sz;z++){
        int v=q[z];
        if(H[v]+3000>=latest||w.t+remain<=H[v]+3000)continue;
        prefix=0;
        for(int j=0;j<sz;j++)if(H[q[j]]<=H[v]||q[j]==v-n)prefix+=by[j];
        if(w.t+prefix>H[v]+3000)return 0;
    }
    sort(list,list+count,[](auto a,auto b){return a.cost<b.cost;});
    for(int j=0;j<count;j++){
        auto [_,a,z]=list[j];
        M bit=M(1)<<((a-1)%n);
        int r=rec(pick&~bit,aboard^bit,a,z);
        if(r)return r;
    }
    return 0;
}
int oracle(M s,int limit){
    nodes=0;cap=limit;serial++;
    int res=rec(s,0,0,{0,0,END});
    work+=nodes;return res;
}
int main(){
    int id;long long budget;
    while(cin>>id>>n>>budget){
        assert(n>=4&&n<25);
        all=(1u<<n)-1;
        for(int i=0;i<=2*n;i++)cin>>L[i]>>H[i];
        for(int i=0;i<=2*n;i++)for(int j=0;j<=2*n;j++)cin>>T[i][j];
        mt19937 rng(26122299+id);
        int size;cin>>size;
        vector<M> cuts(size);vector<unsigned char> bad(all+1);
        for(auto &a:cuts){cin>>a;bad[a]=1;}
        for(int j=0;j<n;j++)for(M a=0;a<=all;a++)if(a>>j&1)bad[a]|=bad[a^(1<<j)];
        vector<M> pool;
        for(M a=0;a<=all/2;a++)if(!bad[a]&&!bad[all^a])pool.push_back(a);
        cerr<<"start "<<id<<" "<<pool.size()<<endl;
        work=0;
        for(int limit:{15000,90000,500000,3000000,10000000}){
            shuffle(pool.begin(),pool.end(),rng);
            for(int j=0;j<(int)pool.size()&&work<budget;){
                M a=pool[j],b=all^a;
                if(pc(b)>pc(a))swap(a,b);
                bool ok=oracle(a,limit)==0;
                if(!ok&&oracle(b,limit)==0){swap(a,b);ok=true;}
                if(!ok){j++;continue;}
                if(pool.size()>200){
                    vector<M> opts;
                    for(M m=a;m;m&=m-1)opts.push_back(m&-m);
                    shuffle(opts.begin(),opts.end(),rng);
                    for(M z:opts)if(oracle(a^z,min(limit/2,6000))==0)a^=z;
                }
                cuts.push_back(a);
                auto it=remove_if(pool.begin()+j,pool.end(),[&](M m){return (m&a)==a||(m&a)==0;});
                pool.erase(it,pool.end());
            }
            for(M z:cuts)pool.erase(remove_if(pool.begin(),pool.end(),[&](M m){return (m&z)==z||(m&z)==0;}),pool.end());
            if(pool.empty()||work>=budget)break;
        }
        cout<<id<<" "<<n<<" "<<work<<" "<<pool.size()<<" "<<cuts.size();
        for(M m:cuts)cout<<" "<<m;
        cout<<endl;
    }
}

