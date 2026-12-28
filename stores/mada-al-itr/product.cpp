// مَدى العطر: قنينة أصلية، ثلاث نسخ (عود وعنبر، لبان، ورد) في مشهد واحد.
// كل جزء سطح إجرائي. المحرّك معتم: الزجاج داكن أو مصنفر، ولا سائل مرئي.
//
// المحاور: Y للأعلى، الوجه الأمامي +Z. القنينة المغلقة تمتد من y≈-1.02 إلى 0.98.
// المعرّفات: <جزء>_<نسخة> لما يختلف شكله، وبلا لاحقة للمشترك.
#include "engine/saql.hpp"
#include <algorithm>
#include <string>
#include <vector>
using saql::V;
using std::vector;
using std::string;

namespace {
constexpr double PI = 3.14159265358979323846;
const V NONE{0, 0, 0};
const V UP{0, 1, 0};

struct P2 { double x, z; };

// مضلّع ثماني بحواف مدوّرة، يعاد كنقاط. توزيع غير منتظم يبقي الوجوه مستوية
// ويركّز الرؤوس عند الانحناءات حتى تلتقط اللمعة كخطوط حادّة.
vector<P2> octagon(double a, double b, double cx, double cz, double r, int arc, int flat) {
  vector<P2> c = {{a, -(b - cz)}, {a, b - cz}, {a - cx, b}, {-(a - cx), b},
                  {-a, b - cz}, {-a, -(b - cz)}, {-(a - cx), -b}, {a - cx, -b}};
  auto toward = [](P2 p, P2 q, double d) {
    double l = hypot(q.x - p.x, q.z - p.z);
    double k = std::min(d, l * .45) / l;
    return P2{p.x + (q.x - p.x) * k, p.z + (q.z - p.z) * k};
  };
  vector<P2> out;
  int n = int(c.size());
  for (int i = 0; i < n; i++) {
    P2 prev = c[(i + n - 1) % n], here = c[i], next = c[(i + 1) % n];
    P2 s = toward(here, prev, r), e = toward(here, next, r);
    for (int k = 0; k <= arc; k++) {
      double t = double(k) / arc, m = 1 - t;
      out.push_back({m * m * s.x + 2 * m * t * here.x + t * t * e.x,
                     m * m * s.z + 2 * m * t * here.z + t * t * e.z});
    }
    P2 after = c[(i + 2) % n];
    P2 s2 = toward(next, here, r);
    (void)after;
    for (int k = 1; k < flat; k++) {
      double t = double(k) / flat;
      out.push_back({e.x + (s2.x - e.x) * t, e.z + (s2.z - e.z) * t});
    }
  }
  out.push_back(out.front());
  return out;
}

P2 sample(const vector<P2>& pts, double u) {
  double f = u * (pts.size() - 1);
  int i = std::min(int(f), int(pts.size()) - 2);
  double t = f - i;
  return {pts[i].x + (pts[i + 1].x - pts[i].x) * t, pts[i].z + (pts[i + 1].z - pts[i].z) * t};
}

// مقطع رأسي: (y، مقياس)
struct Row { double y, k; };
Row rows(const vector<Row>& p, double v) {
  double f = v * (p.size() - 1);
  int i = std::min(int(f), int(p.size()) - 2);
  double t = f - i;
  return {p[i].y + (p[i + 1].y - p[i].y) * t, p[i].k + (p[i + 1].k - p[i].k) * t};
}

const vector<Row> BODY = {
  {-.950, .86}, {-.946, .925}, {-.934, .965}, {-.915, .990}, {-.885, 1.0},
  {-.60, 1.0}, {-.30, 1.0}, {0.0, 1.0}, {.14, 1.0},
  {.19, .992}, {.235, .968}, {.275, .925}, {.31, .865},
  {.34, .785}, {.362, .69}, {.376, .59}, {.385, .50}, {.392, .42}, {.394, .30}, {.395, .02}};

enum Scent { OUD, LUBAN, WARD };
struct Form { double a, b, cx, cz, r; };
const Form FORM[3] = {
  {.56, .34, .19, .17, .045},   // عود: ثماني حادّ الحواف
  {.53, .37, .25, .23, .17},    // لبان: حصاة مخدّدة ناعمة
  {.56, .33, .14, .13, .075},   // ورد: ملتوٍ كبتلة
};

double twist(Scent s, double y) { return s == WARD ? .42 * (y + .30) : 0.0; }
V turn(V p, double a) { return V{p.x * cos(a) + p.z * sin(a), p.y, -p.x * sin(a) + p.z * cos(a)}; }

// أخاديد عمودية للبان: تعمل على الموضع في المستوى حتى تبقى متصلة.
double flute(Scent s, double x, double z, double y) {
  if (s != LUBAN) return 1.0;
  double ang = atan2(z / .37, x / .53);
  double fade = std::max(0.0, std::min(1.0, (.20 - y) / .12)) * std::max(0.0, std::min(1.0, (y + .90) / .08));
  return 1.0 + .022 * fade * (cos(ang * 26) * .5 + .5);
}

// تقويس خفيف للأوجه حتى تنزلق الانعكاسات على الزجاج
P2 bulge(const Form& f, P2 p) {
  double qx = std::min(1.0, fabs(p.x) / f.a), qz = std::min(1.0, fabs(p.z) / f.b);
  return {p.x * (1 + .045 * (1 - qz * qz)), p.z * (1 + .16 * (1 - qx * qx))};
}

V bodyPoint(Scent s, const vector<P2>& o, double u, double v) {
  Row r = rows(BODY, v);
  P2 p = bulge(FORM[s], sample(o, u));
  double g = flute(s, p.x, p.z, r.y);
  // المقياس في العمق أقوى قليلًا عند الكتف
  return turn(V{p.x * r.k * g, r.y, -p.z * r.k * g}, twist(s, r.y));
}

// نقطة على الوجه الأمامي (+Z) مرفوعة بمقدار lift
V front(Scent s, double x, double y, double lift) {
  const Form& f = FORM[s];
  P2 p = bulge(f, {x, f.b});
  return turn(V{x, y, p.z * flute(s, x, p.z, y) + lift}, twist(s, y));
}

struct Scene {
  saql::Scene& s;
  template <class F>
  void add(const string& id, int nu, int nv, unsigned color, double rough, double metal,
           V travel, F fn, V pivot = NONE, V axis = UP, double angle = 0) {
    s.patch(id.c_str(), nu, nv, color, rough, metal, pivot, travel, axis, angle, fn);
  }
};

// سطح دوراني حول Y
template <class R>
void lathe(Scene& s, const string& id, int nu, const vector<Row>& prof, unsigned c, double rough,
           double metal, V travel, R radial, double angle = 0) {
  s.add(id, nu, int(prof.size()) - 1, c, rough, metal, travel, [=](double u, double v) {
    Row r = rows(prof, v);
    double a = u * saql::tau;
    double k = radial(a, r.y) * r.k;
    return V{k * cos(a), r.y, -k * sin(a)};
  }, NONE, UP, angle);
}
double round_(double, double) { return 1.0; }

// أنبوب رفيع يتبع مسارًا على الوجه الأمامي (نقوش بارزة معدنية)
template <class Path>
void stroke(Scene& s, const string& id, Scent sc, int nu, double radius, unsigned color, double rough,
            double metal, Path path) {
  s.add(id, nu, 8, color, rough, metal, NONE, [=](double u, double v) {
    const double h = 1e-4;
    P2 p = path(u), q = path(std::min(1.0, u + h)), o = path(std::max(0.0, u - h));
    double tx = q.x - o.x, ty = q.z - o.z, l = hypot(tx, ty);
    double nx = -ty / l, ny = tx / l;
    double a = v * saql::tau;
    double side = radius * cos(a);
    double lift = .004 + radius * .75 * sin(a);
    return front(sc, p.x + nx * side, p.z + ny * side, lift);
  });
}

void body(Scene& s, Scent sc, const string& tag, unsigned glass, double rough, double metal) {
  const Form& f = FORM[sc];
  auto o = sc == LUBAN ? octagon(f.a, f.b, f.cx, f.cz, f.r, 14, 22)
                       : octagon(f.a, f.b, f.cx, f.cz, f.r, 10, 20);
  int nu = int(o.size()) - 1;
  s.add("body_" + tag, nu, (int(BODY.size()) - 1) * (sc == WARD ? 2 : 1), glass, rough, metal, NONE,
        [=](double u, double v) { return bodyPoint(sc, o, u, v); });
  // قاعدة زجاجية سميكة منفصلة، تنزل عند تفكيك الأجزاء
  auto h = octagon(f.a * .985, f.b * .985, f.cx, f.cz, f.r, 8, 12);
  const vector<Row> HEEL = {{-1.030, .02}, {-1.028, .80}, {-1.020, .885}, {-1.000, .925},
                            {-.975, .925}, {-.958, .895}, {-.950, .86}, {-.949, .02}};
  s.add("heel_" + tag, int(h.size()) - 1, int(HEEL.size()) - 1, glass, .06, .35, V{0, -.30, 0},
        [=](double u, double v) {
          Row r = rows(HEEL, v);
          P2 p = bulge(f, sample(h, u));
          return turn(V{p.x * r.k, r.y, -p.z * r.k}, twist(sc, r.y));
        });
}

// شعار «المدى»: نصف شمس فوق خط الأفق، وأقواس تبتعد
void emblem(Scene& s, Scent sc, const string& tag, unsigned metalColor) {
  const double cy = -.30;
  auto gold = metalColor;
  // قرص نصف الشمس
  s.add("sun_" + tag, 36, 8, gold, .16, .92, NONE, [=](double u, double v) {
    double a = (1 - u) * PI, r = .004 + .086 * v;
    double dome = .016 * sqrt(std::max(0.0, 1 - v * v * .94));
    return front(sc, r * cos(a), cy + .018 + r * sin(a), .003 + dome);
  });
  auto arc = [](double R, double y0, double a0, double a1) {
    return [=](double u) {
      double a = a0 + (a1 - a0) * u;
      return P2{R * cos(a), y0 + R * sin(a)};
    };
  };
  stroke(s, "ring1_" + tag, sc, 48, .0105, gold, .16, .92, arc(.150, cy + .018, .06 * PI, .94 * PI));
  stroke(s, "ring2_" + tag, sc, 56, .008, gold, .16, .92, arc(.215, cy + .018, .13 * PI, .87 * PI));
  stroke(s, "line_" + tag, sc, 24, .013, gold, .16, .92, [=](double u) { return P2{-.285 + .57 * u, cy}; });
  stroke(s, "line2_" + tag, sc, 16, .008, gold, .16, .92, [=](double u) { return P2{-.17 + .34 * u, cy - .052}; });
  stroke(s, "line3_" + tag, sc, 8, .0065, gold, .16, .92, [=](double u) { return P2{-.075 + .15 * u, cy - .097}; });
}

// غطاء مجوّف: جدار خارجي، قمة، جدار داخلي، شفة
const V CAP_UP{0, 1.30, 0};
const double CAP_SPIN = 2.2;
template <class R>
void capShell(Scene& s, const string& tag, int nu, const vector<Row>& outer, unsigned color, double rough,
              double metal, R radial, double top = .93) {
  lathe(s, "capside_" + tag, nu, outer, color, rough, metal, CAP_UP, radial, CAP_SPIN);
  const vector<Row> INNER = {{top, .02}, {top - .005, .165}, {top - .03, .198}, {.60, .200}, {.428, .202}};
  lathe(s, "capin_" + tag, 48, INNER, 0x17120f, .55, .2, CAP_UP, round_, CAP_SPIN);
}

void caps(Scene& s) {
  // عود: خشب داكن مضلّع بحلقتي نحاس وقرص علوي
  const vector<Row> oud = {{.428, .205}, {.430, .262}, {.445, .272}, {.60, .272}, {.78, .268},
                           {.90, .262}, {.935, .250}, {.950, .225}};
  capShell(s, "oud", 192, oud, 0x4a2a12, .27, .2, [](double a, double y) {
    double fade = std::max(0.0, std::min(1.0, (y - .47) / .03)) * std::max(0.0, std::min(1.0, (.90 - y) / .03));
    return 1.0 - .038 * fade * pow(.5 + .5 * cos(a * 24), 3);
  });
  const vector<Row> oudTop = {{.950, .228}, {.962, .214}, {.968, .19}, {.962, .165}, {.968, .15}, {.976, .12}, {.978, .002}};
  lathe(s, "captop_oud", 72, oudTop, 0xc59a55, .15, .92, CAP_UP, round_, CAP_SPIN);
  const vector<Row> band = {{.466, .270}, {.470, .283}, {.482, .288}, {.494, .283}, {.498, .270}};
  lathe(s, "capring_oud", 96, band, 0xc59a55, .14, .93, CAP_UP, round_, CAP_SPIN);

  // لبان: قطرة راتنج فضّية مشطوفة الأوجه
  const vector<Row> lub = {{.428, .205}, {.431, .270}, {.450, .286}, {.53, .300}, {.62, .296},
                           {.72, .272}, {.81, .228}, {.89, .170}, {.95, .105}, {.99, .05}, {1.012, .002}};
  capShell(s, "luban", 120, lub, 0xc9d0cc, .17, .78, [](double a, double y) {
    double seg = saql::tau / 10;
    double twistA = a + (y - .43) * 1.1;
    double local = fmod(twistA, seg) - seg / 2;
    double facet = cos(seg / 2) / cos(local);
    double m = std::max(0.0, std::min(1.0, (y - .455) / .05));
    return 1.0 + (facet * 1.03 - 1.0) * m;
  }, .76);
  const vector<Row> lubRing = {{.438, .274}, {.444, .296}, {.456, .299}, {.466, .288}};
  lathe(s, "capring_luban", 96, lubRing, 0xc9d0cc, .2, .9, CAP_UP, round_, CAP_SPIN);

  // ورد: ذهب وردي ببتلات متراكبة ملتفّة
  const vector<Row> rose = {{.428, .205}, {.431, .250}, {.450, .264}, {.54, .292}, {.66, .306},
                            {.78, .298}, {.87, .268}, {.925, .225}, {.945, .19}};
  capShell(s, "ward", 160, rose, 0xd29c86, .17, .86, [](double a, double y) {
    double t = a * 8 + (y - .43) * 9.0;
    double petal = pow(fabs(sin(t / 2)), .55);
    double m = std::max(0.0, std::min(1.0, (y - .46) / .08));
    return 1.0 - .075 * m * (1 - petal);
  });
  const vector<Row> roseTop = {{.945, .192}, {.925, .17}, {.928, .14}, {.952, .13}, {.938, .105}, {.945, .08},
                               {.975, .07}, {.99, .04}, {.996, .002}};
  s.add("captop_ward", 96, int(roseTop.size()) - 1, 0xd29c86, .16, .88, CAP_UP, [=](double u, double v) {
    Row r = rows(roseTop, v);
    double a = u * saql::tau;
    double k = r.k * (1 - .10 * pow(1 - fabs(sin(a * 3 + r.y * 40)), 2) * (r.k > .05 ? 1 : 0));
    return V{k * cos(a), r.y, -k * sin(a)};
  }, NONE, UP, CAP_SPIN);
  const vector<Row> roseRing = {{.436, .255}, {.442, .274}, {.454, .277}, {.464, .262}};
  lathe(s, "capring_ward", 96, roseRing, 0xd29c86, .2, .9, CAP_UP, round_, CAP_SPIN);
}

// الأجزاء الداخلية المشتركة: طوق، ساق، مضخة، أنبوب السحب. الألوان تتبدّل من الواجهة.
void pump(Scene& s) {
  const V collarUp{0, .55, 0}, headUp{0, .80, 0};
  const unsigned M = 0xc59a55;
  const vector<Row> collar = {{.392, .02}, {.393, .215}, {.402, .232}, {.418, .236}, {.424, .222}, {.430, .196},
                              {.440, .190}, {.490, .190}, {.502, .182}, {.506, .150}, {.507, .06}};
  lathe(s, "collar", 120, collar, M, .15, .9, collarUp, [](double a, double y) {
    return (y > .442 && y < .488) ? 1.0 - .025 * pow(.5 + .5 * cos(a * 40), 2) : 1.0;
  });
  const vector<Row> stem = {{.505, .046}, {.56, .046}, {.585, .046}};
  lathe(s, "stem", 32, stem, 0xe7e2da, .2, .85, headUp, round_);
  const vector<Row> head = {{.580, .02}, {.582, .096}, {.592, .112}, {.610, .116}, {.690, .116},
                            {.708, .108}, {.716, .085}, {.712, .06}, {.710, .002}};
  lathe(s, "head", 64, head, M, .16, .9, headUp, round_);
  // فوهة الرذاذ: حلقة وثقب داكن على وجه الرأس
  s.add("nozzle", 24, 6, 0x0c0a09, .7, .1, headUp, [](double u, double v) {
    double a = u * saql::tau, r = .002 + .022 * v;
    return V{r * cos(a), .652 + r * sin(a), .1175 + .006 * (1 - v)};
  });
  s.add("nozzlering", 32, 8, 0xe7e2da, .2, .9, headUp, [](double u, double v) {
    double a = u * saql::tau, b = v * saql::tau, r = .030 + .008 * cos(b);
    return V{r * cos(a), .652 + r * sin(a), .1175 + .008 * sin(b)};
  });
  // أنبوب السحب: داخل القنينة، يظهر حين تُرفع المضخة
  const vector<Row> tube = {{-.42, .002}, {-.419, .024}, {-.40, .028}, {-.36, .019}, {.05, .019}, {.40, .019}};
  lathe(s, "tube", 20, tube, 0xd8dcd8, .15, .35, collarUp, round_);
}
}  // namespace

void product(saql::Scene& sc) {
  Scene s{sc};
  body(s, OUD, "oud", 0x42200e, .07, .12);
  emblem(s, OUD, "oud", 0xd2a75e);
  body(s, LUBAN, "luban", 0x7f998b, .54, .12);
  emblem(s, LUBAN, "luban", 0xe9ece8);
  body(s, WARD, "ward", 0x7d1f3b, .09, .15);
  emblem(s, WARD, "ward", 0xdca890);
  pump(s);
  caps(s);
}
