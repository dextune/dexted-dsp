#include <dexted_dsp/verify.hpp>
#include <chrono>
#include <iostream>
#include <string>
#include <cstdlib>
using namespace dexted_dsp;
using namespace dexted_dsp::verifier_detail;
using Clock=std::chrono::steady_clock;
static long long ns(Clock::time_point t){return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t).count();}
template<class T> void probe(std::size_t count,double gamma,unsigned degree,std::size_t lc){
    std::vector<T> rows(count*5);
    for(auto& x:rows){std::string v;std::cin>>v;x=static_cast<T>(std::strtod(v.c_str(),nullptr));}
    std::vector<dexted_dsp_dyadic_leaf> leaves(lc);
    for(auto& l:leaves)std::cin>>l.index_hi>>l.index_lo>>l.depth;
    if(!lc){std::cout<<" skipped\n";return;}
    auto t=Clock::now();std::vector<Interval> intervals;
    bool ok=cover_intervals(leaves.data(),lc,intervals);auto cover_ns=ns(t);
    Budget budget{2000000};std::vector<Rational> num{1},den{1};
    t=Clock::now();
    for(std::size_t j=0;j<count;++j){
        std::array<Rational,5> v;
        for(std::size_t k=0;k<5;++k){budget.tick();v[k]=rational_value(rows[5*j+k]);}
        if(v[4]<=-1 || v[4]>=1 || budget.add(budget.add(1,v[3]),v[4])<=0 ||
           budget.add(budget.add(1,-v[3]),v[4])<=0){ok=false;break;}
        num=convolution(num,squared_magnitude(v[0],v[1],v[2],budget),budget);
        den=convolution(den,squared_magnitude(1,v[3],v[4],budget),budget);
    }
    const Rational g=rational_value(gamma),gg=budget.multiply(g,g);
    std::vector<Rational> p(num.size());
    for(std::size_t j=0;j<p.size();++j)p[j]=budget.add(budget.multiply(gg,den[j]),-num[j]);
    while(p.size()>1 && p.back()==0)p.pop_back();
    auto reconstruct=ns(t);ok=ok && p.size()-1==degree;
    t=Clock::now();std::vector<std::vector<Integer>> choose(p.size());
    for(std::size_t i=0;i<p.size();++i){choose[i].resize(i+1);choose[i].front()=choose[i].back()=1;for(std::size_t j=1;j<i;++j)choose[i][j]=choose[i-1][j-1]+choose[i-1][j];}
    auto choose_ns=ns(t);long long powers_ns=0,translate_ns=0,basis_ns=0;
    for(const auto& leaf:intervals){
        const auto n=p.size()-1;t=Clock::now();
        const Rational denominator=Integer(1)<<leaf.depth;
        const Rational lo=2*Rational(leaf.index)/denominator-1,width=2/denominator;
        std::vector<Rational> lo_powers(n+1),width_powers(n+1),translated(n+1);
        lo_powers[0]=width_powers[0]=1;
        for(std::size_t k=1;k<=n;++k){lo_powers[k]=budget.multiply(lo_powers[k-1],lo);width_powers[k]=budget.multiply(width_powers[k-1],width);}
        powers_ns+=ns(t);t=Clock::now();
        for(std::size_t k=0;k<=n;++k){Rational sum=0;for(std::size_t j=k;j<=n;++j)sum=budget.add(sum,budget.multiply(budget.multiply(p[j],Rational(choose[j][k])),lo_powers[j-k]));translated[k]=budget.multiply(sum,width_powers[k]);}
        translate_ns+=ns(t);t=Clock::now();
        for(std::size_t i=0;i<=n;++i){Rational coefficient=0;for(std::size_t k=0;k<=i;++k){const Rational factor=Rational(choose[i][k])/Rational(choose[n][k]);coefficient=budget.add(coefficient,budget.multiply(translated[k],factor));}if(coefficient<=0){ok=false;break;}}
        basis_ns+=ns(t);if(!ok)break;
    }
    int original=verify_cover(rows.data(),count,gamma,leaves.data(),lc,degree,2000000);
    std::cout<<' '<<cover_ns<<' '<<reconstruct<<' '<<choose_ns<<' '<<powers_ns<<' '<<translate_ns<<' '<<basis_ns<<' '<<budget.used<<' '<<ok<<' '<<original<<'\n';
}
int main(){std::size_t i,n,lc;unsigned degree;std::string p,g;while(std::cin>>i>>p>>n>>g>>degree>>lc){std::cout<<i;if(p=="float32")probe<float>(n,std::strtod(g.c_str(),nullptr),degree,lc);else probe<double>(n,std::strtod(g.c_str(),nullptr),degree,lc);}}
