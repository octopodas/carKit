// Load the actual GLB, including Meshopt decoding, with the same loader as the viewer.
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { Box3, Vector3, Texture } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

export async function inspect(file, config = {}, baked = true) {
  const bytes = readFileSync(file);
  assert.equal(bytes.toString('ascii', 0, 4), 'glTF', 'invalid GLB header');
  assert.equal(bytes.readUInt32LE(8), bytes.length, 'incomplete GLB');
  const json = JSON.parse(bytes.toString('utf8', 20, 20 + bytes.readUInt32LE(12)));
  for (const resource of [...json.buffers, ...(json.images ?? [])])
    assert(!resource.uri, 'expected embedded resources');
  assert(!json.skins?.length && !json.animations?.length, 'unexpected rig or animation');
  // Node has no HTMLImageElement. The browser test covers actual texture uploads.
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
    .register(() => ({ name: 'node-textures', loadTexture: async () => new Texture() }));
  const {scene} = await loader.parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length), '');
  const bounds = new Box3().setFromObject(scene, true);
  const size = bounds.getSize(new Vector3());
  assert(size.toArray().every(n => Number.isFinite(n) && n > 0), 'invalid extents');
  const nodes = Object.create(null);
  const materials = new Set();
  let triangles = 0, primitives = 0;
  scene.traverse(node => {
    if (node.isMesh) {
      const geom = node.geometry;
      triangles += (geom.index?.count ?? geom.attributes.position.count)/3;
      primitives++;
      materials.add(node.material.name);
    }
    const meta = node.userData;
    if (!meta.part || node.name !== meta.part) return;
    const entry = nodes[node.name] = {pivot: node.getWorldPosition(new Vector3()).toArray()};
    for (const tag of ['hinge_axis', 'steering_axis']) {
      if (!(tag in meta)) continue;
      assert.equal(meta[tag].length, 3);
      assert(Math.abs(Math.hypot(...meta[tag])-1) < .001, node.name+' axis must have unit length');
      entry[tag] = meta[tag];
    }
    if (meta.hinge_axis) {
      assert(Number.isFinite(meta.hinge_angle), 'missing angle for '+node.name);
      entry.hinge_angle = meta.hinge_angle;
    }
  });
  assert(triangles > 0 && Number.isInteger(triangles), 'expected triangle meshes');
  assert(triangles <= (config.max_triangles ?? Infinity), triangles+' triangles exceed the configured budget');
  assert(nodes.body, 'missing body');
  const wheels = config.wheels ?? ['wheel_FL','wheel_FR','wheel_RL','wheel_RR'];
  for (const name of wheels) assert(nodes[name], 'missing wheel assembly '+name);
  let wheelbase;
  if (nodes.wheel_FL && nodes.wheel_FR && nodes.wheel_RL && nodes.wheel_RR) {
    for (const ax of ['F','R']) {
      const [x,y,z] = nodes['wheel_'+ax+'L'].pivot;
      const [rx,ry,rz] = nodes['wheel_'+ax+'R'].pivot;
      assert(z>0 && rz<0 && Math.abs(x-rx)<.001 && Math.abs(ry-y)<.001, ax+' wheel pivots misaligned');
    }
    wheelbase = nodes.wheel_RL.pivot[0]-nodes.wheel_FL.pivot[0];
    assert(wheelbase>0, 'expected nose along -X');
    if (config.dimensions) {
      const d = config.dimensions;
      for (const [k,v] of Object.entries({length:size.x,width:size.z,height:size.y,wheelbase})) {
        assert(Math.abs(v-d[k]) < (k==='wheelbase' ? .002 : .03), k+' outside target: '+v+' vs '+d[k]);
      }
    }
  }
  const shadow = scene.getObjectByName('body').userData.contact_shadow;
  if (baked) {
    assert(shadow?.shadow_width>0 && shadow?.shadow_length>0, 'missing shadow metadata');
    assert(json.materials.some(m => m.occlusionTexture), 'missing AO map');
    assert(statSync(join(dirname(file),basename(dirname(file))+'-shadow.png')).size>100, 'missing contact shadow');
  }
  return {title:config.title, bytes:bytes.length, triangles, primitives, materials:[...materials].sort(),
    meshopt:json.extensionsUsed?.includes('EXT_meshopt_compression') ?? false,
    metres:{length:size.x,width:size.z,height:size.y,wheelbase,ground:bounds.min.y}, nodes, shadow};
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, spec, mode] = process.argv.slice(2);
  const report = await inspect(file, JSON.parse(readFileSync(spec,'utf8')), mode !== 'draft');
  console.log(JSON.stringify(report,null,2));
}
