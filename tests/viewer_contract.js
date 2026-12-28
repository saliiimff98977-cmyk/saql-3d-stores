// Runs engine/viewer.js against a recording WebGL stub. Usage: node viewer_contract.js <viewer.js>
const assert = require('assert'), fs = require('fs'), vm = require('vm');
const window = {devicePixelRatio: 1};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {window, console});

let drawn = [], shadowed = [], colors = [], target = null;
const gl = new Proxy({}, {get: (_, key) => {
  if (key === 'drawElements') return (mode, count) => (target ? shadowed : drawn).push(count);
  if (key === 'bindFramebuffer') return (kind, framebuffer) => { target = framebuffer; };
  if (key === 'checkFramebufferStatus') return () => 1;  // equals FRAMEBUFFER_COMPLETE below
  if (key === 'uniform3f') return (location, ...rgb) => colors.push(rgb.map(c => Math.round(c * 255)));
  if (key === 'isContextLost') return () => false;
  if (key === 'getError') return () => 0;
  if (key === 'NO_ERROR') return 0;
  return /^[A-Z_0-9]+$/.test(key) ? 1 : () => ({});
}});
const canvas = {getContext: () => gl, addEventListener() {}, removeEventListener() {}, dataset: {}, clientWidth: 10, clientHeight: 10};
const part = (id, n) => ({id, color: 0x102030, rough: 1, metal: 0, pivot: [0, 0, 0], travel: [0, 0, 0], axis: [0, 1, 0],
  angle: 0, vertices: [0, 0, 0, 0, 0, 1], indices: Array(n).fill(0)});
const view = window.saql(canvas, {build: 'b', parts: [part('a', 3), part('c', 6)]});
const run = options => {
  drawn = []; shadowed = []; colors = []; view.draw(options);
  assert.deepStrictEqual(shadowed, drawn, 'shadow pass and color pass must draw the same parts');
  return [...drawn];
};

assert.deepStrictEqual(run({}), [3, 6]);
assert.deepStrictEqual(run({omit: ['a']}), [6]);
run({colors: {a: '#216353', c: 0xB32351}});
assert.deepStrictEqual(colors, [[0x21, 0x63, 0x53], [0xB3, 0x23, 0x51]]);
for (const bad of [{omit: ['x']}, {omit: ['a', 'c']}, {omit: 'a'}, {colors: {x: 0}}, {parts: {x: 1}}, {colors: {a: '#fff'}},
                   {colors: {a: '216353'}}, {colors: {a: -1}}, {colors: {a: 1.5}}, {progress: NaN}]) {
  assert.throws(() => run(bad), /SAQL/, JSON.stringify(bad));
  assert.deepStrictEqual(drawn, [], 'nothing may be drawn for ' + JSON.stringify(bad));
}
console.log('viewer contract OK');
