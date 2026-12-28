// Calibration scene for static/live parity: a plinth, a sphere and a tilted ring
// that casts a shadow on both. @ROUGH@ and @METAL@ are filled in per material.
#include "engine/saql.hpp"
#include <math.h>
using saql::V;

void product(saql::Scene& s){
  const V still{0,0,0}, axis{1,0,0};
  s.patch("plinth",64,8,0x9A958C,@ROUGH@,@METAL@,still,still,axis,0,[](double u,double v){
    double a=u*saql::tau, r=.05+.95*v;
    return V{r*cos(a),-.72-.10*v*v,-r*sin(a)};
  });
  s.patch("ball",64,48,@COLOR@,@ROUGH@,@METAL@,still,still,axis,0,[](double u,double v){
    double a=u*saql::tau, b=.02+v*3.1015926535;
    return V{.52*sin(b)*cos(a),-.18+.52*cos(b),-.52*sin(b)*sin(a)};
  });
  s.patch("ring",96,24,@COLOR@,@ROUGH@,@METAL@,still,still,axis,0,[](double u,double v){
    double a=u*saql::tau, b=v*saql::tau, r=.80+.09*cos(b);
    double x=r*cos(a), y=.09*sin(b), z=-r*sin(a);
    return V{x,.22+y*.94-z*.342,y*.342+z*.94};
  });
}
