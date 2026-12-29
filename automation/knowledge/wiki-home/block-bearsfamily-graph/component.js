import { LitElement, html, css } from 'lit'
import { graphModel, neuralLayout, project3D } from './model.js'
import { baseStyles } from './styles.js'

export class BearsfamilyGraph extends LitElement {
  static definition = {block:'bearsfamily-graph',version:'1.2.0',name:'Bearsfamily · Red de conocimiento 3D',description:'Proyectos y documentos en una red neuronal tridimensional. Histórico bajo demanda.',icon:'graph',props:[]}
  static properties = {data:{state:true},busy:{state:true},error:{state:true},query:{state:true},history:{state:true},selected:{state:true},relations:{state:true},zoom:{state:true},updatedAt:{state:true},autoRotate:{state:true},hover:{state:true},_pageIndex:{state:true},_pageSize:{state:true}}
  static styles = [baseStyles,css`
    .head{padding:10px 20px}.eyebrow{font-size:10px;margin-bottom:4px}h2{font-size:20px}.meta{margin-top:5px}.toolbar{padding:8px 16px}.foot{padding:7px 16px}
    .pager{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:7px 10px;border-top:1px solid #1b3142;font-size:11px;color:#95b3c5}.pager button{padding:5px 8px;font-size:12px}
    .scroll{overflow:hidden!important;display:block!important}.entry{height:46px;margin:0;padding:7px 9px}.entry.doc-entry{height:62px}.entry .txt{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:12px}.entry small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:3px}.back{margin-bottom:6px}.aside-head{padding:10px 13px}.aside-head p{margin-top:4px}
    @media(min-width:901px) and (min-height:600px){
      .shell{height:var(--map-height,calc(100dvh - 320px));display:grid;grid-template-rows:auto auto minmax(0,1fr) auto;min-height:0}
      .body{height:100%;min-height:0;align-items:stretch}.stage,.aside{height:100%!important;min-height:0;max-height:none}.empty{min-height:0;overflow:hidden;padding:15px}
    }
    .body{min-height:0;align-items:start}.aside{height:clamp(480px,65vh,760px)}.scroll{flex:1;min-height:0;max-height:none}
    .stage{background:radial-gradient(ellipse at 48% 48%,#102839 0,#061120 58%,#030a13 100%)}.canvas:focus-visible{outline:2px solid var(--cyan);outline-offset:-3px}
    .controls{position:absolute;bottom:15px;left:15px;right:15px;display:flex;gap:5px;flex-wrap:wrap;pointer-events:none}.controls button{pointer-events:auto;background:#0b1c2be8;backdrop-filter:blur(8px)}.hint{position:absolute;top:15px;left:17px;font:10px ui-monospace,monospace;color:#85acbf;pointer-events:none;letter-spacing:.5px}.tooltip{position:absolute;top:42px;left:17px;max-width:calc(100% - 34px);padding:10px 13px;border:1px solid #2c6173;border-radius:8px;background:#06111df0;pointer-events:none;font-size:13px;overflow-wrap:anywhere;box-shadow:0 6px 25px #0006}.tooltip small{display:block;color:#91acbf;margin-top:4px;font-size:10px}.controls .legend{position:static;margin-left:auto;align-self:center;padding:5px;background:#06111dc0}.legend i{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--gold);margin-right:5px}.legend .doc{background:var(--cyan);margin-left:10px}
    @media(max-width:900px){.aside{height:400px}.controls{left:10px;right:10px;bottom:10px}.controls button{font-size:12px;padding:8px}.hint{font-size:9px}}
  `]
  constructor(){
    super();Object.assign(this,{data:null,busy:false,error:'',query:'',history:false,selected:'',relations:true,zoom:1,updatedAt:'',hover:null,_pageIndex:0,_pageSize:5})
    this._yaw=.35;this._pitch=-.18;this._drag=null;this._inView=true;this._dirty=true;this._hits=[]
    this._motion=window.matchMedia('(prefers-reduced-motion: reduce)');this.autoRotate=!this._motion.matches
    this._onMotion=()=>{if(this._motion.matches)this.autoRotate=false}
    this._onVisible=()=>{if(document.visibilityState==='visible'){this._dirty=true;this.load()}}
    this._onFit=()=>this.fitViewport()
  }
  connectedCallback(){super.connectedCallback();this.load();this._timer=setInterval(()=>{if(document.visibilityState==='visible')this.load()},60000);document.addEventListener('visibilitychange',this._onVisible);window.addEventListener('focus',this._onVisible);window.addEventListener('resize',this._onFit);this._motion.addEventListener('change',this._onMotion);this._frame=requestAnimationFrame(t=>this.tick(t))}
  disconnectedCallback(){super.disconnectedCallback();clearInterval(this._timer);cancelAnimationFrame(this._frame);this._resize?.disconnect();this._fitObserver?.disconnect();this._listObserver?.disconnect();this._intersection?.disconnect();this._abort?.abort();document.removeEventListener('visibilitychange',this._onVisible);window.removeEventListener('focus',this._onVisible);window.removeEventListener('resize',this._onFit);this._motion.removeEventListener('change',this._onMotion)}
  updated(changed){
    if(['query','history','selected'].some(k=>changed.has(k)))this._pageIndex=0
    if(['data','query','history'].some(k=>changed.has(k))){this._model=graphModel(this.data,{history:this.history,query:this.query});this._layout=neuralLayout(this._model.groups);this.hover=null}
    this._dirty=true
    const canvas=this.renderRoot.querySelector('canvas')
    if(canvas!==this._canvas){this._resize?.disconnect();this._intersection?.disconnect();this._canvas=canvas
      if(canvas){this._resize=new ResizeObserver(()=>{this._dirty=true});this._resize.observe(canvas);this._intersection=new IntersectionObserver(entries=>{this._inView=entries[0].isIntersecting;this._dirty=true});this._intersection.observe(canvas)}}
    const list=this.renderRoot.querySelector('.scroll')
    if(list!==this._list){this._listObserver?.disconnect();this._list=list;if(list){this._listObserver=new ResizeObserver(()=>this.fitList());this._listObserver.observe(list)}}
    if(!this._fitObserver){const root=this.closest('.page-container-scrl');if(root){this._fitObserver=new ResizeObserver(this._onFit);this._fitObserver.observe(root);const footer=root.querySelector(':scope > footer');if(footer)this._fitObserver.observe(footer)}}
    this.fitViewport();this.fitList()
  }
  fitViewport(){
    const root=this.closest('.page-container-scrl');if(!root)return
    const offset=this.getBoundingClientRect().top-root.getBoundingClientRect().top+root.scrollTop
    const parent=this.closest('.page-container-body'),padding=parent?parseFloat(getComputedStyle(parent).paddingBottom)||0:16
    const footer=root.querySelector(':scope > footer')?.getBoundingClientRect().height||0
    const available=Math.floor(root.clientHeight-offset-padding-footer-22)
    if(available>100)this.style.setProperty('--map-height',available+'px')
  }
  fitList(){if(!this._list)return;const size=Math.max(1,Math.floor((this._list.clientHeight-20)/(this.selected?62:46)));if(size!==this._pageSize){this._pageSize=size;this._pageIndex=0}}
  async load(){
    if(this.busy)return;this.busy=true;this.error='';this._abort=new AbortController()
    try{const state=WIKI_STATE;const data=await API_CLIENT.get(`sites/${state.site.id}/tree/graph`,{searchParams:{locale:state.page.locale},signal:this._abort.signal}).json();if(!Array.isArray(data.pages))throw Error('Invalid graph');this.data=data;this.updatedAt=new Date().toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'})}
    catch(e){if(e.name!=='AbortError'){this.data=null;this.error='No se ha podido cargar el mapa. Comprueba tu sesión y vuelve a intentarlo.'}}
    finally{this.busy=false}
  }
  href(page){return `${WIKI_STATE.site.localeUrlPrefix(WIKI_STATE.page.locale)}/${page.path}`}
  navigate(event,page){if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;event.preventDefault();WIKI_ROUTER.push(this.href(page))}
  choose(key){this.selected=this.selected===key?'':key;this.hover=null}
  reset(){this.zoom=1;this._yaw=.35;this._pitch=-.18;this.hover=null;this._dirty=true}
  magnify(factor){this.zoom=Math.min(3,Math.max(.55,this.zoom*factor))}
  pointerDown(e){if(e.button!==0)return;this._drag={id:e.pointerId,x:e.clientX,y:e.clientY,yaw:this._yaw,pitch:this._pitch,moved:false};this.hover=null;e.currentTarget.setPointerCapture(e.pointerId)}
  pointerMove(e){
    if(this._drag){const dx=e.clientX-this._drag.x,dy=e.clientY-this._drag.y;if(Math.hypot(dx,dy)>5)this._drag.moved=true;if(this._drag.moved){this._yaw=this._drag.yaw+dx*.008;this._pitch=Math.max(-1.5,Math.min(1.5,this._drag.pitch+dy*.008));this._dirty=true}return}
    const hit=this.hit(e);if(hit?.id!==this.hover?.id)this.hover=hit||null;e.currentTarget.style.cursor=hit?'pointer':'grab'
  }
  pointerUp(e){const drag=this._drag;this._drag=null;if(!drag||drag.id!==e.pointerId||drag.moved)return;const hit=this.hit(e);if(hit?.kind==='project')this.choose(hit.project);else if(hit?.kind==='page')WIKI_ROUTER.push(this.href(hit))}
  hit(e){const rect=e.currentTarget.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;return [...this._hits].reverse().find(p=>Math.hypot(p.screenX-x,p.screenY-y)<p.hitRadius)}
  key(e){if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','Home'].includes(e.key))e.preventDefault();if(e.key==='ArrowLeft')this._yaw-=.12;if(e.key==='ArrowRight')this._yaw+=.12;if(e.key==='ArrowUp')this._pitch-=.1;if(e.key==='ArrowDown')this._pitch+=.1;if(e.key==='+'||e.key==='=')this.magnify(1.2);if(e.key==='-')this.magnify(1/1.2);if(e.key==='Home')this.reset();this._dirty=true}
  tick(time){
    if(!this.isConnected)return
    const dt=Math.min(60,time-(this._lastTime||time));this._lastTime=time
    if(this._canvas&&this._inView&&document.visibilityState==='visible'&&time-(this._lastDraw||0)>32){const moving=this.autoRotate&&!this._drag&&!this.hover;if(moving){this._yaw+=dt*.00012;this._dirty=true}if(this._dirty){this.draw(time,moving);this._dirty=false;this._lastDraw=time}}
    this._frame=requestAnimationFrame(t=>this.tick(t))
  }
  draw(time,moving){
    const canvas=this._canvas,layout=this._layout;if(!canvas||!layout)return
    const rect=canvas.getBoundingClientRect(),w=rect.width,h=rect.height;if(!w||!h)return
    const dpr=Math.min(window.devicePixelRatio||1,2),cw=Math.round(w*dpr),ch=Math.round(h*dpr);if(canvas.width!==cw||canvas.height!==ch){canvas.width=cw;canvas.height=ch}
    const ctx=canvas.getContext('2d');if(!ctx)return;ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h)
    const unit=Math.min(w/860,(h-70)/760),cx=w/2,cy=h/2-2
    const project=p=>{const v=project3D(p,this._yaw,this._pitch,this.zoom);return {...v,x:cx+v.x*unit,y:cy+v.y*unit}}
    const color=(node,alpha)=>node.historical?`rgba(169,145,192,${alpha})`:`hsla(${node.hue??180},82%,66%,${alpha})`
    const curve=(a,b)=>{const u=project(a),v=project(b),m=project({x:(a.x+b.x)*.42,y:(a.y+b.y)*.42,z:(a.z+b.z)*.42});return {u,v,m}}
    const core=project({x:0,y:0,z:0});ctx.strokeStyle='#20dce51c';ctx.lineWidth=1
    for(let i=0;i<3;i++){ctx.beginPath();ctx.ellipse(core.x,core.y,(105+i*33)*unit*this.zoom,(24+i*7)*unit*this.zoom,this._yaw*.3+i*.9,0,Math.PI*2);ctx.stroke()}
    const links=this.relations?(this._model?.links||[]).map(l=>({source:layout.byId.get(l.source),target:layout.byId.get(l.target),kind:'relation'})).filter(l=>l.source&&l.target):[]
    const edges=[...links,...layout.edges]
    for(let i=0;i<edges.length;i++){
      const e=edges[i],{u,v,m}=curve(e.source,e.target),selected=!this.selected||e.target.project===this.selected||e.source.project===this.selected
      const depth=Math.max(.12,Math.min(1,((u.z+v.z)/2+440)/800)),alpha=(e.kind==='relation'?.17:e.kind==='root'?.30:.35)*depth*(selected?1:.14)
      ctx.strokeStyle=e.kind==='root'?`rgba(242,187,89,${alpha})`:`rgba(45,217,225,${alpha})`;ctx.lineWidth=e.kind==='root'?1.1:.7
      ctx.beginPath();ctx.moveTo(u.x,u.y);ctx.quadraticCurveTo(m.x,m.y,v.x,v.y);ctx.stroke()
      if(moving&&selected&&i%13===0){const t=(time*.00018+i*.173)%1,q=1-t,x=q*q*u.x+2*q*t*m.x+t*t*v.x,y=q*q*u.y+2*q*t*m.y+t*t*v.y;ctx.fillStyle=`rgba(116,249,255,${depth*.8})`;ctx.beginPath();ctx.arc(x,y,1.5,0,Math.PI*2);ctx.fill()}
    }
    const nodes=[...layout.nodes,{id:'core',kind:'core',title:'BearsFamily',x:0,y:0,z:0}].map(n=>({...n,p:project(n)})).sort((a,b)=>a.p.z-b.p.z)
    this._hits=[]
    for(const n of nodes){
      const p=n.p,selected=!this.selected||n.project===this.selected||n.kind==='core',depth=Math.max(.2,Math.min(1,(p.z+420)/760)),alpha=depth*(selected?1:.16),isProject=n.kind==='project',isCore=n.kind==='core',hover=n.id===this.hover?.id
      const r=(isCore?20:isProject?7.2:n.historical?2.3:3.1)*p.scale*unit*(hover?1.4:1),glowRadius=Math.max(1,r*(isCore?3.8:isProject?4:3)),glow=ctx.createRadialGradient(p.x,p.y,0,p.x,p.y,glowRadius),hue=isCore?183:isProject?40:n.hue
      glow.addColorStop(0,`hsla(${hue},95%,65%,${alpha*(isCore?.4:.25)})`);glow.addColorStop(1,`hsla(${hue},95%,55%,0)`);ctx.fillStyle=glow;ctx.beginPath();ctx.arc(p.x,p.y,glowRadius,0,Math.PI*2);ctx.fill()
      ctx.fillStyle=isCore?'#071723':isProject?`rgba(27,45,54,${alpha})`:color(n,alpha);ctx.strokeStyle=isCore?`rgba(55,235,244,${alpha})`:isProject?`rgba(255,201,101,${alpha})`:color(n,alpha*.5);ctx.lineWidth=isCore?1.5:isProject?1.5:.5;ctx.beginPath();ctx.arc(p.x,p.y,Math.max(.7,r),0,Math.PI*2);ctx.fill();ctx.stroke()
      if(isCore){ctx.fillStyle='#b9f5f8';ctx.textAlign='center';ctx.font=`600 ${Math.max(9,11*unit)}px Segoe UI`;ctx.fillText('BearsFamily',p.x,p.y+4)}
      else if(isProject&&selected){let label=n.title.length>26?n.title.slice(0,25)+'…':n.title;ctx.font=`${hover?'600':'500'} ${Math.max(10,11*p.scale*unit)}px Segoe UI`;ctx.textAlign='left';const lx=p.x+r+7,ly=p.y+4;ctx.lineWidth=3;ctx.strokeStyle='#06111df0';ctx.strokeText(label,lx,ly);ctx.fillStyle=`rgba(233,242,246,${Math.max(.45,depth)})`;ctx.fillText(label,lx,ly)}
      if(!isCore&&selected)this._hits.push({...n,screenX:p.x,screenY:p.y,hitRadius:Math.max(isProject?13:8,r+4)})
    }
  }
  render(){
    const model=graphModel(this.data,{history:this.history,query:this.query}),group=model.groups.find(g=>g.key===this.selected)
    const items=group?group.pages:model.groups,pages=Math.max(1,Math.ceil(items.length/this._pageSize)),page=Math.min(this._pageIndex,pages-1),visible=items.slice(page*this._pageSize,(page+1)*this._pageSize)
    return html`<section class="shell" aria-label="Red neuronal de conocimiento Bearsfamily">
      <header class="head"><div><p class="eyebrow">BEARSFAMILY / NEURAL KNOWLEDGE</p><h2>Tu conocimiento, conectado.</h2><div class="meta">Red 3D · ${model.groups.length} proyectos · ${model.pages.length} documentos ${this.history?'y versiones':'vigentes'}</div></div><div class="pill"><span class="live-dot"></span>${this.history?'Archivo incluido':'Conocimiento vigente'}</div></header>
      <div class="toolbar"><input class="search" type="search" aria-label="Buscar en el mapa" placeholder="Busca un proyecto o documento…" .value=${this.query} @input=${e=>{this.query=e.target.value;this.reset()}}><label class="toggle"><input type="checkbox" .checked=${this.relations} @change=${e=>this.relations=e.target.checked}>Relaciones</label><label class="toggle"><input type="checkbox" .checked=${this.history} @change=${e=>{this.history=e.target.checked;this.reset()}}>Mostrar histórico</label><button aria-label="Actualizar mapa" ?disabled=${this.busy} @click=${()=>this.load()}>${this.busy?'Actualizando…':'Actualizar'}</button></div>
      ${this.error?html`<div class="empty" role="alert">${this.error}</div>`:!this.data?html`<div class="empty" role="status">Cargando tus proyectos…</div>`:!model.pages.length?html`<div class="empty">No hay documentos para esta búsqueda.</div>`:html`<div class="body"><div class="stage">
      <canvas class="canvas" tabindex="0" role="img" aria-label="Red 3D de proyectos y documentos. Arrastra para girar, rueda para acercar. Flechas para girar, más o menos para zoom. Usa la lista para abrir documentos con teclado." @wheel=${e=>{e.preventDefault();this.magnify(e.deltaY<0?1.08:1/1.08)}} @keydown=${this.key} @pointerdown=${this.pointerDown} @pointermove=${this.pointerMove} @pointerup=${this.pointerUp} @pointercancel=${()=>this._drag=null} @lostpointercapture=${()=>this._drag=null} @pointerleave=${()=>{if(!this._drag)this.hover=null}}></canvas>
      <div class="hint">ARRASTRA PARA GIRAR · RUEDA PARA ZOOM · CLIC PARA EXPLORAR</div>${this.hover?html`<div class="tooltip" role="status">${this.hover.title}<small>${this.hover.kind==='project'?this.hover.pages.length+' documentos · Clic para explorar':this.hover.path}</small></div>`:''}
      <div class="controls"><button aria-label="Alejar" @click=${()=>this.magnify(1/1.2)}>−</button><button aria-label="Ajustar grafo" @click=${this.reset}>Centrar</button><button aria-label="Acercar" @click=${()=>this.magnify(1.2)}>+</button><button aria-label="Rotación automática" aria-pressed=${this.autoRotate} @click=${()=>this.autoRotate=!this.autoRotate}>${this.autoRotate?'Ⅱ Pausar giro':'▷ Girar'}</button><div class="legend"><i></i>Proyecto<i class="doc"></i>Documento</div></div></div>
      <aside class="aside"><div class="aside-head">${group?html`<button class="back" @click=${()=>this.selected=''}>← Todos los proyectos</button>`:''}<h3>${group?.title||'Explora la red'}</h3><p>${group?'Selecciona una guía para abrirla.':'Núcleos: proyectos · Neuronas: documentos.'}</p></div><div class="scroll">${group?visible.map(p=>html`<a class="entry doc-entry" title=${p.title} href=${this.href(p)} @click=${e=>this.navigate(e,p)}><span class="txt">${p.title}<small>${p.historical?'ARCHIVO · ':''}${p.path}</small></span><span aria-hidden="true">↗</span></a>`):visible.map(g=>html`<button class="entry" title=${g.title} @click=${()=>this.choose(g.key)}><span class="txt">${g.title}</span><span class="count">${g.pages.length}</span></button>`)}</div><nav class="pager" aria-label="Páginas del listado"><button aria-label="Página anterior del listado" ?disabled=${page===0} @click=${()=>this._pageIndex=page-1}>←</button><span aria-live="polite">${page+1} / ${pages} · ${items.length} ${group?'guías':'proyectos'}</span><button aria-label="Página siguiente del listado" ?disabled=${page===pages-1} @click=${()=>this._pageIndex=page+1}>→</button></nav></aside></div>`}
      <footer class="foot"><span>${this.history?'El archivo conserva versiones anteriores.':'El histórico queda fuera de esta vista.'} ${model.truncated?'Vista parcial: acota la selección.':''}</span><span>${this.updatedAt?'Actualizado '+this.updatedAt+' · ':''}Autoactualización · <a href="/knowledge/inventario">Índice de documentos ↗</a></span></footer>
    </section>`
  }
}
customElements.define('block-bearsfamily-graph',BearsfamilyGraph)
