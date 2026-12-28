#pragma once
// C++17. A scene consists of indexed parametric patches. Use one id per patch.
// Normal = dP/du cross dP/dv. Reverse either parameter to flip winding.
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <vector>
namespace saql {
constexpr double tau=6.283185307179586;
struct V {
    double x,y,z;
    V operator+(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(double k) const {return {x*k,y*k,z*k};}
    V cross(V b) const {return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    V unit() const {
        double n=sqrt(x*x+y*y+z*z);
        if(!(n>0)) {fprintf(stderr,"Zero axis or degenerate patch. Check derivatives and poles.\n");exit(2);}
        return *this*(1/n);
    }
};
inline void vec(V p){printf("%.7g,%.7g,%.7g",p.x,p.y,p.z);}
// Free-form indexed part: several surfaces, hard edges, baked occlusion and grain.
struct Mesh {
    std::vector<double> v;   // x,y,z,nx,ny,nz
    std::vector<int> d;      // AO 0..255, tint (180 = 1.0), 0, 0 per vertex
    std::vector<unsigned> i;
    // shade(u,v,position,ao,tint) sets AO and tint in 0..1.41; wrap u/v yourself.
    template<class Surface,class Shade>
    void surface(int nu,int nv,Surface P,Shade shade){
        const unsigned base=unsigned(v.size()/6);
        constexpr double h=1e-5;
        for(int j=0;j<=nv;j++) for(int k=0;k<=nu;k++){
            double u=double(k)/nu,w=double(j)/nv;
            V p=P(u,w);
            auto du=P(fmin(1.,u+h),w)-P(fmax(0.,u-h),w);
            auto dw=P(u,fmin(1.,w+h))-P(u,fmax(0.,w-h));
            V n=du.cross(dw).unit();
            for(double c:{p.x,p.y,p.z,n.x,n.y,n.z}) v.push_back(c);
            double ao=1,tint=1;shade(u,w,p,ao,tint);
            d.push_back(int(fmax(0.,fmin(255.,ao*255+.5))));
            d.push_back(int(fmax(0.,fmin(255.,tint*180+.5))));
            d.push_back(0);d.push_back(0);
        }
        for(int j=0;j<nv;j++)for(int k=0;k<nu;k++){
            unsigned a=base+j*(nu+1)+k,b=a+nu+1;
            for(unsigned x:{a,a+1,b,b,a+1,b+1}) i.push_back(x);
        }
    }
};
struct Scene {
    int count=0;
    // env (0..1) adds procedural studio reflections; 0 keeps the classic look.
    void mesh(const char* id,const Mesh& m,unsigned color,double rough,double metal,double env,
              V pivot,V travel,V axis,double angle){
        if(m.i.empty()) exit(2);
        if(count++) putchar(',');
        printf("{\"id\":\"%s\",\"color\":%u,\"rough\":%.5g,\"metal\":%.5g,\"env\":%.5g,\"pivot\":[",id,color,rough,metal,env);
        vec(pivot);printf("],\"travel\":[");vec(travel);printf("],\"axis\":[");vec(axis.unit());
        printf("],\"angle\":%.7g,\"vertices\":[",angle);
        for(size_t k=0;k<m.v.size();k++) printf(k?",%.5g":"%.5g",m.v[k]);
        printf("],\"detail\":[");
        for(size_t k=0;k<m.d.size();k++) printf(k?",%d":"%d",m.d[k]);
        printf("],\"indices\":[");
        for(size_t k=0;k<m.i.size();k++) printf(k?",%u":"%u",m.i[k]);
        printf("]}");
    }
    // color is sRGB. Roughness and metalness range from 0 to 1.
    template<class Surface>
    void patch(const char* id,int nu,int nv,unsigned color,double rough,double metal,
               V pivot,V travel,V axis,double angle,Surface P){
        if(nu<1||nv<1||nu>1024||nv>1024) exit(2);
        if(count++) putchar(',');
        printf("{\"id\":\"%s\",\"color\":%u,\"rough\":%.5g,\"metal\":%.5g,\"pivot\":[",id,color,rough,metal);
        vec(pivot);printf("],\"travel\":[");vec(travel);printf("],\"axis\":[");vec(axis.unit());
        printf("],\"angle\":%.7g,\"vertices\":[",angle);
        constexpr double h=1e-5;
        for(int j=0;j<=nv;j++) for(int i=0;i<=nu;i++){
            double u=double(i)/nu,v=double(j)/nv;
            auto du=P(fmin(1.,u+h),v)-P(fmax(0.,u-h),v);
            auto dv=P(u,fmin(1.,v+h))-P(u,fmax(0.,v-h));
            if(i||j) putchar(',');
            vec(P(u,v));putchar(',');vec(du.cross(dv).unit());
        }
        printf("],\"indices\":[");
        for(int j=0;j<nv;j++)for(int i=0;i<nu;i++){
            int a=j*(nu+1)+i,b=a+nu+1;
            if(i||j)putchar(',');
            printf("%d,%d,%d,%d,%d,%d",a,a+1,b,b,a+1,b+1);
        }
        printf("]}");
    }
};
}
#ifndef SAQL_RENDERER
void product(saql::Scene&);
int main(){
    saql::Scene scene;
    printf("{\"version\":1,\"parts\":[");
    product(scene);
    puts("]}");
    return scene.count?0:1;
}
#endif
