'use strict';
const http=require('http'),crypto=require('crypto'),fs=require('fs'),path=require('path');
const ROOT=__dirname;if(process.platform==='win32')process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(ROOT,'browsers');
const {chromium}=require('playwright');
const PRIVATE=process.env.DATA_DIR||path.join(ROOT,'private'),cfg=JSON.parse(fs.readFileSync(process.env.CONFIG_FILE||path.join(PRIVATE,'config.json'),'utf8'));
const CP=path.join(PRIVATE,'checkpoint.json');let ctx,page,ready=false,busy=false,stopping=false,lastError=null,xvfb;
const ownEvidence=/\((?:Tú|You)\)|(?:message yourself|mensajes? a ti mismo|envía mensajes a este mismo número)/i;
const equal=(a,b)=>crypto.timingSafeEqual(crypto.createHash('sha256').update(a||'').digest(),crypto.createHash('sha256').update(b||'').digest());
function json(res,status,obj){res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify(obj));}
function checkpoint(d){const temp=CP+'.tmp';fs.writeFileSync(temp,JSON.stringify(d));fs.renameSync(temp,CP);}
async function queue(action,body){const r=await fetch(cfg.queue_url+'/'+action,{method:'POST',redirect:'error',headers:{'Content-Type':'application/json','X-Bears-Queue':cfg.queue_token},body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});if(!r.ok)throw new Error('queue_http_'+r.status);return r.json();}
async function linked(){
 if(!page||page.isClosed())return false;
 if(await page.locator('[data-ref] canvas').isVisible().catch(()=>false))return false;
 for(const selector of ['#pane-side','#side','#main'])if(await page.locator(selector).isVisible().catch(()=>false))return true;
 return await page.getByText(/^(?:Envía mensajes a (?:este mismo número|ti mismo)\.?|Message yourself|Mensajes a ti mismo)$/i).isVisible().catch(()=>false);
}
async function self(){
 if(!await linked())throw new Error('session_not_linked');
 const h=page.locator('#main header');if(await h.isVisible().catch(()=>false)&&ownEvidence.test(await h.innerText()))return;
 let entry=page.getByText(/^(?:Envía mensajes a (?:este mismo número|ti mismo)\.?|Message yourself|Mensajes a ti mismo)$/i);
 if(!await entry.isVisible().catch(()=>false)){
  const b=page.getByRole('button',{name:/^(Nuevo chat|New chat)$/i});
  if(await b.count()!==1)throw new Error('new_chat_not_unique');await b.click({timeout:10000});
 }
 await entry.first().waitFor({state:'visible',timeout:15000});
 if(await entry.count()!==1)throw new Error('self_entry_not_unique');await entry.click({timeout:10000});
 await page.locator('#main header').waitFor({timeout:15000});
 if(!ownEvidence.test(await page.locator('#main header').innerText()))throw new Error('self_header_not_verified');
}
function marker(id){return 'BF-DIGEST:'+crypto.createHash('sha256').update(id).digest('hex').slice(0,12);}
async function confirmed(id){
 if(/^mail-story-[a-f0-9]{16}-poll$/.test(id))return confirmedPoll(id);
 // Read one DOM snapshot: WhatsApp may replace message nodes between awaits.
 return page.locator('#main [data-testid="msg-container"], #main [data-testid^="conv-msg-"], #main .message-out').evaluateAll((rows,reference)=>{
  const visible=node=>!!node.getClientRects().length&&getComputedStyle(node).visibility!=='hidden';
  const receiptLabel=/^\s*(?:Enviado|Entregado|Leído|Sent|Delivered|Read)\s*$/i;
  return rows.some(row=>{
   if(!(row.textContent||'').includes(reference))return false;
   const outgoing=row.matches('[data-testid="msg-container"]')||row.classList.contains('message-out')||row.closest('.message-out')||row.querySelector('[data-icon="tail-out"]');
   if(!outgoing)return false;
   const checks=row.querySelectorAll('[data-icon="msg-check"], [data-icon="msg-dblcheck"], [data-icon="msg-dblcheck-ack"]');
   if([...checks].some(visible))return true;
   return [...row.querySelectorAll('[data-testid="msg-meta"] [aria-label]')].some(node=>receiptLabel.test(node.getAttribute('aria-label')||'')&&visible(node));
  });
 },marker(id));
}
async function dismissWelcome(){
 const d=page.getByRole('dialog');const n=await d.count();if(n===0)return;
 if(n===1&&(await d.innerText()).includes('Novedades en WhatsApp Web')){
  const b=d.getByRole('button',{name:'Continuar',exact:true});if(await b.count()===1)await b.click({timeout:10000});return;
 }
 // Sin checkpoint ni envÃ­o en curso, cualquier diÃ¡logo abierto es residual y oculta el compositor.
 await page.keyboard.press('Escape').catch(()=>{});
 await page.waitForTimeout(500);
}

async function receipt(job,state){const r=await queue('receipt',{id:job.id,lease:job.lease,state});if(r.receipt?.id!==job.id)throw new Error('receipt_not_confirmed');fs.unlinkSync(CP);}
let sendStarted=false;
async function recoverPage(){
 await page.keyboard.press('Escape').catch(()=>{});
 await page.reload({waitUntil:'domcontentloaded',timeout:90000}).catch(()=>{});
 for(let i=0;i<30;i++){if(await linked().catch(()=>false))break;await page.waitForTimeout(2000);}
 await dismissWelcome().catch(()=>{});
}
async function tick(){
 if(busy||stopping||!ready||fs.existsSync(path.join(PRIVATE,'delivery.paused')))return;busy=true;
 try{
  if(!await linked())return;
  await dismissWelcome();
  await self();
  if(fs.existsSync(CP)){
   const job=JSON.parse(fs.readFileSync(CP,'utf8'));await receipt(job,await confirmed(job.id)?'sent':'uncertain');return;
  }
  const result=await queue('claim',{lease:crypto.randomUUID()});const job=result.job;if(!job?.id)return;
  if(typeof job.body!=='string'||!job.body.trim()||job.body.length>3000)throw new Error('invalid_queued_body');
  checkpoint({id:job.id,lease:job.lease});
  try{
   if(await confirmed(job.id)){await receipt(job,'sent');return;}
   sendStarted=false;
   const attemptSend=async()=>{
   if (/^mail-story-[a-f0-9]{16}-poll$/.test(job.id)) {
    await sendChapterPoll(job);
   } else if (/^mail-story-[a-f0-9]{16}-image$/.test(job.id)) {
    await sendChapterImage(job);
   } else {
   const input=page.locator('#main footer [contenteditable="true"][role="textbox"]');
   if(await input.count()!==1)throw new Error('composer_not_unique');if((await input.innerText()).trim())throw new Error('existing_draft');
   const [title, ...bodyLines]=job.body.split('\n');
   await input.fill([title,'['+marker(job.id)+']',...bodyLines].join('\n'));
   if(!ownEvidence.test(await page.locator('#main header').innerText()))throw new Error('self_header_changed');
   sendStarted=true;await input.press('Enter');
   }
   };
   // Un fallo anterior al clic de envio es seguro de repetir una sola vez tras recargar la pagina.
   try{await attemptSend();}
   catch(first){
    if(sendStarted)throw first;
    console.error('delivery_retry',job.id,first.name,String(first.message).split('\n')[0].slice(0,200));
    await recoverPage();
    if(await confirmed(job.id)){await receipt(job,'sent');lastError=null;return;}
    await attemptSend();
   }
   for(let i=0;i<30;i++){if(await confirmed(job.id)){await receipt(job,'sent');lastError=null;return;}await page.waitForTimeout(1000);}
   if(/^mail-story-[a-f0-9]{16}-poll$/.test(job.id)&&await reconcilePollReceiptAfterReload(job.id)){await receipt(job,'sent');lastError=null;return;}
   throw new Error('send_result_not_confirmed');
  }catch(e){console.error('delivery_failed',job.id,e.name,String(e.message).split('\n').slice(0,3).join(' ').slice(0,350));lastError=/^[a-z_]+$/.test(e.message)?e.message:'browser_operation_failed';if(fs.existsSync(CP))await receipt(job,await confirmed(job.id).catch(()=>false)?'sent':'uncertain');}
 }catch(e){lastError=/^[a-z0-9_]+$/.test(e.message)?e.message:'worker_failed';}
 finally{busy=false;}
}
async function startVirtualDisplay(spawn=require('child_process').spawn){
 // Xvfb selects an unused display and signals readiness on stdout. A socket
 // left in emptyDir by a crashed container is not evidence of a live server.
 const child=spawn('/usr/bin/Xvfb',['-displayfd','1','-screen','0','1280x900x24','-nolisten','tcp'],{stdio:['ignore','pipe','pipe']});
 return await new Promise((resolve,reject)=>{
  let settled=false,output='',errors='';
  const fail=reason=>{if(settled)return;settled=true;clearTimeout(timer);child.kill('SIGTERM');reject(new Error(reason));};
  const timer=setTimeout(()=>fail('virtual_display_not_ready'),10000);
  child.stderr.on('data',data=>{errors=(errors+data.toString()).slice(-400);});
  child.once('error',()=>fail('virtual_display_start_failed'));
  child.once('exit',code=>{
   if(!settled)return fail('virtual_display_exit_'+code+':'+errors.split('\n')[0]);
   if(!stopping){ready=false;console.error('virtual_display_stopped');process.exit(1);}
  });
  child.stdout.on('data',data=>{
   if(settled)return;output+=data.toString();
   const line=output.match(/^(\d+)\r?\n/);
   if(!line)return;
   process.env.DISPLAY=':'+Number(line[1]);settled=true;clearTimeout(timer);resolve(child);
  });
 });
}
async function startBrowser(){
 if(process.platform==='linux'){
  if(process.env.WA_EXCLUSIVE_LOCKED!=='1')throw new Error('exclusive_profile_lock_required');
  // Deployment uses flock --no-fork before Node; the volume cannot have two workers.
  const profile=path.join(PRIVATE,'profile');fs.mkdirSync(profile,{recursive:true});
  for(const name of ['SingletonLock','SingletonCookie','SingletonSocket']){
   const f=path.join(profile,name);try{const s=fs.lstatSync(f);if(s.isSymbolicLink()||s.isFile())fs.unlinkSync(f);}catch(e){if(e.code!=='ENOENT')throw e;}
  }
  process.env.HOME=path.join(PRIVATE,'home');process.env.XDG_CONFIG_HOME=path.join(PRIVATE,'home/.config');process.env.XDG_CACHE_HOME=path.join(PRIVATE,'home/.cache');
  fs.mkdirSync(process.env.XDG_CONFIG_HOME,{recursive:true});fs.mkdirSync(process.env.XDG_CACHE_HOME,{recursive:true});
 }
 if(process.env.PW_XVFB==='1')xvfb=await startVirtualDisplay();
 ctx=await chromium.launchPersistentContext(path.join(PRIVATE,'profile'),{env:{...process.env},...(process.platform==='linux'?{channel:'chromium'}:{}),headless:process.env.PW_HEADED!=='1',chromiumSandbox:true,locale:'es-ES',viewport:{width:1280,height:900},acceptDownloads:false});
 page=ctx.pages()[0]||await ctx.newPage();page.on('dialog',d=>d.dismiss());await page.goto('https://web.whatsapp.com/',{waitUntil:'domcontentloaded',timeout:90000});ready=true;
}
const HTML=`<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>BearsFamily · WhatsApp</title><style>body{font:16px system-ui;background:#0b141a;color:#d9fdd3;max-width:720px;margin:40px auto;padding:20px}img{max-width:300px;background:white}a{color:#8ce9bf}</style><h1>Vincular WhatsApp Web</h1><p>En tu móvil: WhatsApp → Dispositivos vinculados → Vincular un dispositivo.</p><p id="status">Iniciando…</p><img id="qr" alt="QR privado de WhatsApp" hidden><p>Perfil exclusivo del agente. Solo entrega al chat propio. No compartas esta página ni su contraseña.</p><script>async function update(){const s=await(await fetch('/status')).json();statusEl=document.getElementById('status');statusEl.textContent=s.linked?'Sesión vinculada. Esperando la prueba de entrega.':s.browser_ready?'Escanea el QR con tu móvil.':'Iniciando navegador…';const i=document.getElementById('qr');i.hidden=s.linked||!s.browser_ready;if(!i.hidden)i.src='/qr?t='+Date.now()}update();setInterval(update,12000)</script></html>`;
const chapterJob = /^mail-story-[a-f0-9]{16}$/;

const pollDirectory=path.join(PRIVATE,'chapter-polls');
function pollSpec(job){
 const value=JSON.parse(job.body);
 if(!value||Object.keys(value).sort().join(',')!=='chapter,id,version'||!chapterJob.test(value.id)||job.id!==value.id+'-poll'||!Number.isSafeInteger(value.chapter)||value.chapter<1||!Number.isSafeInteger(value.version)||value.version<1)throw new Error('invalid_poll_spec');
 return {...value,question:`Capítulo ${value.chapter} · versión ${value.version}: ¿publicamos esta versión?`};
}
function pollMetadata(id){
 if(!chapterJob.test(id))throw new Error('invalid_chapter_reference');
 const filename=path.join(pollDirectory,id+'.json');
 if(!fs.existsSync(filename))return null;
 const meta=JSON.parse(fs.readFileSync(filename,'utf8'));
 const validated=pollSpec({id:id+'-poll',body:JSON.stringify({id:meta.id,chapter:meta.chapter,version:meta.version})});
 if(meta.question!==validated.question)throw new Error('poll_metadata_mismatch');
 return meta;
}
function savePoll(meta){
 fs.mkdirSync(pollDirectory,{recursive:true,mode:0o700});
 const filename=path.join(pollDirectory,meta.id+'.json'),temp=filename+'.tmp';
 fs.writeFileSync(temp,JSON.stringify(meta),{mode:0o600});fs.renameSync(temp,filename);
}
function pollDecision(cards,meta){
 if(cards.length!==1)return {state:cards.length?'poll_ambiguous':'awaiting_delivery'};
 const card=cards[0];
 if(!card.sent)return {state:'awaiting_delivery'};
 if(!card.native||!card.outgoing||card.question!==meta.question||card.viewVotes!==1||!['Selecciona una opción.','Select one option.'].includes(card.hint)||card.options.length!==2)return {state:'poll_ambiguous'};
 const expected=['Publicar','Rehacer'],counts=[];
 for(let i=0;i<2;i++){
  const option=card.options[i];
  if(option.text!==expected[i])return {state:'poll_ambiguous'};
  const match=new RegExp('^'+expected[i]+' (\\d+) (?:votos?|votes?)$','i').exec(option.label.trim());
  if(!match)return {state:'poll_ambiguous'};
  counts.push(Number(match[1]));
 }
 const selected=card.options.map(x=>x.checked===true&&x.ariaChecked==='true');
 if(counts[0]===0&&counts[1]===0&&!selected.some(Boolean))return {state:'awaiting_vote'};
 const choice=counts[0]===1&&counts[1]===0?0:counts[0]===0&&counts[1]===1?1:-1;
 if(choice<0||!selected[choice]||selected[1-choice])return {state:'poll_ambiguous'};
 return {state:'answered',decision:choice===0?'ok':'no'};
}
async function pollCards(meta){
 const rows=page.locator('#main .message-out, #main [data-testid^="conv-msg-"], #main [data-testid="msg-container"]').filter({hasText:meta.question});
 return rows.evaluateAll((elements,question)=>elements.filter(e=>!elements.some(p=>p!==e&&p.contains(e))).map(e=>{
  const bubble=e.querySelector('[data-testid="poll-bubble"]');
  const receipt=/^\s*(Enviado|Entregado|Leído|Sent|Delivered|Read)\s*$/i;
  return {
   messageId:e.getAttribute('data-id'),text:e.innerText,html:e.outerHTML.slice(0,40000),
   native:!!bubble,creatorLabel:bubble?.getAttribute('aria-label')||'',outgoing:!!e.querySelector('[data-icon="tail-out"]')||e.classList.contains('message-out')||/^Encuesta hecha por ti(?:\s|$)/i.test(bubble?.getAttribute('aria-label')||''),
   question:bubble?.querySelector('[data-testid="selectable-text"]')?.innerText.trim()||'',
   hint:bubble?.querySelector('[data-testid="poll-selectable-options-hint"]')?.innerText.trim()||'',
   sent:[...e.querySelectorAll('[data-icon="msg-check"],[data-icon="msg-dblcheck"],[data-icon="msg-dblcheck-ack"]')].some(n=>!!n.getClientRects().length)||[...e.querySelectorAll('[data-testid="msg-meta"] [aria-label]')].some(n=>!!n.getClientRects().length&&receipt.test(n.getAttribute('aria-label')||'')),
   viewVotes:bubble?.querySelectorAll('[data-testid="poll-view-votes"]').length||0,
   options:bubble?[...bubble.querySelectorAll('[data-testid^="poll-option-row-label-"]')].map(label=>{
    const row=label.closest('[role="button"]'),input=row?.querySelector('input[type="checkbox"]');
    return {text:label.innerText.trim(),label:input?.getAttribute('aria-label')||'',checked:input?.checked===true,ariaChecked:input?.getAttribute('aria-checked')||''};
   }):[],
  };
 }),meta.question);
}
async function confirmedPoll(jobId){
 const meta=pollMetadata(jobId.slice(0,-5));if(!meta)return false;
 const cards=await pollCards(meta),card=cards[0];
 const confirmed=cards.length===1&&card.sent&&card.native&&card.outgoing&&card.question===meta.question&&card.viewVotes===1&&card.options.length===2&&card.options[0].text==='Publicar'&&card.options[1].text==='Rehacer'&&['Selecciona una opción.','Select one option.'].includes(card.hint);
 if(confirmed&&meta.phase!=='sent')savePoll({...meta,phase:'sent',sent_at:new Date().toISOString(),message_id:card.messageId});
 return confirmed;
}
async function reconcilePollReceiptAfterReload(id){
 if(!/^mail-story-[a-f0-9]{16}-poll$/.test(id))return false;
 const meta=pollMetadata(id.slice(0,-5));
 if(!meta||!['armed','sent'].includes(meta.phase))return false;
 // Acknowledgement recovery only: never replace an open poll or a user draft.
 if(await page.getByTestId('poll-question-input').isVisible())return false;
 const input=page.locator('#main footer [contenteditable="true"][role="textbox"]');
 if(await input.count()!==1||(await input.innerText()).trim())return false;
 await page.reload({waitUntil:'domcontentloaded',timeout:30000});
 for(let i=0;i<20&&!await linked();i++)await page.waitForTimeout(1000);
 if(!await linked())return false;
 await dismissWelcome();await self();
 return await confirmedPoll(id);
}
async function sendChapterPoll(job){
 const spec=pollSpec(job),previous=pollMetadata(spec.id);
 if(previous&&(previous.question!==spec.question||previous.chapter!==spec.chapter||previous.version!==spec.version))throw new Error('poll_spec_changed');
 if(previous?.phase==='armed'||previous?.phase==='sent')throw new Error('poll_already_armed');
 if(!await confirmed(spec.id)||!await confirmed(spec.id+'-image'))throw new Error('poll_review_not_delivered');
 const input=page.locator('#main footer [contenteditable="true"][role="textbox"]');
 if(await input.count()!==1||(await input.innerText()).trim())throw new Error('existing_draft');
 savePoll({...spec,phase:'prepared',prepared_at:new Date().toISOString()});
 let opened=false,armed=false;
 try{
  await page.getByRole('button',{name:/^(Adjuntar|Attach)$/i}).click();opened=true;
  const entry=page.getByRole('menuitem',{name:/^(Encuesta|Poll)$/i});
  await entry.waitFor({state:'visible',timeout:10000});
  if(await entry.count()!==1||!await entry.isEnabled())throw new Error('poll_unavailable');
  await entry.press('Space');
  const question=page.getByTestId('poll-question-input');await question.waitFor({state:'visible',timeout:15000});
  await question.fill(spec.question);
  await page.getByTestId('poll-option-input-0').fill('Publicar');
  await page.getByTestId('poll-option-input-1').fill('Rehacer');
  const multiple=page.locator('#polls-single-option-switch');
  if(await multiple.count()!==1)throw new Error('poll_single_vote_control_missing');
  if(await multiple.isChecked())await multiple.press('Space');
  if(await multiple.isChecked())throw new Error('poll_multiple_answers_enabled');
  for(const name of ['polls-hide-voter-names-switch','polls-end-time-switch']){
   const control=page.locator('#'+name);if(await control.count()!==1||await control.isChecked())throw new Error('poll_unexpected_settings');
  }
  if((await question.innerText()).trim()!==spec.question||(await page.getByTestId('poll-option-input-0').innerText()).trim()!=='Publicar'||(await page.getByTestId('poll-option-input-1').innerText()).trim()!=='Rehacer')throw new Error('poll_form_mismatch');
  if(!ownEvidence.test(await page.locator('#main header').innerText()))throw new Error('self_header_changed');
  const send=page.locator('svg title').filter({hasText:/^(?:wds-)?(?:ic-)?send(?:-filled)?$/i}).locator('xpath=ancestor::*[self::button or @role="button" or @tabindex="0"][1]').filter({visible:true});
  if(await send.count()!==1||!await send.isEnabled()||await send.getAttribute('aria-disabled')==='true')throw new Error('poll_send_not_unique');
  savePoll({...spec,phase:'armed',armed_at:new Date().toISOString()});armed=true;sendStarted=true;
  await send.click({timeout:10000});
 }finally{if(opened&&!armed)await page.keyboard.press('Escape').catch(()=>{});}
}


async function chapterReview(id) {
 if(busy)return {state:'busy'};busy=true;
 try{
  if(!await linked())return {state:'unlinked'};await self();
  const meta=pollMetadata(id);if(!meta)return {state:'awaiting_poll'};
  if(!await confirmedPoll(id+'-poll'))return {state:'awaiting_delivery'};
  const before=await pollCards(meta),answer=pollDecision(before,meta);
  if(answer.state!=='answered')return answer;
  await page.waitForTimeout(1500);
  const after=await pollCards(meta),confirmed=pollDecision(after,meta);
  if(confirmed.state!=='answered'||confirmed.decision!==answer.decision||after[0].messageId!==before[0].messageId)return {state:'poll_ambiguous'};
  return {...answer,source:'whatsapp_poll',chapter:meta.chapter,version:meta.version,ref:id};
 }finally{busy=false;}
}

const chapterImageDir = path.join(PRIVATE, 'chapter-images');
const pngSignature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
const maxChapterImageBytes = 5 * 1024 * 1024;

function chapterImagePath(id) {
 if (!chapterJob.test(id)) throw new Error('invalid_chapter_reference');
 return path.join(chapterImageDir, `${id}.png`);
}

async function uploadChapterImage(req, res, url) {
 const id = url.searchParams.get('id') || '';
 if (!chapterJob.test(id) || req.headers['content-type'] !== 'image/png') {
  return json(res, 400, { error: 'invalid_chapter_image' });
 }
 const size = Number(req.headers['content-length']);
 if (!Number.isSafeInteger(size) || size < 33 || size > maxChapterImageBytes) {
  return json(res, 413, { error: 'chapter_image_size' });
 }
 const chunks = [];
 let read = 0;
 for await (const chunk of req) {
  read += chunk.length;
  if (read > size) return json(res, 413, { error: 'chapter_image_size' });
  chunks.push(chunk);
 }
 const png = Buffer.concat(chunks);
 if (read !== size || !png.subarray(0, 8).equals(pngSignature) || png.toString('ascii', 12, 16) !== 'IHDR') {
  return json(res, 400, { error: 'invalid_chapter_image' });
 }
 const digest = content => crypto.createHash('sha256').update(content).digest('hex');
 const filename = chapterImagePath(id);
 fs.mkdirSync(chapterImageDir, { recursive: true, mode: 0o700 });
 const temporary = `${filename}.${crypto.randomUUID()}.tmp`;
 try {
  fs.writeFileSync(temporary, png, { flag: 'wx', mode: 0o600 });
  try { fs.linkSync(temporary, filename); } catch (error) { if (error.code !== 'EEXIST') throw error; }
 } finally {
  fs.rmSync(temporary, { force: true });
 }
 if (digest(fs.readFileSync(filename)) !== digest(png)) return json(res, 409, { error: 'chapter_image_already_set' });
 return json(res, 200, { id, sha256: digest(png) });
}

async function sendChapterImage(job) {
 const id = job.id.slice(0, -'-image'.length);
 const image = chapterImagePath(id);
 if (!fs.existsSync(image)) throw new Error('chapter_image_missing');
 const attach = page.getByRole('button', { name: /^(?:Adjuntar|Attach)$/i });
 try { await attach.click({ timeout: 10000 }); }
 catch (e) { await dismissWelcome(); await attach.click({ timeout: 10000 }); }
 const gallery = page.getByText(/^(?:Fotos y v[ií]deos|Photos & videos)$/i, { exact: true });
 const [chooser] = await Promise.all([
  page.waitForEvent('filechooser', { timeout: 10000 }),
  gallery.click({ timeout: 10000 }),
 ]);
 await chooser.setFiles(image);
 const previewCaption = page.locator('[contenteditable="true"][role="textbox"]')
  .locator('xpath=self::*[not(ancestor::footer) and not(ancestor::*[@id="side"]) and not(ancestor::header)]')
  .filter({ visible: true });
 await previewCaption.waitFor({ state: 'visible', timeout: 30000 });
 if (await previewCaption.count() !== 1) throw new Error('image_caption_not_unique');
 await previewCaption.fill(`${job.body}\n[${marker(job.id)}]`, { timeout: 10000 });
 const send = page.getByRole('button', { name: /^(?:Enviar(?: 1 seleccionado)?|Send(?: 1 selected)?)$/i })
  .locator('xpath=self::*[not(ancestor::footer)]').filter({ visible: true });
 if (await send.count() !== 1) throw new Error('image_send_not_unique');
 sendStarted = true;
 await send.click({ timeout: 10000 });
}

const server=http.createServer(async(req,res)=>{
 try{
  if(!equal(req.headers.authorization,'Basic '+Buffer.from('bearsfamily:'+cfg.admin_password).toString('base64'))){res.writeHead(401,{'WWW-Authenticate':'Basic realm="BearsFamily WhatsApp"','Cache-Control':'no-store'});return res.end();}
  const u=new URL(req.url,'http://127.0.0.1');
  if (req.method === 'POST' && u.pathname === '/chapter-image') return await uploadChapterImage(req, res, u);
  if(req.method!=='GET')return json(res,405,{error:'method_not_allowed'});
  if(u.pathname==='/status')return json(res,200,{browser_ready:ready,linked:await linked(),busy,last_error:lastError,checkpoint:fs.existsSync(CP)});
  if (u.pathname === '/chapter-review') {
   if (req.method !== 'GET') return json(res, 405, { error: 'method_not_allowed' });
   const id = u.searchParams.get('id') || '';
   if (!chapterJob.test(id)) return json(res, 400, { error: 'invalid_chapter_reference' });
   return json(res, 200, await chapterReview(id));
  }
  if(u.pathname==='/diagnostics'&&u.searchParams.get('chapter')){
   const id=u.searchParams.get('chapter');if(!chapterJob.test(id))return json(res,400,{error:'invalid_chapter_reference'});
   if(busy)return json(res,200,{state:'busy'});busy=true;
   try{if(!await linked())return json(res,200,{state:'unlinked'});await self();const meta=pollMetadata(id);const cards=meta?await pollCards(meta):[];return json(res,200,{id,phase:meta?.phase||null,cards:cards.map(({html,...card})=>card),decision:meta?pollDecision(cards,meta):{state:'awaiting_poll'}});}finally{busy=false;}
  }
  if(u.pathname==='/diagnostics'){
   const selected=await page.locator('button,[role="button"]').evaluateAll(es=>es.map(e=>({name:e.getAttribute('aria-label')||e.getAttribute('title')||'',visible:!!e.getClientRects().length})).filter(x=>/^(Nuevo chat|New chat)(\b|$)/i.test(x.name)));
   const selfTexts=await page.getByText(/(?:mismo número|mensajes a ti mismo|message yourself)/i).evaluateAll(es=>es.filter(e=>e.getClientRects().length).map(e=>({tag:e.tagName,text:e.textContent.trim().slice(0,140)})));
   const remember=await page.getByRole('checkbox').evaluateAll(es=>es.map(e=>({checked:e.checked??e.getAttribute('aria-checked'),label:e.getAttribute('aria-label')||e.closest('label')?.textContent?.trim()||''})));
   const storage=await page.evaluate(async()=>({databases:(await indexedDB.databases()).map(d=>({name:d.name,version:d.version})),localStorageItems:localStorage.length}));
   const receiptDom=await page.locator('#main').evaluateAll(roots=>roots.map(root=>({
    markers:(root.innerText.match(/BF-DIGEST:[a-f0-9]{12}/g)||[]).slice(-12),
    testids:[...new Set([...root.querySelectorAll('[data-testid]')].map(e=>e.getAttribute('data-testid')))].slice(0,50),
    rows:[...root.querySelectorAll('[data-testid="msg-container"], [data-testid^="conv-msg-"], .message-out')].filter(e=>/BF-DIGEST:/.test(e.innerText||'')).slice(-8).map(e=>({
     markers:(e.innerText.match(/BF-DIGEST:[a-f0-9]{12}/g)||[]),textMarkers:(e.textContent.match(/BF-DIGEST:[a-f0-9]{12}/g)||[]),className:e.className,testid:e.getAttribute('data-testid'),
     labels:[...e.querySelectorAll('[aria-label]')].map(n=>({label:n.getAttribute('aria-label'),visible:!!n.getClientRects().length})).filter(n=>/Enviado|Entregado|Le.do|Sent|Delivered|Read/.test(n.label||'')).slice(0,5),
     icons:[...e.querySelectorAll('[data-icon]')].map(n=>n.getAttribute('data-icon')).slice(-10)
    }))
   })));
   return json(res,200,{receipt_dom:receiptDom,url:new URL(page.url()).origin,pane_side:await page.locator('#pane-side').count(),side:await page.locator('#side').count(),main:await page.locator('#main').count(),qr:await page.locator('[data-ref] canvas').count(),new_chat_buttons:selected,self_entries:selfTexts,dialogs:await page.getByRole('dialog').count(),remember_session:remember,storage});
  }
  if(u.pathname==='/qr'){
   if(!ready||await linked())return json(res,404,{error:'qr_not_available'});
   const qr=page.locator('[data-ref] canvas, canvas[aria-label*="QR"]');if(await qr.count()!==1)return json(res,503,{error:'waiting_for_qr'});
   res.writeHead(200,{'Content-Type':'image/png','Cache-Control':'no-store'});return res.end(await qr.screenshot());
  }
  res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Frame-Options':'DENY'});res.end(HTML);
 }catch(e){json(res,503,{error:'not_ready'});}
});
(async()=>{server.listen(Number(process.env.PORT||18996),process.env.LISTEN_HOST||'127.0.0.1');await startBrowser();setInterval(tick,60000);await tick();})().catch(e=>{console.error('whatsapp_start_failed:'+e.name+': '+e.message);process.exit(1)});
async function stop(){stopping=true;server.close();if(ctx)await ctx.close().catch(()=>{});if(xvfb)xvfb.kill('SIGTERM');process.exit(0)}
process.on('SIGTERM',stop);process.on('SIGINT',stop);
