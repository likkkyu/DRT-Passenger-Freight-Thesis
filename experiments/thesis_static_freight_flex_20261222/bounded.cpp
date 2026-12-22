#include <cmath>
#include <algorithm>
#include <cstdint>
#include <cassert>
using std::max;
constexpr int N=32;
constexpr double eps=1e-9;
using Bits=uint32_t;
struct Candidate{
    double total=1e9,peak=1e9;
    int joint=-1;
    int seq[N]{};
    void take(int kind,double a,double b,int c,const int *r,int len){
        if(kind==4 && joint!=c){if(joint>c)return;}
        else if(kind==5 && std::abs(peak-b)>eps){if(peak<b)return;}
        else if(std::abs(a-total)>eps){if(total<a)return;}
        else if(std::abs(b-peak)>eps){if(peak<b)return;}
        else if(joint>=c)return;
        total=a;peak=b;joint=c;std::copy(r,r+len,seq);
    }
};
struct Tour{
    int l,cap;
    double dep,ret,km,en,threshold;
    const double *data,*dist;
    int count=0,leaves=0,path[N]{},pass[N]{},freight[N]{},pair[N]{};
    Bits need=0;
    Candidate best[6];
    double d(int a,int b){return dist[a*(l+1)+b];}
    const double *v(int a){return data+(a-1)*7;}
    double last[N]{},first[N]{};
    void visit(int i,int u,Bits left,int h,int f,int onboard,Bits goods,Bits co,Bits timely,double t,double k,double e,double total,double peak,bool early,bool lock){
        if(count>=cap)return;
        ++count;
        double back=d(u,0);
        if(k+back>km+eps||e+back*.18>en+eps||t+2.4*back+3*(l-i)>ret+eps||peak>threshold+eps)return;
        if(!left){
            ++leaves;
            bool keep=(co&need)==need;
            int joint=__builtin_popcount(co&timely);
            if(lock){
                if(keep)best[0].take(0,total,peak,joint,path,l);
            }else{
                best[3].take(3,total,peak,joint,path,l);
                if(keep){
                    if(early)best[1].take(1,total,peak,joint,path,l);
                    for(int a:{2,4,5})best[a].take(a,total,peak,joint,path,l);
                }
            }
            return;
        }
        for(auto bits=left;bits;bits&=bits-1){
            int a=__builtin_ctz(bits);
            if(t+d(u,a)*2.4>last[a]+eps)return;
        }
        if(!lock){
            // Any extra time from still unpicked passengers is nonnegative.
            // Onboard passengers can at best go straight to their destination.
            double lb=total,mp=peak;
            int possible=__builtin_popcount(co&timely);
            bool keep=true,any=h>0;
            for(auto bits=left;bits;bits&=bits-1){
                int a=__builtin_ctz(bits),p=pair[a];
                if(pass[a]>0)any=true;
                if(pass[a]<0 && !(left&(1u<<p))){
                    double z=max(first[a],t+d(u,a)*2.4)-v(p)[2]-3-d(p,a)*2.4;
                    lb-=z*pass[a];mp=max(mp,z);
                }
            }
            for(auto bits=left;bits;bits&=bits-1){
                int a=__builtin_ctz(bits);
                if(freight[a]<0&&(any||(co&(1u<<pair[a])))&&t+d(u,a)*2.4<=v(a)[1]+eps)++possible;
            }
            for(auto bits=need&~co;bits;bits&=bits-1){
                int a=__builtin_ctz(bits);
                if(!any||!((goods|left)&(1u<<a)))keep=false;
            }
            auto improves=[&](int which){
                auto &b=best[which];
                if(which==4&&possible!=b.joint)return possible>b.joint;
                if(which==5){
                    if(mp>b.peak+1e-8)return false;
                    if(mp<b.peak-1e-10)return true;
                }
                if(lb>b.total+1e-8)return false;
                if(lb<b.total-1e-10)return true;
                if(mp>b.peak+1e-8)return false;
                if(mp<b.peak-1e-10)return true;
                return possible>b.joint;
            };
            if(!improves(3)&&(!keep || ((!early||!improves(1))&&!improves(2)&&!improves(4)&&!improves(5))))return;
        }
        for(auto bits=left;bits&&count<cap;bits&=bits-1){
            int a=__builtin_ctz(bits),p=pair[a];
            if(p&&(left&(1u<<p)))continue;
            int nh=h+pass[a],nf=f+freight[a],no=onboard+(p?-1:1);
            if(nh>15||nf>20||no>6)continue;
            double x=d(u,a),arr=t+x*2.4,b=max(arr,first[a]);
            if(b>last[a]+eps)continue;
            Bits ng=goods,nc=co,nt=timely;
            if(x>0&&h)nc|=goods;
            double z=total,m=peak;
            bool earlier=early;
            if(freight[a]>0)ng|=1u<<a;
            if(freight[a]<0){
                ng&=~(1u<<p);
                if(b>v(a)[2]+eps)earlier=false;
                if(arr<=v(a)[1]+1e-10)nt|=1u<<p;
            }
            if(pass[a]<0){
                double extra=b-v(p)[2]-3-d(p,a)*2.4;
                z-=pass[a]*extra;m=max(m,extra);
            }
            path[i]=a;
            visit(i+1,a,left^(1u<<a),nh,nf,no,ng,nc,nt,b+3,k+x,e+x*.18*(1+(65*h+f)/10000.),z,m,earlier,lock);
        }
    }
    void solve(bool lock){
        for(int a=1;a<=l;++a){
            auto r=v(a);pass[a]=int(r[3]);freight[a]=int(r[4]);pair[a]=int(r[5]);
            if(r[6])need|=1u<<a;
            first[a]=r[0];last[a]=r[2];
            if(pass[a]>0||(lock&&freight[a]>0))first[a]=r[2];
            else if(freight[a]>0)last[a]=r[1];
            else if(!lock&&freight[a]<0)last[a]=max(r[2],r[1]);
        }
        visit(0,0,(1u<<(l+1))-2,0,0,0,0,0,0,dep,0,0,0,0,true,lock);
    }
};
extern "C" int solve(int l,int cap,const double *data,const double *dist,double *args,int *seq,double *scores){
    if(l>30||l<8||l%2)return -1;
    Tour q{l,cap,args[0],args[1],args[2],args[3],args[4],data,dist};
    if(args[4]>50)q.solve(true);
    q.solve(false);
    for(int a=0;a<6;a++){
        auto &c=q.best[a];std::copy(c.seq,c.seq+l,seq+a*l);
        scores[3*a]=c.total;scores[3*a+1]=c.peak;scores[3*a+2]=c.joint;
    }
    args[5]=q.leaves;
    return q.count;
}
