// WebGL 2 runtime. The page owns branding, layout, accessible controls and gestures.
// draw() takes the same colors / parts / omit contract as views.json (native.py).
// Light, material, tone curve and shadows mirror engine/render.cpp: change both
// together and run tools/parity.py.
window.saql = function(canvas, scene=window.SAQL_SCENE) {
  const gl=canvas.getContext("webgl2",{alpha:true,antialias:true});
  if(!gl||gl.isContextLost()||!scene?.parts?.length) throw Error("SAQL needs WebGL 2 and a built scene");
  const ids=new Set(scene.parts.map(p=>p.id));
  const SHADOW=1536; // Same map size as render.cpp.
  let program,u,depth,du,shadowMap,shadowTarget,meshes,extents=new Map(),ready=false,last=null,draws=0;
  function build(){
    function link(vertex,fragment){
      const result=gl.createProgram();
      for(const [type,body] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
        const s=gl.createShader(type);
        gl.shaderSource(s,"#version 300 es\nprecision highp float;\n"+body.join("\n"));
        gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(result,s);gl.deleteShader(s);
      }
      gl.linkProgram(result);
      if(!gl.getProgramParameter(result,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(result));
      return result;
    }
    function locations(target,names){
      return Object.fromEntries(names.split(" ").map(k=>[k,gl.getUniformLocation(target,k)]));
    }
    // Shared by both passes: rigid part motion, then the camera orbit.
    const motion=[
      "layout(location=0) in vec3 position; layout(location=1) in vec3 normal; layout(location=2) in vec2 detail;",
      "uniform vec3 pivot,travel,axis; uniform float angle,t,yaw,pitch;",
      "vec3 rot(vec3 v,vec3 a,float r){return v*cos(r)+cross(a,v)*sin(r)+a*dot(a,v)*(1.-cos(r));}",
      "vec3 orbit(vec3 v){return rot(rot(v,vec3(0,1,0),yaw),vec3(1,0,0),pitch);}",
      "vec3 place(){return orbit(rot(position-pivot,axis,angle)+pivot+travel*t);}"
    ];
    // The key light is fixed relative to the camera, as in render.cpp.
    const light=[
      "const vec3 KEY=normalize(vec3(-.72,1.,.75));",
      "const vec3 AXIS_X=normalize(cross(vec3(0,1,0),KEY));",
      "const vec3 UP=cross(KEY,AXIS_X);"
    ];
    program=link([...motion,
      "uniform float distanceZ,aspect,pan;",
      "out vec3 N; out vec3 P; out vec2 D;",
      "void main(){",
      " P=place(); N=orbit(rot(normal,axis,angle)); D=detail;",
      " float z=distanceZ-P.z;",
      " gl_Position=vec4(2.6*P.x/aspect,2.6*(P.y+pan),1.002*z-.2002,z);",
      "}"
    ],[
      "precision highp sampler2D;",
      "in vec3 N; in vec3 P; in vec2 D; out vec4 frag;",
      "uniform vec3 base; uniform float rough,metal,env,distanceZ,extent,pan;",
      "uniform sampler2D shadowMap;",
      ...light,
      "float visibility(vec3 p,float cosine){",
      " float scale=.485*"+SHADOW+".0/extent;",
      " vec2 q="+SHADOW+".0*.5+scale*vec2(dot(p,AXIS_X),dot(p,UP));",
      " float bias=(1.35+3.*(1.-abs(cosine)))/scale, depth=dot(p,KEY), lit=0.;",
      " for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){",
      "  ivec2 at=ivec2(int(q.x)+i,int(q.y)+j);",
      "  if(any(lessThan(at,ivec2(0)))||any(greaterThanEqual(at,ivec2("+SHADOW+")))) lit+=1.;",
      "  else if((1.-2.*texelFetch(shadowMap,at,0).r)*extent<depth+bias) lit+=1.;",
      " }",
      " return lit/25.;",
      "}",
      "float studio(vec3 r){",
      " float az=atan(r.x,r.z), soft=.05+.55*rough*rough;",
      " float tall=smoothstep(-.55-soft,-.55+soft,r.y)*(1.-smoothstep(.78-soft,.78+soft,r.y));",
      " float wide=(1.-smoothstep(.26-soft,.26+soft,abs(az+.95)))*tall;",
      " float thin=(1.-smoothstep(.10-soft,.10+soft,abs(az-1.35)))*tall;",
      " float top=smoothstep(.62-soft,.62+soft,r.y), ground=1.-smoothstep(-.55-soft,-.2+soft,r.y);",
      " return .14+1.15*wide+.8*thin+.55*top+.2*ground;",
      "}",
      "void main(){",
      " vec3 v=normalize(vec3(0,-pan,distanceZ)-P), n=normalize(N);",
      " if(dot(n,v)<0.) n=-n;",
      " vec3 r=n*(2.*dot(v,n))-v;",
      " vec3 albedo=pow(base,vec3(2.2));",
      " float nv=clamp(dot(n,v),0.,1.), k=dot(n,KEY), seen=visibility(P,k);",
      " float ao=D.x, tint=D.y;",
      " float soft=.425+.115*n.y+.14*n.z+.075*n.x, wrap=.22*rough*(1.-metal);",
      " float diffuse=(soft+wrap+.76*clamp(k*.75+.25,0.,1.)*(.38+.62*seen))*(.61+.39*ao)*tint;",
      " float gloss=pow(clamp(dot(r,KEY),0.,1.),4.+112.*(1.-rough)*(1.-rough));",
      " float edge=pow(clamp(dot(r,normalize(vec3(.8,.46,-.39))),0.,1.),3.+46.*(1.-rough)*(1.-rough));",
      " float spec=(.26+.15*r.y+(5.*gloss*seen+2.25*edge)*(1.-.78*rough))*(.4+.6*ao);",
      " vec3 f0=mix(vec3(.036),albedo,metal);",
      " vec3 F=f0+(1.-f0)*pow(1.-nv,5.);",
      " vec3 c=albedo*diffuse*(1.-metal)*vec3(1.03,1.,.986)+F*.85*spec*(1.-.6*env*metal);",
      " if(env>0.) c+=F*studio(normalize(r))*env*(.4+.6*ao)*tint;",
      " c=mix(c,1.-.24*exp(-4.166667*(c-.76)),step(.76,c));", // Highlight shoulder.
      " frag=vec4(pow(max(c,vec3(0.)),vec3(1./2.2)),1.);",
      "}"
    ]);
    depth=link([...motion,
      "uniform float extent;",
      ...light,
      "void main(){",
      " vec3 p=place();",
      " gl_Position=vec4(.97*dot(p,AXIS_X)/extent,.97*dot(p,UP)/extent,-dot(p,KEY)/extent,1.);",
      "}"
    ],["void main(){}"]);
    u=locations(program,"pivot travel axis angle t yaw pitch distanceZ aspect base rough metal env pan extent shadowMap");
    du=locations(depth,"pivot travel axis angle t yaw pitch extent");
    shadowMap=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,shadowMap);
    gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,SHADOW,SHADOW);
    for(const k of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D,k,gl.NEAREST);
    shadowTarget=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,shadowTarget);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,shadowMap,0);
    gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw Error("SAQL shadow map unavailable");
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    meshes=scene.parts.map(p=>{
      const vao=gl.createVertexArray();gl.bindVertexArray(vao);
      const buffers=[];
      function upload(target,data) {
        const buffer=gl.createBuffer();gl.bindBuffer(target,buffer);
        gl.bufferData(target,data,gl.STATIC_DRAW);buffers.push(buffer);
      }
      upload(gl.ARRAY_BUFFER,new Float32Array(p.vertices));
      for(let i=0;i<2;i++){
        gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,i*12);
      }
      // Optional per-vertex [AO, tint, u, v], scaled as native.py does.
      if(p.detail){
        upload(gl.ARRAY_BUFFER,Float32Array.from({length:p.vertices.length/3},(_,i)=>i%2?p.detail[i*2-1]/180:p.detail[i*2]/255));
        gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,2,gl.FLOAT,false,0,0);
      }
      upload(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(p.indices));
      return {p,vao,buffers};
    });
    gl.bindVertexArray(null);
    gl.vertexAttrib2f(2,1,1); // Parts without detail: no occlusion, no tint.
    extents=new Map();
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
  // Largest distance from the origin after part motion; sizes the shadow map.
  function extentOf(p,t,turn){
    const cached=extents.get(p);
    if(cached&&cached.t===t&&cached.turn===turn) return cached.value;
    const c=Math.cos(turn),s=Math.sin(turn),[ax,ay,az]=p.axis,v=p.vertices;
    let value=0;
    for(let i=0;i<v.length;i+=6){
      const x=v[i]-p.pivot[0],y=v[i+1]-p.pivot[1],z=v[i+2]-p.pivot[2],along=(ax*x+ay*y+az*z)*(1-c);
      value=Math.max(value,Math.hypot(
        x*c+(ay*z-az*y)*s+ax*along+p.pivot[0]+p.travel[0]*t,
        y*c+(az*x-ax*z)*s+ay*along+p.pivot[1]+p.travel[1]*t,
        z*c+(ax*y-ay*x)*s+az*along+p.pivot[2]+p.travel[2]*t));
    }
    extents.set(p,{t,turn,value});
    return value;
  }
  function draw(options={}){
    const {yaw=0,pitch=0,distance=4,pan=0,progress=0,parts={},colors={},omit=[],spin={}}=options;
    if(![yaw,pitch,distance,pan,progress,...Object.values(parts),...Object.values(spin)].every(Number.isFinite))
      throw Error("SAQL camera and progress values must be finite numbers");
    if(!Array.isArray(omit)) throw Error("SAQL omit must be a list of mesh ids");
    known(omit);known(Object.keys(colors));known(Object.keys(parts));known(Object.keys(spin));
    const hidden=new Set(omit);
    if(hidden.size===ids.size) throw Error("SAQL view omits every part");
    const tint=new Map(scene.parts.map(p=>[p.id,color(colors[p.id]??p.color)]));
    last=options;
    if(!ready||gl.isContextLost()) return false;
    const dpr=Math.min(2,window.devicePixelRatio||1);
    const w=Math.max(1,Math.round(canvas.clientWidth*dpr)),h=Math.max(1,Math.round(canvas.clientHeight*dpr));
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;}
    const shown=meshes.filter(({p})=>!hidden.has(p.id)).map(m=>{
      const t=parts[m.p.id]??progress;
      return {...m,t,turn:m.p.angle*t+(spin[m.p.id]??0)};
    });
    const extent=Math.max(.01,...shown.map(({p,t,turn})=>extentOf(p,t,turn)));
    function pass(at,material){
      for(const {p,vao,t,turn} of shown){
        gl.bindVertexArray(vao);
        for(const k of ["axis","pivot","travel"]) gl.uniform3fv(at[k],p[k]);
        gl.uniform1f(at.angle,turn);gl.uniform1f(at.t,t);
        if(material) material(p);
        gl.drawElements(gl.TRIANGLES,p.indices.length,gl.UNSIGNED_INT,0);
      }
    }
    function frame(at){
      gl.uniform1f(at.yaw,yaw);gl.uniform1f(at.pitch,pitch);gl.uniform1f(at.extent,extent);
    }
    gl.enable(gl.DEPTH_TEST);
    gl.bindFramebuffer(gl.FRAMEBUFFER,shadowTarget);
    gl.viewport(0,0,SHADOW,SHADOW);gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(depth);frame(du);pass(du);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.viewport(0,0,w,h);gl.useProgram(program);frame(u);
    gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform1f(u.aspect,w/h);gl.uniform1f(u.distanceZ,distance);gl.uniform1f(u.pan,pan);
    gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,shadowMap);gl.uniform1i(u.shadowMap,0);
    pass(u,p=>{
      const c=tint.get(p.id);
      gl.uniform3f(u.base,((c>>16)&255)/255,((c>>8)&255)/255,(c&255)/255);
      gl.uniform1f(u.rough,p.rough);gl.uniform1f(u.metal,p.metal);gl.uniform1f(u.env,p.env??0);
    });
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
    for(const m of meshes){for(const b of m.buffers)gl.deleteBuffer(b);gl.deleteVertexArray(m.vao);}
    gl.deleteFramebuffer(shadowTarget);gl.deleteTexture(shadowMap);
    gl.deleteProgram(program);gl.deleteProgram(depth);
  }
  return {draw,dispose,lost:()=>!ready||gl.isContextLost()};
};
