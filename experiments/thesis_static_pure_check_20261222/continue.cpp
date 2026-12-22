// Independent search driver over unresolved two-way partitions. Reuses bounded oracle.
#define SUBSET_ORACLE_ONLY
#include "cut.cpp"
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
        for(int limit:{10000,60000,500000,3000000,10000000}){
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
                auto it=remove_if(pool.begin(),pool.end(),[&](M m){return (m&a)==a||(m&a)==0;});
                pool.erase(it,pool.end());j=0;
            }
            if(pool.empty()||work>=budget)break;
        }
        cout<<id<<" "<<n<<" "<<work<<" "<<pool.size()<<" "<<cuts.size();
        for(M m:cuts)cout<<" "<<m;
        cout<<endl;
    }
}
