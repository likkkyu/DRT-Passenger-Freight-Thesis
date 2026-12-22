// Extend the archived outward-rounded temporal dominance oracle.
// Process only residual splits. A positive relaxed status requires separate exact validation.
#include "oracle.hpp"
int main(){
    int id,ncut;
    long long budget;
    while(cin>>id>>n>>budget){
        assert(n>=4&&n<25);
        all=(1u<<n)-1;
        for(int i=0;i<=2*n;i++)cin>>L[i]>>H[i];
        for(int i=0;i<=2*n;i++)for(int j=0;j<=2*n;j++)cin>>T[i][j];
        cin>>ncut;
        vector<unsigned char> bad(all+1);
        for(int j=0;j<ncut;++j){M a;cin>>a;bad[a]=1;}
        for(int j=0;j<n;j++)for(M a=0;a<=all;a++)if(a>>j&1)bad[a]|=bad[a^(1<<j)];
        work=0;int left=0,done=0;
        vector<M> maybe;
        for(M a=0;a<=all/2;a++)if(!bad[a]&&!bad[all^a]){
            ++left;
            if(work>=budget)continue;
            M v=a,w=all^a;
            if(pc(v)<pc(w))swap(v,w);
            int ans=oracle(v,40000000);
            if(ans!=0){
                int other=oracle(w,40000000);
                if(other==0)ans=0;
                else if(other==2)ans=2;
            }
            if(ans!=2)done++;
            if(ans==1)maybe.push_back(a);
        }
        cout<<id<<" "<<left<<" "<<done<<" "<<work<<" "<<maybe.size();
        for(M a:maybe)cout<<" "<<a;
        cout<<endl;
    }
}
