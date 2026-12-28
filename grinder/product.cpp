// طَحْن: مطحنة قهوة أصلية، كل سطح فيها محسوب هنا.
// TAHN: an original burr grinder. Arched cup bay, knurled grind dial,
// open hopper with whole beans, conical and ring burrs. No imported assets.
#include "engine/saql.hpp"
#include <math.h>
#include <functional>
#include <vector>
using saql::V;
using saql::Mesh;
using std::function;
constexpr double TAU=saql::tau, PI=TAU/2;
typedef function<void(double,double,V,double&,double&)> Shade;
typedef function<V(double,double)> Surf;

static double clamp01(double x){return x<0?0:x>1?1:x;}
static double mix(double a,double b,double t){return a+(b-a)*t;}
static double smooth(double a,double b,double x){double t=clamp01((x-a)/(b-a));return t*t*(3-2*t);}
static double hash(double a,double b,double c){double s=sin(a*127.1+b*311.7+c*74.7)*43758.5453;return s-floor(s);}
static const Shade PLAIN=[](double,double,V,double&,double&){};
static void add(Mesh&m,int nu,int nv,const Surf&P,const Shade&s=PLAIN){m.surface(nu,nv,P,s);}

// ---- outlines: point at parameter u, pulled inward by d ----
typedef function<void(double,double,double&,double&)> Outline;
static Outline circle(double cx,double cz,double R){
    return [=](double u,double d,double&x,double&z){x=cx+(R-d)*cos(u*TAU);z=cz+(R-d)*sin(u*TAU);};
}
// Rounded rectangle, eight equal parameter spans: corners get as many samples as edges.
static void roundRect(double a,double b,double r,double u,double&x,double&z){
    double s=u*8;int k=int(s);if(k>7)k=7;double t=s-k;
    int q=k/2;bool arc=k%2;
    double cx[4]={a-r,-(a-r),-(a-r),a-r}, cz[4]={b-r,b-r,-(b-r),-(b-r)};
    if(arc){ // corner q, angle from q*90 to (q+1)*90 degrees
        double g=(q+t)*PI/2;x=cx[q]+r*cos(g);z=cz[q]+r*sin(g);
    }else{   // edge before corner q
        int p=(q+3)%4;double g=q*PI/2;
        double x0=cx[p]+r*cos(g),z0=cz[p]+r*sin(g),x1=cx[q]+r*cos(g),z1=cz[q]+r*sin(g);
        x=mix(x0,x1,t);z=mix(z0,z1,t);
    }
}
static Outline box(double a,double b,double r){
    return [=](double u,double d,double&x,double&z){roundRect(a-d,b-d,fmax(.004,r-d),u,x,z);};
}
// Side band between two (inset, height) profile points.
static void band(Mesh&m,const Outline&o,double d0,double y0,double d1,double y1,int nu,int nv,const Shade&s=PLAIN){
    add(m,nu,nv,[=](double u,double v){double x,z;o(u,mix(d0,d1,v),x,z);return V{x,mix(y0,y1,v),z};},s);
}
// Quarter round from a top face (y, inset r) to the side (y-r, inset 0); or mirrored below.
static void round(Mesh&m,const Outline&o,double d,double y,double r,bool top,int nu,const Shade&s=PLAIN){
    add(m,nu,6,[=](double u,double v){
        double g=(top?v:1-v)*PI/2,x,z;o(u,d+r*(1-sin(g)),x,z);
        return V{x,y+(top?-1:1)*r*(1-cos(g)),z};
    },s);
}
static void cap(Mesh&m,const Outline&o,double d,double y,bool up,int nu,int nv,const Shade&s=PLAIN){
    double cx=0,cz=0,x,z;
    for(int i=0;i<16;i++){o(i/16.,d,x,z);cx+=x/16;cz+=z/16;}
    add(m,nu,nv,[=](double u,double v){
        double x,z,k=up?mix(.002,1,v):mix(1,.002,v);o(u,d,x,z);
        return V{cx+(x-cx)*k,y,cz+(z-cz)*k};
    },s);
}
// Closed slab with rounded top and bottom edges.
static void slab(Mesh&m,const Outline&o,double y0,double y1,double r,int nu,int nv,const Shade&s=PLAIN){
    cap(m,o,r,y1,true,nu,10,s);
    round(m,o,0,y1,r,true,nu,s);
    band(m,o,0,y1-r,0,y0+r,nu,nv,s);
    round(m,o,0,y0,r,false,nu,s);
    cap(m,o,r,y0,false,nu,4,s);
}
// Hollow ring: outer wall, top lip, inner wall.
static void tube(Mesh&m,double cx,double cz,double R,double r,double y0,double y1,int nu,const Shade&out=PLAIN,const Shade&in=PLAIN){
    Outline o=circle(cx,cz,R);double e=fmin(.012,(R-r)/3);
    add(m,nu,5,[=](double u,double v){
        double g=v*PI,rad=mix(r,R,.5)-(R-r)/2*cos(g),y=y1-e+e*sin(g);
        return V{cx+rad*cos(u*TAU),y,cz+rad*sin(u*TAU)};
    },out);
    band(m,o,0,y1-e,0,y0,nu,8,out);
    band(m,o,R-r,y0,R-r,y1-e,nu,8,in);
}
static V onAxisZ(V c,double r,double a,double z){return V{c.x+r*cos(a),c.y+r*sin(a),c.z+z};}
// Sweep a small round section along a path in a plane facing +z.
static void wire(Mesh&m,const function<V(double)>&path,double r,int nu,const Shade&s=PLAIN){
    add(m,nu,8,[=](double u,double v){
        V p=path(u),a=path(clamp01(u-.002)),b=path(clamp01(u+.002));
        V t=(b-a).unit(),n=V{-t.y,t.x,0},f{0,0,1};
        return p+n*(r*cos(v*TAU))+f*(r*sin(v*TAU));
    },s);
}
// A tiny box standing on a cylinder of radius R around +y. h along y, w along the arc.
static void stud(Mesh&m,double R,double a,double y,double w,double h,double lift){
    auto at=[=](double s,double t,double out){double g=a+s*w/R;return V{(R+out)*sin(g),y+t*h,(R+out)*cos(g)};};
    add(m,2,1,[=](double u,double v){return at(u-.5,.5-v,lift);});
    add(m,2,1,[=](double u,double v){return at(u-.5,.5,lift*v);});
    add(m,2,1,[=](double u,double v){return at(u-.5,-.5,lift*(1-v));});
    add(m,1,1,[=](double u,double v){return at(.5,.5-v,lift*(1-u));});
    add(m,1,1,[=](double u,double v){return at(-.5,.5-v,lift*u);});
}
// Seven-segment digits drawn with studs.
static void digit(Mesh&m,int n,double R,double a,double y,double size){
    const char*code[10]={"abcdef","bc","abged","abgcd","fgbc","afgcd","afgedc","abc","abcdefg","abcdfg"};
    double w=size*.55,h=size,k=size*.14;
    for(const char*c=code[n];*c;c++){
        double dx=0,dy=0,sw=k,sh=h/2;
        if(*c=='a'){dy=h/2;sw=w;sh=k;} if(*c=='g'){sw=w;sh=k;} if(*c=='d'){dy=-h/2;sw=w;sh=k;}
        if(*c=='b'){dx=w/2;dy=h/4;} if(*c=='c'){dx=w/2;dy=-h/4;}
        if(*c=='e'){dx=-w/2;dy=-h/4;} if(*c=='f'){dx=-w/2;dy=h/4;}
        stud(m,R,a+dx/R,y+dy,sw,sh,.004);
    }
}
// A roasted coffee bean: flattened ellipsoid with the centre crease.
static void bean(Mesh&m,V c,double s,double yaw,double tip,double roll,double tone){
    auto turn=[=](V p){
        V a{p.x,p.y*cos(roll)-p.z*sin(roll),p.y*sin(roll)+p.z*cos(roll)};
        V b{a.x*cos(tip)-a.y*sin(tip),a.x*sin(tip)+a.y*cos(tip),a.z};
        return V{b.x*cos(yaw)+b.z*sin(yaw),b.y,-b.x*sin(yaw)+b.z*cos(yaw)};
    };
    auto local=[=](double u,double v){
        double a=u*TAU,g=mix(.04,PI-.04,v);
        double x=cos(g),y=sin(g)*sin(a),z=-sin(g)*cos(a);
        double line=z-.14*sin(x*4.2);          // the crease wanders a little
        double groove=y>0?exp(-line*line*55)*(1-x*x*x*x):0;
        return V{x*1.0*s,(y*(y>0?.56:.46)-groove*.2)*s,z*.72*s};
    };
    m.surface(14,10,[=](double u,double v){return c+turn(local(u,v));},
        [=](double u,double v,V,double&ao,double&tint){
            V p=local(u,v)*(1/s);double line=p.z/.72-.14*sin(p.x*4.2);
            double groove=p.y>0?exp(-line*line*55):0;
            tint=tone*(1-.55*groove)*(1+.07*(hash(u*14,v*10,c.x)-.5));
            ao=.72+.28*clamp01(p.y/.5+.6);
        });
}

void product(saql::Scene&s){
    const V zero{0,0,0},up{0,1,0},ax{1,0,0};
    auto part=[&](const char*id,const Mesh&m,unsigned color,double rough,double metal,double env,V travel){
        s.mesh(id,m,color,rough,metal,env,zero,travel,up,0);
    };
    const V lidGo{0,1.36,0},dialGo{0,.98,0},outerGo{0,.45,0},coneGo{0,.17,0},cupGo{0,0,.78};

    { // Limestone display slab: receives the real cast shadows of both renderers.
        Mesh m;slab(m,box(1.04,.90,.28),-1.36,-1.24,.035,144,2,[](double,double,V p,double&ao,double&tint){
            double r=sqrt(p.x*p.x/.62+p.z*p.z/.55);
            ao=p.y>-1.26?mix(.5,1,smooth(.72,1.25,r)):1;
            tint=1+.06*(hash(floor(p.x*38),floor(p.z*38),1)-.5)+.03*sin(p.x*5+sin(p.z*7));
        });
        part("stone",m,0x9C8A73,.9,0,0,zero);
    }
    { // Feet.
        Mesh m;
        for(int i=0;i<4;i++) slab(m,circle(i%2?.46:-.46,i/2?.40:-.40,.075),-1.24,-1.19,.012,40,1);
        part("feet",m,0x22201E,.8,0,0,zero);
    }
    { // Walnut plinth with grain running along the faces.
        Mesh m;slab(m,box(.64,.58,.17),-1.19,-.96,.022,176,34,[](double,double,V p,double&ao,double&tint){
            double g=p.y*62+2.4*sin(p.x*3.1+p.z*2.3)+1.1*sin(p.x*9.7-p.z*6.1);
            tint=.93+.17*sin(g)+.09*sin(g*2.7+1.3)+.07*(hash(floor(p.y*90),floor((p.x+p.z)*14),3)-.5);
            ao=p.y<-1.15?.75:1;
        });
        part("plinth",m,0x6B4128,.42,0,.22,zero);
    }
    const double A=.52,B=.47,RC=.17,Y0=-.96,Y1=.42;
    const double AW=.295,ASPRING=-.36,ABOT=-.945,NICHE=.56; // arch half width, spring, sill, depth
    auto paint=[](double,double,V p,double&ao,double&tint){
        tint=1+.035*(hash(floor(p.x*130),floor(p.y*130),floor(p.z*130))-.5);
        ao=mix(.72,1,smooth(-.96,-.82,p.y))*mix(1,.8,smooth(.36,.42,p.y));
    };
    // Arch outline as seen from the front, by angle around its centre.
    const double CY=-.52;
    auto arch=[=](double g,double&x,double&y){
        double dx=cos(g),dy=sin(g),t=1e9;
        if(dy<-1e-9) t=fmin(t,(ABOT-CY)/dy);
        if(fabs(dx)>1e-9){double k=AW/fabs(dx);if(CY+k*dy<=ASPRING&&CY+k*dy>=ABOT-1e-9) t=fmin(t,k);}
        double oy=CY-ASPRING,bq=oy*dy,cq=oy*oy-AW*AW,disc=bq*bq-cq;
        if(disc>=0){double k=-bq+sqrt(disc);if(CY+k*dy>=ASPRING) t=fmin(t,k);}
        x=t*dx;y=CY+t*dy;
    };
    { // Body: rounded tower whose front face is cut by the arched cup bay.
        Mesh m;Outline o=box(A,B,RC);
        // Eight spans: corners stay smooth, side and back faces are reeded, the
        // front face (span 2) is built separately around the arch.
        for(int k=0;k<8;k++){
            if(k==2)continue;
            bool reeded=k%2==0;
            add(m,reeded?90:14,reeded?28:8,[=](double u,double v){
                double y=mix(Y1,Y0,v),x,z,w=(k+u*(k==7?.999999:1))/8;
                double fade=reeded?smooth(Y0+.06,Y0+.12,y)*(1-smooth(Y1-.12,Y1-.06,y))*smooth(0,.04,u)*smooth(0,.04,1-u):0;
                double groove=fade*.009*pow(cos(u*PI*9),2);
                o(w,groove,x,z);return V{x,y,z};
            },[=](double u,double v,V p,double&ao,double&tint){
                paint(u,v,p,ao,tint);
                if(reeded&&p.y>Y0+.1&&p.y<Y1-.1) ao*=1-.3*pow(cos(u*PI*9),4);
            });
        }
        const double HW=A-RC;
        // Front panel between the arch and the face rectangle, split at every corner.
        std::vector<double> cuts;
        auto ang=[&](double x,double y){double g=atan2(y-CY,x);return g<0?g+TAU:g;};
        for(double c:{ang(HW,Y1),ang(-HW,Y1),ang(-HW,Y0),ang(HW,Y0),ang(AW,ABOT),ang(-AW,ABOT),ang(AW,ASPRING),ang(-AW,ASPRING),0.,TAU}) cuts.push_back(c);
        for(size_t i=0;i<cuts.size();i++)for(size_t j=i+1;j<cuts.size();j++) if(cuts[j]<cuts[i]) std::swap(cuts[i],cuts[j]);
        for(size_t i=0;i+1<cuts.size();i++){
            double g0=cuts[i],g1=cuts[i+1];if(g1-g0<1e-6)continue;
            int n=int((g1-g0)*14)+2;
            add(m,n,14,[=](double u,double v){
                double g=mix(g0,g1,u),x,y,dx=cos(g),dy=sin(g),t=1e9;arch(g,x,y);
                if(fabs(dx)>1e-9)t=fmin(t,HW/fabs(dx));
                if(dy>1e-9)t=fmin(t,(Y1-CY)/dy); if(dy<-1e-9)t=fmin(t,(Y0-CY)/dy);
                return V{mix(x,t*dx,v),mix(y,CY+t*dy,v),B};
            },paint);
        }
        part("body",m,0x24453F,.5,0,.2,zero);
    }
    { // Cup bay: walls, sill and back.
        Mesh m;
        auto deep=[=](double,double,V p,double&ao,double&tint){
            ao=mix(.95,.28,clamp01((B-p.z)/NICHE*1.15));tint=mix(1,.8,clamp01((B-p.z)/NICHE));
        };
        for(int k=0;k<4;k++)
            add(m,48,14,[=](double u,double v){double x,y;arch((k+u)*TAU/4,x,y);return V{x,y,B-v*NICHE};},deep);
        add(m,96,8,[=](double u,double v){double x,y;arch(u*TAU,x,y);double k=mix(1,.003,v);return V{x*k,CY+(y-CY)*k,B-NICHE};},deep);
        part("bay",m,0x1D342F,.65,0,.08,zero);
    }
    { // Brass trim around the arch.
        Mesh m;
        wire(m,[=](double u){
            double len1=ASPRING-ABOT,len2=PI*AW,total=2*len1+len2,d=u*total;
            if(d<len1)return V{AW,ABOT+d,B+.004};
            if(d<len1+len2){double g=(d-len1)/AW;return V{AW*cos(g),ASPRING+AW*sin(g),B+.004};}
            return V{-AW,ASPRING-(d-len1-len2),B+.004};
        },.017,220);
        // Emblem: three nested arches and a bean dot, the grinder's own mark.
        for(int k=0;k<3;k++){double r=.075-.024*k;
            wire(m,[=](double u){double g=PI*(1-u);return V{r*cos(g),.19+r*sin(g),B+.005};},.0065,48);
        }
        wire(m,[=](double u){return V{mix(-.082,.082,u),.176,B+.005};},.0065,12);
        part("trim",m,0xC8A15A,.3,1,.55,zero);
    }
    { // Spout under the arch crown.
        Mesh m;tube(m,0,.27,.075,.05,-.185,-.045,72);
        tube(m,0,.27,.1,.06,-.07,-.04,72);
        part("spout",m,0xB9BCC0,.28,1,.55,zero);
    }
    const double CZ=.27;
    { // Dosing cup, open, with a rolled lip.
        Mesh m;
        tube(m,0,CZ,.205,.187,-.93,-.615,128,[](double,double,V p,double&ao,double&tint){tint=1+.05*sin(p.y*520);},
             [](double,double,V p,double&ao,double&){ao=mix(.4,.95,smooth(-.92,-.62,p.y));});
        cap(m,circle(0,CZ,.205),.004,-.93,false,128,3);
        cap(m,circle(0,CZ,.19),.003,-.915,true,128,3,[](double,double,V,double&ao,double&){ao=.45;});
        wire(m,[=](double u){double g=mix(-1.25,1.25,u);return V{.2+.085*cos(g),-.77+.085*sin(g),CZ};},.014,40);
        part("cup",m,0xBFC2C6,.26,1,.6,cupGo);
    }
    { // Ground coffee heaped in the cup.
        Mesh m;add(m,120,36,[=](double u,double v){
            double a=u*TAU,r=mix(.002,.188,v),x=r*cos(a),z=CZ+r*sin(a);
            double n=.012*(hash(floor(x*75),floor(z*75),2)-.5)+.008*sin(x*60+z*23)*sin(z*55);
            return V{x,-.74+.09*(1-v*v)+n*(v<.97),z};
        },[](double u,double v,V p,double&ao,double&tint){
            tint=.85+.45*hash(floor(p.x*140),floor(p.z*140),7);ao=mix(1,.7,v*v*v);
        });
        part("grounds",m,0x6A4330,.95,0,0,cupGo);
    }
    { // Machined top plate, concentric brushing.
        Mesh m;slab(m,box(A+.018,B+.018,RC+.016),Y1,.505,.018,192,3,[](double,double,V p,double&ao,double&tint){
            double r=sqrt(p.x*p.x+p.z*p.z);tint=1+.07*sin(r*430)+.04*(hash(floor(r*200),2,3)-.5);
            ao=p.y>.5&&r<.5?.8:1;
        });
        part("plate",m,0xA9ADB1,.34,1,.45,zero);
    }
    { // Hex socket screws in the plate corners.
        Mesh m;
        for(int i=0;i<4;i++){
            double x=i%2?.445:-.445,z=i/2?.395:-.395;
            tube(m,x,z,.038,.019,.5,.522,36);
            add(m,6,2,[=](double u,double v){double a=u*TAU,r=mix(.019,.001,v);return V{x+r*cos(a),.508,z-r*sin(a)};},
                [](double,double,V,double&ao,double&){ao=.15;});
        }
        part("screws",m,0x8E9093,.3,1,.45,zero);
    }
    { // Red index pointer on the plate, under the dial numbers.
        Mesh m;add(m,1,1,[](double u,double v){return V{mix(-.042,.042,u)*mix(.03,1,v),.509,mix(.5,.445,v)};});
        part("index",m,0xC2452D,.4,0,.2,zero);
    }
    const double DR=.425;
    { // Grind dial: numbered skirt below a diamond knurl.
        Mesh m;Outline o=circle(0,0,DR+.02);
        band(m,o,0,.588,0,.512,240,4);
        round(m,o,0,.6,.012,true,240);
        add(m,576,48,[=](double u,double v){
            auto tri=[](double t){t-=floor(t);return 1-fabs(2*t-1);};
            double h=fmin(tri(u*72+v*4),tri(u*72-v*4));
            double edge=smooth(0,.1,v)*smooth(0,.1,1-v);
            double a=u*TAU,r=DR-.006+.02*fmin(1.,h*1.5)*edge;
            return V{r*cos(a),mix(.73,.6,v),r*sin(a)};
        },[=](double u,double v,V p,double&ao,double&){
            double r=sqrt(p.x*p.x+p.z*p.z);ao=mix(.55,1,smooth(DR-.006,DR+.012,r));
        });
        round(m,circle(0,0,DR),0,.75,.016,true,240);
        band(m,circle(0,0,DR),0,.734,0,.73,240,1);
        add(m,240,6,[=](double u,double v){double a=u*TAU,r=mix(.325,DR-.016,v);return V{r*cos(a),.75,r*sin(a)};},
            [](double,double,V p,double&,double&tint){tint=1+.06*sin(sqrt(p.x*p.x+p.z*p.z)*600);});
        band(m,circle(0,0,.325),0,.512,0,.75,160,4,[](double,double,V p,double&ao,double&){ao=mix(.3,.8,smooth(.5,.75,p.y));});
        part("dial",m,0xC8A15A,.32,1,.55,dialGo);
    }
    { // Engraved scale 0..9 with five ticks between numbers. Turns with the dial.
        Mesh m;
        for(int i=0;i<60;i++){
            double a=i*TAU/60;int q=(i+60)%60;
            if(q%6==0){digit(m,q/6,DR+.02,a,.548,.04);}
            else stud(m,DR+.02,a,.535,.006,.026,.004);
        }
        part("marks",m,0x221B14,.6,0,0,dialGo);
    }
    { // Outer ring burr with slanted teeth.
        Mesh m;
        auto tooth=[](double u,double){double t=u*30;t-=floor(t);return t<.75?t/.75:(1-t)/.25;};
        add(m,360,8,[=](double u,double v){double a=u*TAU-v*.34,r=.205+.05*(1-v)*.5+.034*(1-tooth(u,v));
            return V{r*cos(a),mix(.725,.585,v),r*sin(a)};},
            [=](double u,double v,V,double&ao,double&){ao=mix(.55,1,tooth(u,v))*mix(1,.6,v);});
        add(m,360,2,[=](double u,double v){double a=u*TAU,in=.205+.025+.034*(1-tooth(u,0)),r=mix(in,.312,v);
            return V{r*cos(a),.725,r*sin(a)};},[](double,double,V,double&,double&tint){tint=1.05;});
        band(m,circle(0,0,.312),0,.725,0,.575,160,4);
        band(m,circle(0,0,.312),0,.575,.075,.575,160,2);
        for(int k=0;k<3;k++){double a=k*TAU/3+.4;
            tube(m,.283*cos(a),.283*sin(a),.022,.01,.715,.732,24);}
        part("burr_ring",m,0x9DA1A6,.3,1,.45,outerGo);
    }
    { // Conical burr: six main flutes breaking into finer ones at the skirt.
        Mesh m;
        add(m,480,24,[=](double u,double v){
            double a=u*TAU-v*1.41,r=mix(.075,.198,pow(v,.85));
            double t=u*6;t-=floor(t);double big=t<.8?t/.8:(1-t)/.2;
            double f=u*24;f-=floor(f);double fine=f<.75?f/.75:(1-f)/.25;
            r+=-.032*(1-big)*(1-v*.55)-.012*(1-fine)*smooth(.55,.8,v);
            return V{r*cos(a),mix(.73,.53,v),r*sin(a)};
        },[](double u,double v,V,double&ao,double&){double t=u*6;t-=floor(t);ao=mix(.62,1,smooth(0,.55,t));});
        cap(m,circle(0,0,.075),.001,.73,true,120,4);
        add(m,6,1,[](double u,double v){double a=u*TAU,r=.045;return V{r*cos(a),.785-.055*v,r*sin(a)};});
        cap(m,circle(0,0,.045),.001,.785,true,6,2);
        part("burr_cone",m,0xB4B8BD,.24,1,.55,coneGo);
    }
    { // Drive shaft stays in the body.
        Mesh m;slab(m,circle(0,0,.042),.45,.62,.01,48,2);
        cap(m,circle(0,0,.2),.001,.508,true,96,4,[](double,double,V,double&ao,double&){ao=.35;});
        part("shaft",m,0x6F7378,.35,1,.4,zero);
    }
    const double H0=.752,H1=1.13,R0=.335,R1=.475;
    auto flare=[=](double v){return mix(R0,R1,pow(v,.75));};
    { // Hopper shell.
        Mesh m;
        // Twelve-fold reeded band echoes the body.
        add(m,384,20,[=](double u,double v){double a=u*TAU,r=flare(1-v)-.011*(1-fabs(sin(u*PI*48)))*smooth(.2,.28,v)*(1-smooth(.86,.94,v));
            return V{r*cos(a),mix(H1,H0,v),r*sin(a)};},
            [](double u,double v,V,double&ao,double&){if(v>.24&&v<.9)ao=mix(.6,1,sqrt(fabs(sin(u*PI*48))));});
        add(m,96,2,[=](double u,double v){double a=u*TAU,r=mix(.2,R0,v);return V{r*cos(a),H0+.001,r*sin(a)};});
        part("hopper",m,0x24453F,.5,0,.2,lidGo);
    }
    { // Brass rim and the brushed inner funnel.
        Mesh m;
        add(m,144,8,[=](double u,double v){double a=u*TAU,g=v*PI,r=R1-.014-.016*cos(g);
            return V{r*cos(a),H1+.016*sin(g),r*sin(a)};});
        part("rim",m,0xC8A15A,.3,1,.55,lidGo);
        Mesh in;
        add(in,144,12,[=](double u,double v){double a=u*TAU,r=mix(.17,R1-.03,pow(v,.6));return V{r*cos(a),mix(H0+.03,H1,v),r*sin(a)};},
            [](double,double v,V,double&ao,double&tint){ao=mix(.3,.9,v);tint=1+.05*sin(v*260);});
        part("funnel",in,0xA9ADB1,.38,1,.35,lidGo);
    }
    { // Whole beans: a settled heap, placed by a golden-angle spiral per layer.
        Mesh m;int n=0;
        const int count[4]={30,48,36,16};const double height[4]={1.03,1.105,1.165,1.215},spread[4]={.32,.38,.31,.19};
        for(int layer=0;layer<4;layer++)for(int i=0;i<count[layer];i++,n++){
            double r=spread[layer]*sqrt((i+.5)/count[layer]),a=i*2.39996+layer*1.7;
            double h1=hash(n,1,0),h2=hash(n,2,0),h3=hash(n,3,0),h4=hash(n,4,0);
            V c{r*cos(a)+(h1-.5)*.03,height[layer]+(h2-.5)*.028+(layer==3?.02*(1-r/.19):0),r*sin(a)+(h3-.5)*.03};
            bean(m,c,.064+.008*h4,h1*TAU,(h2-.5)*.9,(h3-.5)*1.7,.8+.45*h4);
        }
        part("beans",m,0x57301C,.36,0,.3,lidGo);
    }
    { // Front power knob set into the plinth.
        Mesh m;const V c{0,-1.075,.58};
        add(m,192,6,[=](double u,double v){
            double t=u*48;t-=floor(t);double r=.066+.006*smooth(0,.5,1-fabs(2*t-1));
            return onAxisZ(c,r,u*TAU,.055*(1-v));
        });
        add(m,192,6,[=](double u,double v){double r=mix(.066,.052,v);return onAxisZ(c,r,u*TAU,.055+.012*sin(v*PI/2));});
        add(m,192,4,[=](double u,double v){return onAxisZ(c,mix(.052,.001,v),u*TAU,.067);},
            [=](double,double,V p,double&,double&tint){tint=1+.08*sin(sqrt((p.x*p.x)+pow(p.y-c.y,2))*900);});
        part("knob",m,0xC8A15A,.3,1,.55,zero);
        Mesh dot;add(dot,24,2,[=](double u,double v){double r=mix(.009,.001,v),a=u*TAU;return V{r*cos(a),c.y+.033+r*sin(a),c.z+.0685};});
        part("knob_dot",dot,0x221B14,.6,0,0,zero);
    }
}
