// Optional browser integration test. Start with at least one full build.
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {once} from 'node:events';
import {chromium} from 'playwright';

const server = spawn('python3',['car.py','view','--port','0'],{stdio:['ignore','pipe','inherit']});
let browser;
try {
  const [line] = await Promise.race([once(server.stdout,'data'),once(server,'exit')]);
  const url = String(line).match(/http:\/\/127\.0\.0\.1:\d+/)[0];
  assert.equal((await fetch(url+'/car.py')).status,404);
  assert.equal((await fetch(url+'/new',{method:'POST'})).status,403);
  browser = await chromium.launch({args:['--enable-unsafe-swiftshader']});
  const page = await browser.newPage({viewport:{width:1360,height:840}});
  const failures = [];
  page.on('pageerror', e => failures.push(e.message));
  page.on('console', e => {if (e.type()==='error' && !e.text().includes('400 (Bad Request)')) failures.push(e.text())});
  page.on('response', r=>{if (r.status()>=400 && !(r.url()===url+'/new' && r.status()===400)) failures.push(r.url())});
  await page.goto(url);
  await page.locator('#info').waitFor({timeout:30000}).catch(err=>{throw Error(failures.join('\n') || err.message)});
  await page.locator('#status').waitFor({state:'hidden'});
  await page.screenshot({path:'checks/desktop.png'});
  const opts = await page.locator('#models option').allTextContents();
  assert(opts.length>0);
  for (const [i,name] of opts.entries()) {
    if (i) await page.selectOption('#models',{index:i});
    await page.locator('#status').waitFor({state:'hidden'});
    assert.equal(await page.textContent('#title'),name.replace(/ · Draft$/,''));
    assert(await page.locator('#links a').count()>=2);
  }
  await page.selectOption('#models',{index:0});
  await page.locator('#status').waitFor({state:'hidden'});
  const input = page.locator('#panels input').first();
  if (await input.count()) {
    await input.press('End');
    assert.equal(await input.inputValue(),'100');
    await page.click('#closeall');
    assert.equal(await input.inputValue(),'0');
  }
  await page.click('#grid');
  await page.click('[data-view=side]');
  await page.click('#wire');
  await page.click('#wire');
  await page.click('#reset');
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:'checks/mobile.png',fullPage:true});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.click('#create');
  await page.fill('input[name=title]','Test model');
  await page.selectOption('select[name=style]','wagon');
  assert.equal(await page.inputValue('input[name=id]'),'test-model');
  await page.fill('input[name=id]','classic-saloon');
  await page.click('button[type=submit]');
  await page.getByText('That ID is taken.',{exact:false}).waitFor();
  await page.fill('input[name=id]','validation-test');
  await page.fill('input[name=wheelbase]','9');
  await page.click('button[type=submit]');
  await page.locator('#error').getByText(/wheelbase/i).waitFor();
  if (process.env.CREATE_TEST_MODEL) {
    await page.fill('input[name=title]',process.env.CREATE_TEST_MODEL);
    await page.selectOption('select[name=style]','hatch');
    await page.click('button[type=submit]');
    await page.locator('#modal').waitFor({state:'hidden'});
    await page.locator('#title').getByText(process.env.CREATE_TEST_MODEL).waitFor({timeout:240000});
    await page.screenshot({path:'checks/custom.png',fullPage:true});
  }
  assert.deepEqual(failures,[]);
  console.log('Passed workshop controls, creation form and layouts for',opts.length,'assets');
} finally {
  await browser?.close();
  server.kill();
}
