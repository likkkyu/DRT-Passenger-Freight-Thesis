// Try all remaining full manifests with the original first-pick departure rule.
// Real travel in minutes. Retain explicit witnesses and mark budget exits.
#include <cmath>
#include <iostream>
#include <iomanip>
#include <algorithm>
#include <cassert>
#include <random>
#include <vector>
using namespace std;
using M=unsigned;
int n,tag,stamp=0;
double l[60],h[60],d[60][60];
long long visits,stop;
int ct(M v){return __builtin_ctz(v);}
struct Entry{unsigned long long key; int stamp;double t,dep,drive;};
Entry memo[1<<18];
using R=vector<int>;
R path,win;
double best;
bool abandon;
const double eps=1e-8;
void rec(M un,M car,int prev,double t,double dep,double drive){
    if(++visits>stop){abandon=true;return;}
    if(t+d[prev][0]>min(dep+180.,960.)+eps||drive+d[prev][0]>=best)return;
    if(!un&&!car){win=path;best=drive+d[prev][0];return;}
    unsigned long long key=(((unsigned long long)un<<24)|car)*64+prev;
    auto &z=memo[(key*11400714819323198485ull)>>(64-18)];
    if(z.stamp==stamp&&z.key==key&&z.t<=t&&z.dep>=dep&&z.drive<=drive)return;
    z={key,stamp,t,dep,drive};
    int avail[60],len=0,m=__builtin_popcount(car);
    for(M k=un|car;k;k&=k-1){
        int a=ct(k)+1;
        double ready=t;
        int source=prev;
        if(un>>(a-1)&1){
            ready=max(l[a],t+d[prev][a]);
            if(ready>h[a]+eps)return;
            if(m<6)avail[len++]=a;
            ready+=3;source=a;
        }else avail[len++]=a+n;
        int b=a+n;
        ready=max(l[b],ready+d[source][b]);
        if(ready>h[b]+eps||ready+3+d[b][0]>min(dep+180.,960.)+eps)return;
    }
    int pending[60],size=0;
    for(M k=un;k;k&=k-1)pending[size++]=ct(k)+1;
    for(M k=un|car;k;k&=k-1)pending[size++]=ct(k)+1+n;
    double lb=0,back=1e8;
    for(int x=0;x<size;x++){
        int a=pending[x];
        if(a>n)back=min(back,d[a][0]);
        double cheap=d[prev][a];
        for(int j=0;j<size;j++)if(x!=j&&pending[j]!=a+n)cheap=min(cheap,d[pending[j]][a]);
        lb+=cheap;
    }
    if(drive+lb+back>best+eps||t+lb+back+3*size>min(dep+180.,960.)+eps)return;
    sort(avail,avail+len,[&](int a,int b){return d[prev][a]+.16*h[a]<d[prev][b]+.16*h[b];});
    for(int j=0;j<len&&!abandon;j++){
        int a=avail[j];
        M bit=1u<<((a-1)%n);
        path.push_back(a);
        rec(un&~bit,car^bit,a,max(l[a],t+d[prev][a])+3,dep,drive+d[prev][a]);
        path.pop_back();
    }
}
R solve(M m,double &cost){
    best=1e10;win.clear();++stamp;
    for(M k=m;k&&!abandon;k&=k-1){
        int a=ct(k)+1;
        double t=max(600.,l[a]-d[0][a]);
        path={a};
        if(t+d[0][a]<=h[a]+eps)rec(m^(k&-k),k&-k,a,t+d[0][a]+3,t,d[0][a]);
    }
    cost=best;
    return win;
}
int main(){
    int count;
    while(cin>>tag>>n>>count>>stop){
        for(int i=0;i<=n*2;i++)cin>>l[i]>>h[i];
        for(int i=0;i<=n*2;i++)for(int j=0;j<=n*2;j++)cin>>d[i][j];
        M all=(1u<<n)-1;
        vector<char> bad(all+1);
        for(int j=0;j<count;j++){M a;cin>>a;bad[a]=1;}
        for(int v=0;v<n;v++)for(M m=0;m<=all;m++)if(m>>v&1)bad[m]|=bad[m^(1u<<v)];
        vector<M> opts;
        for(M m=0;m<=all/2;m++)if(!bad[m]&&!bad[all^m])opts.push_back(m);
        mt19937 g(26122301+tag);shuffle(opts.begin(),opts.end(),g);
        visits=0;int tested=0,possible=0;
        double dist=1e10;
        R x,y;abandon=false;
        for(M m:opts){
            M a=m,b=all^m;
            if(__builtin_popcount(a)>__builtin_popcount(b))swap(a,b);
            if(__builtin_popcount(a)<4){tested++;continue;}
            double t,u;
            auto r=solve(b,t);
            if(!r.empty()&&!abandon){
                auto s=solve(a,u);
                if(!s.empty()){
                    possible++;
                    if(t+u<dist){dist=t+u;x=r;y=s;}
                }
            }
            if(abandon)break;
            tested++;
        }
        cout<<tag<<" "<<opts.size()<<" "<<tested<<" "<<possible<<" "<<visits<<" "<<setprecision(16)<<dist/2.4;
        for(auto &p:{x,y}){cout<<" "<<p.size();for(auto j:p)cout<<" "<<j;}
        cout<<endl;
    }
}
