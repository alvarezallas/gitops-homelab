export function safePath(path) {
  return typeof path === 'string' && path.length > 0 && !/^[\s/]|[:\\\u0000-\u001f]/.test(path) && !path.split('/').some(s => s === '.' || s === '..')
}
const plain = value => String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
export function graphModel(data, { history = false, query = '' } = {}) {
  const all = Array.isArray(data?.pages) ? data.pages : []
  const q = plain(query.trim())
  const pages = all.filter(p => safePath(p.path) && p.isPublished !== false && !p.isRedirect && !['home','mapa'].includes(p.path) && !p.path.startsWith('knowledge/') && (history || !/^history(?:\/|$)/.test(p.path))).map(p => {
    const historical = p.path.startsWith('history/'); const bits = p.path.split('/')
    return { ...p, id: String(p.id), title: String(p.title || bits.at(-1)), historical, project: bits[historical ? 1 : 0] || 'general' }
  })
  const titles = new Map()
  for (const p of pages) if (!p.historical && /\/readme$/i.test(p.path)) titles.set(p.project, p.title.replace(/\s*·\s*Base de conocimiento.*$/i, '').replace(/\s*·\s*contexto general.*$/i, ''))
  const filtered = pages.filter(p => !q || plain(p.title + ' ' + p.path + ' ' + (titles.get(p.project) || '')).includes(q))
  const grouped = new Map()
  for (const p of filtered) { if (!grouped.has(p.project)) grouped.set(p.project, []); grouped.get(p.project).push(p) }
  const groups = [...grouped].map(([key, children]) => ({ key, title: titles.get(key) || key.replace(/-/g, ' '), pages: children.sort((a,b) => a.historical - b.historical || a.title.localeCompare(b.title, 'es')) })).sort((a,b) => a.title.localeCompare(b.title, 'es'))
  const ids = new Set(filtered.map(p => p.id))
  const links = (data?.links || []).filter(l => ids.has(String(l.source)) && ids.has(String(l.target)) && l.source !== l.target).map(l => ({ source: String(l.source), target: String(l.target) }))
  return { pages: filtered, groups, links, truncated: !!data?.truncated }
}
export function radialLayout(groups) {
  const weights = groups.map(g => g.pages.length + 5), total = weights.reduce((a,b) => a+b, 0) || 1
  let start = -Math.PI / 2; const nodes = [], spokes = [], byId = new Map()
  groups.forEach((g, index) => {
    const arc = weights[index] / total * Math.PI * 2, angle = start + arc/2, hue = (index * 137.508 + 170) % 360
    const project = { ...g, x: Math.cos(angle)*205, y: Math.sin(angle)*205, hue }
    const children = g.pages.map((p,j) => { const a = start + arc*(j+2)/(g.pages.length+3); const n = { ...p, x: Math.cos(a)*338, y: Math.sin(a)*338, hue }; byId.set(p.id,n); return n })
    nodes.push({ ...project, children }); spokes.push({ x: project.x, y: project.y }); start += arc
  })
  return { groups: nodes, byId, spokes }
}

// Stable world-space coordinates, independent of the camera and rendering surface.
const golden = Math.PI * (3 - Math.sqrt(5))
function sphere(index, count) {
  const y = 1 - 2 * (index + .5) / Math.max(count, 1)
  const radius = Math.sqrt(Math.max(0, 1-y*y)), angle = index * golden
  return {x:Math.cos(angle)*radius, y, z:Math.sin(angle)*radius}
}
export function neuralLayout(groups) {
  const nodes=[], edges=[], byId=new Map(), centers=[]
  groups.forEach((g,i)=>{
    const direction=sphere(i,groups.length), hue=(i*137.508+170)%360
    const center={...g,id:'project:'+g.key,kind:'project',project:g.key,x:direction.x*218,y:direction.y*218,z:direction.z*218,hue}
    centers.push(center);nodes.push(center);edges.push({source:{x:0,y:0,z:0},target:center,kind:'root'})
    g.pages.forEach((p,j)=>{
      const local=sphere(j,g.pages.length), radius=54+Math.min(42,Math.sqrt(g.pages.length)*4)
      const n={...p,kind:'page',x:center.x+local.x*radius,y:center.y+local.y*radius,z:center.z+local.z*radius,hue}
      nodes.push(n);byId.set(n.id,n);edges.push({source:center,target:n,kind:'branch'})
    })
  })
  return {nodes,edges,byId,centers}
}
export function project3D(point, yaw, pitch, zoom=1) {
  const x=point.x*Math.cos(yaw)+point.z*Math.sin(yaw)
  const z0=-point.x*Math.sin(yaw)+point.z*Math.cos(yaw)
  const y=point.y*Math.cos(pitch)-z0*Math.sin(pitch)
  const z=point.y*Math.sin(pitch)+z0*Math.cos(pitch)
  const perspective=1000/(1000-z)
  return {x:x*perspective*zoom,y:y*perspective*zoom,z,scale:perspective*zoom}
}
