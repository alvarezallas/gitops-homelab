import assert from 'node:assert/strict'
import { graphModel, radialLayout, safePath } from './block-bearsfamily-graph/model.js'
const data={pages:[{id:1,path:'app-a/readme',title:'App A · Base de conocimiento',isPublished:true},{id:2,path:'app-a/01-guia',title:'Guía actual',isPublished:true},{id:3,path:'history/app-a/20261229/01-guia',title:'Versión anterior',isPublished:true},{id:4,path:'app-b/draft',title:'Draft',isPublished:false},{id:5,path:'home',title:'Portada',isPublished:true},{id:6,path:'javascript:alert(1)',title:'Unsafe',isPublished:true}],links:[{source:1,target:2},{source:2,target:3}]}
const current=graphModel(data);assert.equal(current.pages.length,2);assert.equal(current.links.length,1);assert.equal(current.groups[0].title,'App A')
const historical=graphModel(data,{history:true});assert.equal(historical.pages.length,3);assert.equal(historical.links.length,2)
assert.equal(graphModel(data,{query:'guia'}).pages.length,1);assert.equal(graphModel(data,{query:'versión anterior'}).pages.length,0)
assert.equal(graphModel(data,{history:true,query:'versión anterior'}).pages.length,1)
const layout=radialLayout(current.groups);assert.equal(layout.byId.size,2);assert.ok([...layout.byId.values()].every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)))
for(const p of ['../secret','/outside','https://outside','foo/../secret','foo\\bar'])assert.equal(safePath(p),false)
console.log('Passed: current-only default, explicit history, permissions-filtered drafts, edge isolation, accent search, safe paths and finite layout')
