// Independent simultaneous check of infeasible subsets and two-colour coverage.
// Search in reverse chronological order, from last drop-off to first pickup.
// Original hours converted to seconds from 10:00 by driver. Extra 0.0001 s slack.
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <vector>
#include <iostream>
#include <cassert>
#include <cstdint>
using namespace std;
using U=uint64_t;
int N;
double from[50],upto[50],d[51][51];
long long visits;
const double shift=21600.,svc=180.,duration=10800.,tol=.0001;
int low(U m){return __builtin_ctzll(m);}
bool possible(U pending,U hold,int last,double latest,double lengths,double earliestEnd){
    visits++;
    // latest is the latest possible service start at the previously scheduled stop.
    // lengths includes all service and movement in the suffix, no waiting.
    // earliestEnd is its earliest possible return for any arrival at that stop.
    if(!pending&&!hold)return latest>=d[last][0]-tol&&lengths+d[last][0]<=duration+tol&&
        earliestEnd<=duration+latest-d[last][0]+tol;
    U avail=hold;
    if(__builtin_popcountll(hold)<6)avail|=pending;
    // necessary bounds for all unvisited nodes using shortcut to last
    double inbound=0,outbound=0,baseMin=1e20;
    U left=pending|hold|(pending>>N);
    int count=__builtin_popcountll(left);
    for(U m=left;m;m&=m-1){
        int a=low(m)+1;
        double t=min(upto[a],latest-svc-d[a][last]);
        if(t<from[a]-tol||t<d[0][a]-tol)return false;
        if(a>N){
            int b=a-N;
            if(t<from[b]+svc+d[b][a]-tol)return false;
        }
        double in=a>N?1e20:d[0][a],out=d[a][last];
        if(a<=N)baseMin=min(baseMin,d[0][a]);
        for(U j=left;j;j&=j-1){
            int b=low(j)+1;
            if(a==b)continue;
            if(b!=a+N)in=min(in,d[b][a]);
            if(a!=b+N)out=min(out,d[a][b]);
        }
        inbound+=in;outbound+=out;
    }
    double lb=svc*count+max(inbound,outbound+baseMin);
    if(lb>latest+tol||lengths+lb>duration+tol||earliestEnd-latest+lb>duration+tol)return false;
    while(avail){
        int b=low(avail)+1;
        U bit=(avail&-avail);
        avail^=bit;
        double dt=d[b][last]+svc;
        double nextEnd=max(earliestEnd,from[b]+dt+lengths);
        double prior=min(upto[b],latest-dt);
        if(possible(pending&~bit,b>N?hold|(bit>>N):hold^bit,b,prior,lengths+dt,nextEnd))return true;
    }
    return false;
}
int main(){
    int id,c;
    while(cin>>id>>N>>c){
        for(int i=0;i<=2*N;i++){
            double x,y;cin>>x>>y>>from[i]>>upto[i];
            static double X[51],Y[51];X[i]=x;Y[i]=y;
            for(int j=0;j<=i;j++)d[i][j]=d[j][i]=hypot(x-X[j],y-Y[j])*1440.;
        }
        U mask=(U(1)<<N)-1;
        vector<unsigned char> impossible(mask+1);
        visits=0;
        for(int j=0;j<c;j++){
            U a;cin>>a;
            if(!a||a>mask)return 4;
            if(possible(a<<N,0,0,shift,0,0)){
                cerr<<"Counterexample to cut "<<j<<" "<<a<<endl;return 2;
            }
            impossible[a]=1;
            if(j%100==99)cerr<<id<<" "<<j+1<<" "<<visits<<endl;
        }
        for(U m=1;m<=mask;m++){
            for(U a=m;a&&!impossible[m];a&=a-1)impossible[m]=impossible[m^(a&-a)];
        }
        int open=0;
        for(U m=0;m<=mask/2;m++)open+=!impossible[m]&&!impossible[mask^m];
        cout<<id<<" "<<c<<" "<<visits<<" "<<open<<endl;
    }
}
