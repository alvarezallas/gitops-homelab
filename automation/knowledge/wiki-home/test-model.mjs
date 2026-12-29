import assert from 'node:assert/strict'
import { graphModel, radialLayout, safePath, neuralLayout, project3D } from './block-bearsfamily-graph/model.js'
const data={pages:[{id:1,path:'app-a/readme',title:'App A · Base de conocimiento',isPublished:true},{id:2,path:'app-a/01-guia',title:'Guía actual',isPublished:true},{id:3,path:'history/app-a/20261229/01-guia',title:'Versión anterior',isPublished:true},{id:4,path:'app-b/draft',title:'Draft',isPublished:false},{id:5,path:'home',title:'Portada',isPublished:true},{id:6,path:'javascript:alert(1)',title:'Unsafe',isPublished:true}],links:[{source:1,target:2},{source:2,target:3}]}
const current=graphModel(data);assert.equal(current.pages.length,2);assert.equal(current.links.length,1);assert.equal(current.groups[0].title,'App A')
const historical=graphModel(data,{history:true});assert.equal(historical.pages.length,3);assert.equal(historical.links.length,2)
assert.equal(graphModel(data,{query:'guia'}).pages.length,1);assert.equal(graphModel(data,{query:'versión anterior'}).pages.length,0)
assert.equal(graphModel(data,{history:true,query:'versión anterior'}).pages.length,1)
const layout=radialLayout(current.groups);assert.equal(layout.byId.size,2);assert.ok([...layout.byId.values()].every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)))
for(const p of ['../secret','/outside','https://outside','foo/../secret','foo\\bar'])assert.equal(safePath(p),false)
console.log('Passed: current-only default, explicit history, permissions-filtered drafts, edge isolation, accent search, safe paths and finite layout')
const neural=neuralLayout(historical.groups)
assert.equal(neural.nodes.length,historical.pages.length+historical.groups.length)
assert.equal(neural.byId.size,historical.pages.length)
assert.deepEqual(neuralLayout(historical.groups),neural)
for(const n of neural.nodes){for(const yaw of [0,.5,2,Math.PI]){const p=project3D(n,yaw,.3,1);assert.ok([p.x,p.y,p.z,p.scale].every(Number.isFinite));assert.ok(p.scale>0)}}
assert.notEqual(project3D({x:100,y:0,z:100},0,0).x,project3D({x:100,y:0,z:100},Math.PI/2,0).x)
assert.ok(project3D({x:100,y:0,z:200},0,0).scale>project3D({x:100,y:0,z:-200},0,0).scale)
assert.equal(neuralLayout([]).nodes.length,0)
console.log('Passed: stable 3D layout, complete node coverage, finite camera rotation and depth perspective')
