// Independent residual check. No rounding to milliminutes or call to the forward solver.
int main(){
    int id,c;
    long long cap;
    while(cin>>id>>N>>c>>cap){
        for(int i=0;i<=2*N;i++){
            double x,y;cin>>x>>y>>from[i]>>upto[i];
            static double X[51],Y[51];X[i]=x;Y[i]=y;
            for(int j=0;j<=i;j++)d[i][j]=d[j][i]=hypot(x-X[j],y-Y[j])*1440.;
        }
        U mask=(U(1)<<N)-1;
        vector<unsigned char> impossible(mask+1);
        visits=0;
        for(int j=0;j<c;j++){
            U a;cin>>a;assert(a&&a<=mask);
            impossible[a]=1;
        }
        for(U m=1;m<=mask;m++)
            for(U a=m;a&&!impossible[m];a&=a-1)impossible[m]=impossible[m^(a&-a)];
        int left=0,done=0;
        vector<U> feasible;
        for(U m=0;m<=mask/2;m++)if(!impossible[m]&&!impossible[mask^m]){
            left++;
            if(visits>=cap)continue;
            U a=m,b=mask^m;
            if(__builtin_popcountll(a)<__builtin_popcountll(b))swap(a,b);
            instance++;
            if(possible(a<<N,0,0,shift,0,0)){
                instance++;
                if(possible(b<<N,0,0,shift,0,0))feasible.push_back(m);
            }
            done++;
        }
        cout<<id<<" "<<left<<" "<<done<<" "<<visits<<" "<<feasible.size();
        for(U m:feasible)cout<<" "<<m;
        cout<<endl;
    }
}
