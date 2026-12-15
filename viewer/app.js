import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';

const $ = s => document.querySelector(s);
const field = name => $('#new').elements.namedItem(name);
const picker = $('#models');
const status = $('#status');
const canvas = $('canvas');
const scene = new T.Scene();
const renderer = new T.WebGLRenderer({canvas,antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
renderer.toneMapping = T.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
const camera = new T.PerspectiveCamera(30,1,.025,120);
const orbit = new OrbitControls(camera,canvas);
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const grid = new T.GridHelper(40,80,0x82948b,0x9caea3);
grid.material.transparent = true;
grid.material.opacity = .35;
grid.visible = false;
scene.add(grid);
const key = new T.DirectionalLight(0xfff6ea,1.8);
key.position.set(-5,7,3);
scene.add(key,new T.HemisphereLight(0xe5f2ff,0xdedbcf,.85));

let catalog,model,home,shadow,view='studio',generation=0;
const render = () => renderer.render(scene,camera);
const views = {studio:[-.81,.29,1],side:[0,.045,1],front:[-1,.04,0],rear:[1,.04,0],top:[0,1,.0001]};
function aim(name) {
  view = name;
  for (const b of document.querySelectorAll('nav button')) b.setAttribute('aria-pressed',b.dataset.view===view);
  if (!home) return;
  const {size,center} = home;
  const dir = new T.Vector3(...views[name]).normalize();
  const headOn = ['front','rear'].includes(name);
  const height = name==='top' ? size.z : size.y;
  const span = headOn ? size.z : size.x;
  const distance = Math.max(height*1.67,span*1.24/camera.aspect)/(2*Math.tan(Math.PI/12)) +
                   (headOn?size.x/2:name==='studio'?size.z*.6:0);
  const focus = center.clone();
  if (name!=='top') focus.y -= size.y*.085;
  orbit.target.copy(focus);
  orbit.minDistance = .08;
  orbit.maxDistance = 35;
  camera.position.copy(dir.multiplyScalar(distance).add(focus));
  orbit.update();
  render();
}
for (const b of document.querySelectorAll('nav button')) b.onclick = () => aim(b.dataset.view);
orbit.addEventListener('change',render);
orbit.addEventListener('start',() => {
  for (const b of document.querySelectorAll('nav button')) b.setAttribute('aria-pressed','false');
});
new ResizeObserver(() => {
  if (!canvas.clientWidth || !canvas.clientHeight) return;
  renderer.setSize(canvas.clientWidth,canvas.clientHeight,false);
  camera.aspect = canvas.clientWidth/canvas.clientHeight;
  camera.updateProjectionMatrix();
  aim(view);
}).observe(canvas);
$('#reset').onclick = () => aim('studio');
function toggle(selector, action) {
  const button = $(selector);
  button.onclick = () => {
    const on = button.getAttribute('aria-pressed')!=='true';
    button.setAttribute('aria-pressed',String(on));
    action(on);
    render();
  };
}
toggle('#grid',on => grid.visible = on);
function wireframe(on) {
  model?.traverse(o => { if (o.isMesh) o.material.wireframe = on; });
}
toggle('#wire',wireframe);
const element = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});
function table(selector, rows) {
  $(selector).replaceChildren(...rows.flatMap(([label,value]) => [element('dt',label),element('dd',value)]));
}
function inspect(entry) {
  const {report,key,links,mode} = entry;
  $('#info').hidden = false;
  $('#empty').hidden = true;
  $('#title').textContent = report.title;
  $('#mode').textContent = mode==='final'?'Baked model':'Draft';
  $('#code').textContent = 'Model / '+key;
  $('#scale').textContent = mode==='final'?'Meshopt · glTF 2.0':'glTF 2.0';
  table('#dims',Object.entries(report.metres).filter(([k])=>k!=='ground')
    .map(([k,v])=>[k[0].toUpperCase()+k.slice(1),Math.round(1000*v).toLocaleString('en-US')]));
  table('#stats',[['Triangles',report.triangles.toLocaleString('en-US')],['Assemblies',Object.keys(report.nodes).length],
    ['Materials',report.materials.length],['GLB size',(report.bytes/1e6).toFixed(2)+' MB']]);
  const panel = $('#panels');
  panel.replaceChildren();
  const names = {front_left:'Left door',front_right:'Right door',rear_left:'Rear left',rear_right:'Rear right',
    hood:report.nodes.hood_right?'Left bonnet':'Bonnet',hood_right:'Right bonnet',trunk:'Boot lid'};
  for (const [part,info] of Object.entries(report.nodes)) {
    if (!info.hinge_angle) continue;
    const node = model.getObjectByName(part);
    const base = node.quaternion.clone();
    const axis = new T.Vector3(...info.hinge_axis).normalize();
    const label = element('label',names[part] ?? part.replaceAll('_',' '));
    const input = Object.assign(document.createElement('input'),{type:'range',min:0,max:100,value:0});
    input.oninput = () => {
      node.quaternion.copy(base);
      node.rotateOnAxis(axis,Number(input.value)/100*info.hinge_angle);
      render();
    };
    label.append(input);
    panel.append(label);
  }
  $('#closeall').hidden = !panel.children.length;
  if (!panel.children.length) panel.textContent = 'Fixed body';
  $('#links').replaceChildren();
  for (const [key,label] of [['model',report.meshopt?'Meshopt GLB':'Draft GLB'],['portable','Portable GLB'],['blend','Blender source'],['shadow','Contact shadow']]) {
    if (!links[key]) continue;
    const link = element('a',label);
    link.href = links[key];
    link.download = links[key].split('/').pop();
    link.append(element('span','↓'));
    $('#links').append(link);
  }
}
$('#closeall').onclick = () => {
  for (const input of document.querySelectorAll('#panels input')) {
    input.value=0;
    input.oninput();
  }
};
function dispose(root) {
  if (!root) return;
  scene.remove(root);
  root.traverse(o => {
    if (!o.isMesh) return;
    o.geometry.dispose();
    for (const prop of Object.values(o.material)) if (prop?.isTexture) prop.dispose();
    o.material.dispose();
  });
}
function error(err) {
  status.hidden=false;
  status.textContent=err.message;
  console.error(err);
}
async function load(entry) {
  const ticket = ++generation;
  status.hidden = false;
  status.textContent = 'Loading '+entry.report.title+'…';
  const [{scene:next}, mask] = await Promise.all([
    loader.loadAsync(entry.links.model),entry.links.shadow ? new T.TextureLoader().loadAsync(entry.links.shadow) : null]);
  if (ticket!==generation) {dispose(next);mask?.dispose();return;}
  dispose(shadow);dispose(model);
  model = next;
  scene.add(model);
  const box = new T.Box3().setFromObject(model,true);
  home = {center:box.getCenter(new T.Vector3()),size:box.getSize(new T.Vector3())};
  const sh = entry.report.shadow;
  if (mask && sh) {
    mask.colorSpace = T.SRGBColorSpace;
    shadow = new T.Mesh(new T.PlaneGeometry(sh.shadow_width,sh.shadow_length),
      new T.MeshBasicMaterial({color:0x101915,alphaMap:mask,opacity:.91,transparent:true,depthWrite:false}));
    shadow.rotation.x = -Math.PI/2;
    shadow.position.set(sh.shadow_x,.001,sh.shadow_z);
    scene.add(shadow);
  } else shadow=null;
  wireframe($('#wire').getAttribute('aria-pressed')==='true');
  inspect(entry);
  aim('studio');
  status.hidden = true;
}
picker.onchange = () => load(catalog.models[picker.selectedIndex]).catch(error);
async function refresh(preferred) {
  catalog = await (await fetch('/catalog')).json();
  picker.replaceChildren(...catalog.models.map(m => new Option(m.report.title+(m.mode==='drafts'?' · Draft':''),m.key)));
  if (!catalog.models.length) {
    picker.add(new Option('No builds yet',''));
    picker.disabled = true;
    $('#empty').hidden = false;
    status.textContent = 'Choose New model to start';
    return;
  }
  picker.disabled = false;
  const idx = catalog.models.findIndex(m => m.key===preferred);
  picker.selectedIndex = Math.max(idx,0);
  await load(catalog.models[picker.selectedIndex]);
}
const measures = {length:'Length',width:'Width',height:'Height',wheelbase:'Wheelbase',track:'Track',wheel_radius:'Wheel radius'};
for (const [name,text] of Object.entries(measures)) {
  const label = element('label',text);
  label.append(Object.assign(document.createElement('input'),{name,type:'number',step:'any',min:.1,max:15,required:true}));
  $('#measurements').append(label);
}
field('style').onchange = () => {
  for (const key of Object.keys(measures)) field(key).value = catalog.styles[field('style').value][key];
};
field('title').oninput = () => {
  field('id').value = field('title').value.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,63);
};
$('#create').onclick = () => {
  if (!catalog) return;
  $('#new').reset();
  field('style').replaceChildren(...Object.keys(catalog.styles).map(k=> new Option(k[0].toUpperCase()+k.slice(1),k)));
  field('style').onchange();
  $('#error').textContent='';
  $('#modal').showModal();
};
$('#cancel').onclick=()=>$('#modal').close();
async function monitor(resume=false) {
  const state = await (await fetch('/status')).json();
  const busy = state.status==='building';
  $('#create').disabled = busy;
  $('#job').hidden = !busy && state.status!=='error';
  if (busy) {
    $('#job').textContent = 'Building '+state.key+' in Blender… You can keep inspecting other models.';
    setTimeout(()=>monitor().catch(error),1800);
  } else if (state.status==='error') $('#job').textContent = state.message;
  else if (!resume && state.status==='ready') await refresh(state.key);
}
$('#new').onsubmit = async ev => {
  ev.preventDefault();
  const data = Object.fromEntries(new FormData(ev.target));
  for (const k in measures) data[k]=Number(data[k]);
  const button = $('#new button[type=submit]');
  button.disabled = true;
  try {
    const response = await fetch('/new',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    if (!response.ok) throw new Error((await response.json()).message);
    $('#modal').close();
    await monitor();
  } catch (e) {$('#error').textContent=e.message;}
  finally {button.disabled=false;}
};
async function init() {
  const sky = await new HDRLoader().loadAsync('/sky.hdr');
  sky.mapping = T.EquirectangularReflectionMapping;
  scene.environment = sky;
  scene.environmentIntensity = .70;
  scene.environmentRotation.y = 1.3;
  await refresh();
  await monitor(true);
}
init().catch(error);
