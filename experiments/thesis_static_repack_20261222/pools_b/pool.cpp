#include <map>
// Diagnostic feasibility search for cargo-only trips, paired insert/remove with hard windows.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <random>
#include <vector>
#include <cassert>
using namespace std;
using Path=vector<int>;
using Plan=vector<Path>;
int N; double d[401][401],lo[401],hi[401];
int weight[401],k;
long long calls;
mt19937 gen;
int pick(int n){assert(n>0);return gen()%n;}
double u(){return gen()/4294967296.0;}
struct Val{double dist,wait,t;};
Val assess(const Path &p){
    calls++;
    if(p.empty())return {0,0,0};
    double latest=960,z=600,km=0,w=0,raw=0;
    int b=0,load=0,m=0;
    for(int a:p){
        km+=d[b][a];z+=2.4*d[b][a];
        raw+=2.4*d[b][a];latest=min(latest,hi[a]-raw);raw+=3;
        if(z>hi[a]+1e-10)return {-1,0,0};
        w+=max(0.,lo[a]-z);z=max(z,lo[a])+3;
        m+=(a<=N?1:-1);load+=weight[a];b=a;
        if(load>20||m>6)return {-1,0,0};
    }
    km+=d[b][0];z+=2.4*d[b][0];
    raw+=2.4*d[b][0];
    if(z>960+1e-10||latest<600-1e-10||max(raw,z-latest)>180+1e-10)return {-1,0,0};
    return {km,min(w,max(0.,z-latest-raw)),max(raw,z-latest)};
}
struct Move{double c=1e7;int r=-1,x,y,id;};
void put(Plan &p,Move m){
    Path &q=p[m.r]; q.insert(q.begin()+m.x,m.id);q.insert(q.begin()+m.y,m.id+N);
}
bool better(double a,double b){return a<b-1e-10;}
struct State{Plan p;Path missed;double cost;};
double score(const State &s){
    double v=150*s.missed.size();
    for(const auto &p:s.p){
        auto b=assess(p);if(b.dist<0)return 1e10;
        v+=b.dist+80*max(0,4-(int)p.size()/2);
    }
    return v;
}
void rebuild(State &s){
    // All intermediate routes must pass the same deterministic clock.
    double tw=u()*.36,noise=u()*.36,urg=u()*.05;
    bool regret=pick(5)!=0;
    while(!s.missed.empty()){
        Move m;double key=1e15;
        vector<Val> before;for(auto &p:s.p)before.push_back(assess(p));
        for(int id:s.missed){
            Move first,second;
            for(int r=0;r<k;r++){
                const auto &p=s.p[r];
                int n=p.size();
                // min 6 minutes per order.
                if(n>=58)continue;
                Move best;
                Path q(n+2);
                for(int x=0;x<=n;x++){
                    if(x>0&&lo[p[x-1]]+3+d[p[x-1]][id]*2.4>hi[id]+1e-10)continue;
                    if(x<n&&lo[id]+3+d[id][p[x]]*2.4>hi[p[x]]+1e-10)continue;
                    copy(p.begin(),p.begin()+x,q.begin());q[x]=id;q[x+1]=id+N;
                    copy(p.begin()+x,p.end(),q.begin()+x+2);
                    for(int y=x+1;y<=n+1;y++){
                        if(y!=x+1)swap(q[y],q[y-1]);
                        auto a=assess(q);
                        if(a.dist<0)continue;
                        double c=a.dist-before[r].dist+tw*(a.t-before[r].t)/2.4;
                        c+=noise*(u()-.5)*max(2.,abs(c));
                        if(n<8)c-=23;
                        if(c<best.c)best={c,r,x,y,id};
                    }
                }
                if(best.c<first.c){second=first;first=best;}else if(best.c<second.c)second=best;
            }
            if(first.r<0)continue;
            double z=urg*(hi[id]-600)+first.c;
            if(regret)z-=min(55.,second.c-first.c)*(1.1+u());
            else z=u()*80+urg*(hi[id]-600);
            if(z<key){key=z;m=first;}
        }
        if(m.r<0)break;
        put(s.p,m);
        s.missed.erase(find(s.missed.begin(),s.missed.end(),m.id));
    }
    s.cost=score(s);
}
void destroy(State &s,int a){
    auto eraseId=[&](int id){
        for(auto &p:s.p){
            auto pos=find(p.begin(),p.end(),id);
            if(pos!=p.end()){
                p.erase(pos);p.erase(find(p.begin(),p.end(),id+N));s.missed.push_back(id);
                // Earlier departure after removal may make a trip too long.
                if(assess(p).dist<0){
                    for(int z:p)if(z<=N)s.missed.push_back(z);
                    p.clear();
                }
                return;
            }
        }
    };
    int mode=pick(5);
    if(mode==4&&pick(4)==0){
        int j=pick(k);for(int z:s.p[j])if(z<=N)s.missed.push_back(z);s.p[j].clear();
    }
    int base=s.missed.empty()?0:s.missed[pick(s.missed.size())];
    while(a--){
        double best=-1e15;int id=0;
        for(auto &p:s.p) for(int z:p)if(z<=N){
            double c=u();
            if(mode<=1&&base)c-=.18*(d[z][base]+d[z+N][base+N])+.018*abs(lo[z]-lo[base]);
            if(mode==2)c+=.1*d[z][z+N];
            if(c>best){best=c;id=z;}
        }
        if(!id)break;
        eraseId(id);if(!base||pick(3)==0)base=id;
    }
}
int main(){
    int seed,n,steps;cout<<setprecision(16);
    while(cin>>N>>seed>>n>>k>>steps){
        assert(n>=4*k && k>0);
        calls=0;gen.seed(seed);Path ids;
        for(int i=0;i<n;i++){int a;cin>>a;ids.push_back(a);}
        for(int i=0;i<=2*N;i++)cin>>lo[i]>>hi[i]>>weight[i];
        for(int a=0;a<=2*N;++a)for(int b=0;b<=2*N;++b)cin>>d[a][b];
        int nr;cin>>nr;Plan initial(nr);
        for(auto &r:initial){int l;cin>>l;r.resize(l);for(int &z:r)cin>>z;}
        map<Path,pair<double,Path>> pool; State best{Plan(k),ids,1e15},now=best;
        double bestD=1e12;int when=-1;Plan found;
        for(int i=0;i<steps;i++){
            State cand;
            if(i%75==0){
                cand=State{Plan(k),ids,1e15};
                if(nr>=k&&i%150==0){
                    Plan a=initial;
                    if(i)shuffle(a.begin(),a.end(),gen);
                    cand.missed.clear();
                    for(int j=0;j<nr;j++){
                        if(j<k)cand.p[j]=a[j];
                        else for(int z:a[j])if(z<=N)cand.missed.push_back(z);
                    }
                }
            }else{
                cand=(pick(10)==0?best:now);
                destroy(cand,1+pick(min(n,7)));
            }
            rebuild(cand);
            for(auto &p:cand.p)if(p.size()>=8){
                Path key;double km=0;int prev=0;
                for(int a:p){if(a<=N)key.push_back(a);km+=d[prev][a];prev=a;}
                km+=d[prev][0];sort(key.begin(),key.end());
                auto it=pool.find(key);
                if(it==pool.end()||km<it->second.first)pool[key]={km,p};
            }
            if(better(cand.cost,best.cost))best=cand;
            if(cand.cost<1e9){
                if(cand.missed.empty()&&all_of(cand.p.begin(),cand.p.end(),[](auto &v){return v.size()>=8;})){
                    if(cand.cost<bestD){found=cand.p;bestD=cand.cost;when=i;}
                }
                if(i%75==0||cand.cost<=now.cost+1e-10||u()<exp((now.cost-cand.cost)/(12.-(i%75)*.147)))now=cand;
            }
        }
        cout<<calls<<" "<<when<<" "<<bestD<<" "<<best.missed.size()<<" "<<found.size();
        for(auto &p:found){cout<<" "<<p.size();for(int z:p)cout<<" "<<z;}
        cout<<" "<<pool.size();
        for(auto &it:pool){auto &p=it.second.second;cout<<" "<<p.size();for(int a:p)cout<<" "<<a;}
        cout<<endl;
    }
}
