async page => {
 const wait=()=>page.waitForFunction(()=>window.nightmapDebug?.regionId==='demo'&&document.body.dataset.calculating==='false',null,{timeout:30000});
 await page.reload();await page.waitForFunction(()=>window.nightmapDebug&&document.body.dataset.calculating==='false',null,{timeout:45000});if(await page.evaluate(()=>window.nightmapDebug.regionId!=='demo'))await page.locator('#regions button[data-id="demo"]').click();await wait();await page.locator('#resetState').click();await wait();await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.locator('#orbitView').click();
 await page.evaluate(()=>{
  const canvas=document.createElement('canvas');canvas.width=1280;canvas.height=900;const ctx=canvas.getContext('2d'),stream=canvas.captureStream(24),chunks=[];
  const type=['video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm'].find(t=>MediaRecorder.isTypeSupported(t));if(!type)throw Error('WebM recording unavailable');
  const recorder=new MediaRecorder(stream,{mimeType:type,videoBitsPerSecond:3500000});
  const demo={recorder,stream,chunks,stage:'기준 가정 · 모든 기존등 점등',active:true};window.nightmapRecording=demo;
  recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  demo.done=new Promise(resolve=>recorder.onstop=()=>resolve(new Blob(chunks,{type:'video/webm'})));
  const draw=()=>{
   if(!demo.active)return;ctx.fillStyle='#0b1018';ctx.fillRect(0,0,1280,900);ctx.fillStyle='#70e1b6';ctx.font='600 15px sans-serif';ctx.fillText('SEJONG NIGHTMAP / RELATIVE LIGHT SIMULATION',30,32);ctx.fillStyle='#e8edf4';ctx.font='600 24px sans-serif';ctx.fillText(demo.stage,30,70);
   const source=window.nightmapCapture3DFrame?.()??document.querySelector('#scene canvas');if(source){const factor=Math.min(1220/source.width,725/source.height),w=source.width*factor,h=source.height*factor;ctx.drawImage(source,30+(1220-w)/2,95+(725-h)/2,w,h);}
   ctx.fillStyle='#abc0d4';ctx.font='13px sans-serif';ctx.fillText('고정 색 범례: 0 → 50 → 100+ · 광원 높이/방향/출력 일부 가정 · 노출 고정',30,847);ctx.font='12px sans-serif';ctx.fillText('모델 내 직접광 비교 · 실측 lux / 실제 현재 점등 / 안전 판정 / 실제 장치 제어 아님',30,875);requestAnimationFrame(draw);
  };recorder.start(500);requestAnimationFrame(draw);
 });
 const stage=async text=>page.evaluate(text=>window.nightmapRecording.stage=text,text);
 await page.waitForTimeout(2500);await stage('선택한 등 하나가 꺼지면');await page.locator('#singleFailure').click();await wait();await page.waitForTimeout(3000);
 await stage('동일한 등 · 출력 50.5%');await page.locator('.switch').click();await page.locator('#powerNumber').fill('50.5');await wait();await page.waitForTimeout(3000);
 await stage('가상 보조등으로 개선안 비교');await page.locator('#resetState').click();await wait();await page.locator('#addCandidate').click();await wait();await page.waitForTimeout(3500);
 const downloaded=page.waitForEvent('download');await page.evaluate(async()=>{const d=window.nightmapRecording;d.recorder.stop();const blob=await d.done;d.active=false;d.stream.getTracks().forEach(t=>t.stop());const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='nightmap-working-demo.webm';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);});
 const download=await downloaded;await download.saveAs('/Users/ss020/Dev/한두리/output/lighting_controls_20261029/nightmap-working-demo.webm');await page.locator('#resetState').click();await wait();await page.locator('#lightSelect').selectOption('public-security-39/modeled-head-1');await page.evaluate(()=>document.querySelector('.inspector').scrollTop=0);
 return {videoSaved:'nightmap-working-demo.webm',stages:['baseline','one off','50.5% output','virtual improvement'],capture:'actual interactive renderer; fixed camera'};
}
