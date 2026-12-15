import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {cpSync, mkdtempSync, readFileSync, rmSync, existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

function workspace(t) {
  const cwd = mkdtempSync(join(tmpdir(),'carkit-test-'));
  t.after(()=>rmSync(cwd,{recursive:true,force:true}));
  for (const path of ['car.py','templates','cars/classic-saloon','models/parameters.py','models/catalog.py']) {
    cpSync(path,join(cwd,path),{recursive:true});
  }
  return {
    run(...args) {return spawnSync('python3',['car.py',...args],{cwd,encoding:'utf8'});},
    read(path) {return readFileSync(join(cwd,path),'utf8')},
    exists(path) {return existsSync(join(cwd,path))}
  };
}

test('new creates distinct editable projects in all four styles without Blender',t=>{
  const w = workspace(t);
  const shapes = new Set();
  for (const id of ['coupe','hatch','saloon','wagon']) {
    const result = w.run('new',id,'--style',id,'--paint','#B82824','--length','4.25');
    assert.equal(result.status,0,result.stderr);
    const cfg = JSON.parse(w.read('cars/'+id+'/car.json'));
    assert.equal(cfg.dimensions.length,4.25);
    assert.equal(cfg.paint,'#b82824');
    shapes.add(cfg.dimensions.roof_rear);
    assert.match(w.run('list').stdout,new RegExp(id));
    assert(w.exists('cars/'+id+'/model.py'));
  }
  assert.equal(shapes.size,4);
});
test('copy is independent and creation refuses collisions and invalid dimensions',t=>{
  const w = workspace(t);
  const old = w.read('cars/classic-saloon/car.json');
  assert.equal(w.run('new','variant','--from','classic-saloon','--paint','#002244').status,0);
  assert.equal(w.read('cars/variant/model.py'),w.read('cars/classic-saloon/model.py'));
  for (const args of [['classic-saloon'],['../escape'],['bad','--wheelbase','7'],
    ['bad','--height','nan'],['bad','--paint','red'],['bad','--from','missing']]) {
    assert.notEqual(w.run('new',...args).status,0);
  }
  assert.equal(w.read('cars/classic-saloon/car.json'),old);
  assert(!w.exists('cars/bad') && !w.exists('escape'));
});
