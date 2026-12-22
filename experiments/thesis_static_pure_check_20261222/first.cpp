// Independent subset feasibility check under locked earliest-first dispatch, in seconds.
// Earliest arrival dominates any later arrival after serving the same stops with
// the same first and last stops. No distance constraints or shortest-path objective.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>
using namespace std;
using U=unsigned long long;
using M=unsigned;
int n,sid;
long long calls,maxcalls;
double limit,lo[52],hi[52],km[52][52];
struct Table{U id;int mark;double tm;};
Table seen[1<<18];
const double e=.0001;
int nextId(U a){return __builtin_ctzll(a)+1;}
int ok(U left,int v,double tm){
    if(++calls>maxcalls)return 2;
    if(tm+km[v][0]>limit+e)return 0;
    if(!left)return 1;
    U code=left*64+v;
    Table &slot=seen[(code*14029467366897019727ull)>>(64-18)];
    if(slot.mark==sid&&slot.id==code&&slot.tm<=tm)return 0;
    slot={code,sid,tm};
    U a=left&((1ull<<n)-1),b=(left>>n)^a;
    U possible=(b<<n)|(__builtin_popcountll(b)<6?a:0);
    // For a deadline to hold, all stops with that or earlier deadlines must
    // have been reached. Even with zero travel each earlier stop takes 180 s.
    double d[52];
    int i=0;
    for(U z=left;z;z&=z-1){
        int t=nextId(z);
        d[i++]=hi[t];
        double h=max(lo[t],tm+km[v][t]);
        if(h>hi[t]+e||h+180+km[t][0]>limit+e)return 0;
        if(t<=n&&(h+180+km[t][t+n]>hi[t+n]+e||h+360+km[t][t+n]+km[t+n][0]>limit+e))return 0;
    }
    if(tm+180*i>limit+e)return 0;
    sort(d,d+i);
    for(int j=0;j<i;++j)if(tm+180*j>d[j]+e)return 0;
    for(U z=possible;z;z&=z-1){
        int t=nextId(z);
        int ans=ok(left^(z&-z),t,max(lo[t],tm+km[v][t])+180);
        if(ans)return ans;
    }
    return 0;
}
int single(M mask){
    for(M x=mask;x;x&=x-1){
        int p=nextId(x);sid++;
        double start=max(0.,lo[p]-km[0][p]);
        limit=min(21600.,start+10800.);
        int ans=ok((U(mask)<<n)|(mask^(x&-x)),p,start+km[0][p]+180);
        if(ans)return ans;
    }
    return 0;
}
int main(){
    int id,sz;
    while(cin>>id>>n>>sz>>maxcalls){
        double x[52],y[52];
        for(int j=0;j<=2*n;j++){
            cin>>x[j]>>y[j]>>lo[j]>>hi[j];
            for(int k=0;k<=j;k++)km[k][j]=km[j][k]=1440*hypot(x[j]-x[k],y[j]-y[k]);
        }
        M all=(1u<<n)-1;
        vector<char> bad(all+1);
        for(int j=0;j<sz;j++){M a;cin>>a;bad[a]=1;}
        int count=0,checked=0,hit=0;
        calls=0;
        for(M m=1;m<=all;m++)for(M x=m;x&&!bad[m];x&=x-1)bad[m]=bad[m^(x&-x)];
        for(M a=0;a<=all/2;a++)if(!bad[a]&&!bad[all^a]){
            ++count;
            if(calls>maxcalls)continue;
            M v=a,w=all^a;
            if(__builtin_popcount(v)<__builtin_popcount(w))swap(v,w);
            int ans=single(v);
            if(ans==1)ans=single(w);
            if(ans!=2){checked++;hit+=ans;}
        }
        cout<<id<<" "<<count<<" "<<checked<<" "<<hit<<" "<<calls<<endl;
    }
}
