// WebGL 2 runtime. The page owns branding, layout, accessible controls and gestures.
// draw() takes the same colors / parts / omit contract as views.json (native.py).
window.saql = function(canvas, scene=window.SAQL_SCENE) {
  const gl=canvas.getContext("webgl2",{alpha:true,antialias:true});
  if(!gl||gl.isContextLost()||!scene?.parts?.length) throw Error("SAQL needs WebGL 2 and a built scene");
  const ids=new Set(scene.parts.map(p=>p.id));
  let program,u,meshes,ready=false,last=null,draws=0;
  function build(){
    program=gl.createProgram();
    function shader(type,body) {
      const s=gl.createShader(type);
      gl.shaderSource(s,"#version 300 es\nprecision highp float;\n"+body);
      gl.compileShader(s);
      if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(program,s);gl.deleteShader(s);
    }
    shader(gl.VERTEX_SHADER,[
      "layout(location=0) in vec3 position; layout(location=1) in vec3 normal;",
      "uniform vec3 pivot,travel,axis; uniform float angle,t,yaw,pitch,distanceZ,aspect;",
      "out vec3 N; out vec3 V;",
      "vec3 rot(vec3 v,vec3 a,float r){return v*cos(r)+cross(a,v)*sin(r)+a*dot(a,v)*(1.-cos(r));}",
      "vec3 orbit(vec3 v){return rot(rot(v,vec3(0,1,0),yaw),vec3(1,0,0),pitch);}",
      "void main(){",
      " vec3 p=orbit(rot(position-pivot,axis,angle*t)+pivot+travel*t);",
      " N=orbit(rot(normal,axis,angle*t)); V=vec3(0,0,distanceZ)-p;",
      " gl_Position=vec4(2.6*p.x/aspect,2.6*p.y,1.002*V.z-.2002,V.z);",
      "}"
    ].join("\n"));
    shader(gl.FRAGMENT_SHADER,[
      "in vec3 N; in vec3 V; out vec4 frag;",
      "uniform vec3 base; uniform float rough,metal;",
      "void main(){",
      " vec3 n=normalize(gl_FrontFacing?N:-N), v=normalize(V), r=reflect(-v,n);",
      " vec3 albedo=pow(base,vec3(2.2));",
      " float key=max(0.,dot(n,normalize(vec3(-.7,1.,.6))));",
      " float fill=.30+.16*n.y+.16*n.x;",
      " float band=pow(max(0.,dot(r,normalize(vec3(-.7,.85,.45)))),mix(95.,3.,rough));",
      " float rim=pow(max(0.,dot(r,normalize(vec3(.86,.3,-.4)))),mix(44.,2.,rough));",
      " vec3 f0=mix(vec3(.042),albedo,metal);",
      " vec3 F=f0+(1.-f0)*pow(1.-clamp(dot(n,v),0.,1.),5.);",
      " vec3 c=albedo*(1.-metal)*(fill+.85*key)+F*(.25+.18*r.y+(5.*band+2.*rim)*(1.-.78*rough));",
      // MADA: studio softboxes for polished surfaces (rough < .2). Mirrored in render.cpp.
      " float gate=clamp((.2-rough)/.1,0.,1.);",
      " if(gate>0.){",
      "  float az=atan(r.x,r.z);",
      "  float h=smoothstep(-.75,-.25,r.y)*(1.-smoothstep(.45,.85,r.y));",
      "  float s1=(1.-smoothstep(.07,.17,abs(az+.80)))*h;",
      "  float s2=(1.-smoothstep(.03,.09,abs(az+1.38)))*h;",
      "  float s3=(1.-smoothstep(.10,.30,abs(az-1.22)))*h;",
      "  float top=smoothstep(.62,.92,r.y);",
      "  float sweep=(1.-smoothstep(.0,.75,abs(az-.22+.55*r.y)))*h;",
      "  vec3 tint=mix(vec3(1.),albedo*1.6,metal);",
      "  c+=gate*tint*(.62*s1+.34*s2+.20*s3+.30*top+.030*sweep);",
      "  c+=gate*(1.-metal)*albedo*pow(clamp(dot(n,v),0.,1.),4.)*(.9-.6*clamp(n.y+.3,0.,1.));",
      " }",
      " frag=vec4(pow(max(c,vec3(0.))/(1.+.32*max(c,vec3(0.))),vec3(1./2.2)),1.);",
      "}"
    ].join("\n"));
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    u={};
    for(const k of "pivot travel axis angle t yaw pitch distanceZ aspect base rough metal".split(" "))
      u[k]=gl.getUniformLocation(program,k);
    meshes=scene.parts.map(p=>{
      const vao=gl.createVertexArray();gl.bindVertexArray(vao);
      function upload(target,data) {
        const buffer=gl.createBuffer();gl.bindBuffer(target,buffer);
        gl.bufferData(target,data,gl.STATIC_DRAW);return buffer;
      }
      const vb=upload(gl.ARRAY_BUFFER,new Float32Array(p.vertices));
      const ib=upload(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(p.indices));
      for(let i=0;i<2;i++){
        gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,i*12);
      }
      return {p,vao,vb,ib};
    });
    ready=true;
  }
  function color(value){
    if(Number.isInteger(value)&&value>=0&&value<=0xffffff) return value;
    if(typeof value==="string"&&/^#[0-9a-f]{6}$/i.test(value)) return parseInt(value.slice(1),16);
    throw Error("SAQL invalid color "+value+': use an integer 0..0xFFFFFF or "#RRGGBB"');
  }
  function known(names){
    for(const id of names) if(!ids.has(id)) throw Error("SAQL unknown mesh id "+id);
  }
  function draw(options={}){
    const {yaw=0,pitch=0,distance=4,progress=0,parts={},colors={},omit=[]}=options;
    if(![yaw,pitch,distance,progress,...Object.values(parts)].every(Number.isFinite))
      throw Error("SAQL camera and progress values must be finite numbers");
    if(!Array.isArray(omit)) throw Error("SAQL omit must be a list of mesh ids");
    known(omit);known(Object.keys(colors));known(Object.keys(parts));
    const hidden=new Set(omit);
    if(hidden.size===ids.size) throw Error("SAQL view omits every part");
    const tint=new Map(scene.parts.map(p=>[p.id,color(colors[p.id]??p.color)]));
    last=options;
    if(!ready||gl.isContextLost()) return false;
    const dpr=Math.min(2,window.devicePixelRatio||1);
    const w=Math.max(1,Math.round(canvas.clientWidth*dpr)),h=Math.max(1,Math.round(canvas.clientHeight*dpr));
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    gl.viewport(0,0,w,h);gl.useProgram(program);gl.enable(gl.DEPTH_TEST);
    gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform1f(u.aspect,w/h);gl.uniform1f(u.distanceZ,distance);
    gl.uniform1f(u.yaw,yaw);gl.uniform1f(u.pitch,pitch);
    for(const {p,vao} of meshes){
      if(hidden.has(p.id)) continue;
      gl.bindVertexArray(vao);
      for(const k of ["axis","pivot","travel"]) gl.uniform3fv(u[k],p[k]);
      for(const k of ["angle","rough","metal"]) gl.uniform1f(u[k],p[k]);
      const c=tint.get(p.id);
      gl.uniform3f(u.base,((c>>16)&255)/255,((c>>8)&255)/255,(c&255)/255);
      gl.uniform1f(u.t,parts[p.id]??progress);
      gl.drawElements(gl.TRIANGLES,p.indices.length,gl.UNSIGNED_INT,0);
    }
    if(!draws && gl.getError()!==gl.NO_ERROR)throw Error("SAQL draw failed");
    canvas.dataset.saqlBuild=scene.build; canvas.dataset.saqlFrames=String(++draws);
    return true;
  }
  // Registered before any page listener, so GPU objects exist again when the page reacts.
  function onLost(event){event.preventDefault();ready=false;}
  function onRestored(){
    try{build();if(last&&canvas.clientWidth)draw(last);}
    catch(error){ready=false;console.warn("SAQL could not restore WebGL",error);}
  }
  build();
  canvas.addEventListener("webglcontextlost",onLost);
  canvas.addEventListener("webglcontextrestored",onRestored);
  function dispose(){
    canvas.removeEventListener("webglcontextlost",onLost);
    canvas.removeEventListener("webglcontextrestored",onRestored);
    ready=false;
    for(const m of meshes){gl.deleteBuffer(m.vb);gl.deleteBuffer(m.ib);gl.deleteVertexArray(m.vao);}
    gl.deleteProgram(program);
  }
  return {draw,dispose,lost:()=>!ready||gl.isContextLost()};
};
