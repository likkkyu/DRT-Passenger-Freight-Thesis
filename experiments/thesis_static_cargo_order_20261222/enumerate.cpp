// Local permutation audit only. Events indexed 1..L in original order.
// No discretionary waiting. One branched tree for three nested sets of guards.
#include <cmath>
#include <algorithm>
#include <cstdint>
using std::max;
struct Check{
    static constexpr double eps=1e-12;
    int L,limit,*out;
    const double *d,*p;
    double dep,ret,km,energy;
    int flags=0,pos[32]{};
    int cnt=0,found[3]{},route[32]{},need[32]{};
    double dist(int a,int b){return d[a*(L+1)+b];}
    const double* info(int a){return p+7*(a-1);}
    void visit(int j,int at,uint32_t left,int h,int f,int load,double t,double k,double e,int lost,int mode){
        if(cnt>=limit || lost>=found[mode])return;
        ++cnt;
        const double back=dist(at,0);
        if(t+back/25+(L-j)*.05>ret+eps)return;
        if(k+back>km+1e-10 || e+.18*back>energy+1e-10)mode=2;
        if(lost>=found[mode])return;
        if(!left){
            if(t+back/25>ret+eps || t+back/25>16+eps || t+back/25>dep+3+eps)return;
            for(int r=mode;r<3;++r)if(lost<found[r]){
                found[r]=lost;
                std::copy(route,route+L,out+r*L);
            }
            return;
        }
        // Lower bounds ignore all remaining detours, service and waiting.
        int floor=lost;
        for(auto bits=left;bits;bits&=bits-1){
            int a=__builtin_ctz(bits);auto v=info(a);
            double early=t+dist(at,a)/25;
            if(early>v[6]+eps)return;
            if(v[3]<0 && early>v[1]+eps)++floor;
        }
        if(floor>=found[mode])return;
        for(auto bits=left;bits;bits&=bits-1){
            if(cnt>=limit||floor>=found[mode])return;
            int a=__builtin_ctz(bits);auto v=info(a);
            if(need[a]&left)continue;
            int hp=h+int(v[2]),fp=f+int(v[3]),ld=load+((v[2]+v[3])>0?1:-1);
            if(hp>15||fp>20||ld>6)continue;
            double s=dist(at,a),drive=s/25;
            if(!at && max(10.,v[0]-drive)!=dep)continue;
            double arr=t+drive,b=max(arr,v[0]);
            if(b>v[6]+eps || b+.05>16+eps)continue;
            if(v[2] && b!=v[4])continue;
            if((flags&1) && v[2]<0){
                int paired=(int)p[7*L+a-1];
                // Passenger order fixed, so comparing intervening stops counts only changes in parcel operations.
                if(j+1-pos[paired]>a-paired)continue;
            }
            if((flags&2) && v[3]>0 && b>v[4]+eps)continue;
            pos[a]=j+1;
            int inc=0,r=mode;
            if(v[3]<0){
                if(arr>v[1]){
                    if(!v[5]||arr>v[1]+v[5]/60+eps)continue;
                    inc=1;
                }
                if(b>v[4]+eps)r=max(1,r);
            }
            route[j]=a;
            visit(j+1,a,left^(1u<<a),hp,fp,ld,b+.05,k+s,e+s*.18*(1+(65*h+f)/10000.),lost+inc,r);
        }
    }
    int run(int miss){
        int lastP=0;
        for(int a=1;a<=L;++a){
            auto v=info(a);int paired=(int)p[7*L+a-1];
            if(paired)need[a]|=1<<paired;
            if(v[2]){
                if(lastP)need[a]|=1<<lastP;
                lastP=a;
            }
            for(int r=0;r<3;r++)out[r*L+a-1]=a;
        }
        std::fill(found,found+3,miss);
        visit(0,0,(1u<<(L+1))-2,0,0,0,dep,0,0,0,0);
        for(int r=0;r<3;r++)out[3*L+r]=found[r];
        return cnt;
    }
};
extern "C" int examine(int L,int limit,int *out,const double *d,const double *p,double dep,double ret,double km,double energy,int miss,int flags){
    if(L<8||L>28||L%2||!miss)return -1;
    Check a{L,limit,out,d,p,dep,ret,km,energy,flags};
    return a.run(miss);
}
