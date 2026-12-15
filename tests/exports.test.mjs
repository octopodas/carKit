import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync, readFileSync} from 'node:fs';
import {inspect} from '../tools/inspect.mjs';

function glbMetadata(file) {
  const glb = readFileSync(file);
  return JSON.parse(glb.toString('utf8',20,20+glb.readUInt32LE(12)));
}

const near = (a,b,tol=.001) => assert(Math.abs(a-b)<tol, a+' vs '+b);
const id = 'classic-saloon';
const base = 'build/final/'+id+'/'+id;
test(id+' • compressed and portable files agree on dimensions, finish and pivots',
  {skip:!existsSync(base+'.glb') && 'Run python3 car.py build '+id}, async ()=>{
    const cfg = JSON.parse(readFileSync('cars/'+id+'/car.json'));
    const compressed = await inspect(base+'.glb',cfg);
    const portable = await inspect(base+'-portable.glb',cfg);
    assert(compressed.meshopt && !portable.meshopt);
    assert(compressed.bytes<portable.bytes);
    assert.deepEqual(compressed.nodes,portable.nodes);
    assert.equal(compressed.triangles,portable.triangles);
    for (const prop of ['length','height','width','wheelbase']) near(compressed.metres[prop],portable.metres[prop]);
    near(compressed.metres.ground,0,.005);
    const json = glbMetadata(base+'.glb');
    // The drawing gives the width across wings. The workshop's overall
    // bounds include the driver's mirror and the passenger door handles.
    const raw = glbMetadata(base+'-portable.glb');
    const root = raw.nodes.find(n=>n.name==='body');
    const shell = raw.meshes[raw.nodes[root.children[0]].mesh];
    const paint = shell.primitives.find(p=>raw.materials[p.material].name==='Traffic paint');
    const bounds = raw.accessors[paint.attributes.POSITION];
    near(bounds.max[2]-bounds.min[2],1.625);
    near(compressed.metres.width,1.650,.002);
    const mat = name => json.materials.find(m=>m.name===name);
    assert.equal(mat('Traffic glazing').alphaMode,'BLEND');
    assert(mat('Traffic paint').extensions.KHR_materials_clearcoat);
    assert(mat('Instrument faces').pbrMetallicRoughness.baseColorTexture);
    assert(mat('Brake disc steel'));
    assert(!json.nodes.some(n=>n.extras?.occupant));
    near(compressed.metres.length,4.030,.003);
    near(compressed.metres.height,1.420,.003);
    near(compressed.metres.wheelbase,2.420);
    for (const [axle,track] of [['F',1.330],['R',1.300]]) {
      for (const sign of [-1,1]) {
        const pivot = compressed.nodes['wheel_'+axle+(sign>0?'L':'R')].pivot;
        near(pivot[2],sign*track/2);
        near(pivot[1],.29);
      }
    }
    assert.equal(Object.keys(compressed.nodes).length,12);
    assert(compressed.nodes.steering_wheel.steering_axis);
    for (const name of ['front_left','front_right','rear_left','rear_right','hood','trunk'])
      assert(compressed.nodes[name].hinge_angle>1);
  });
