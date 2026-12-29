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
