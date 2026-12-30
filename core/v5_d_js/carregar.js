// Carrega os scripts do aluno num contexto com um DOM mínimo (sem jsdom e sem rede) para rodar as telas no node (core/tests_v5_d.py).
const fs=require('fs'),vm=require('vm')
module.exports=function(raiz,arquivos,extra){
 const el=()=>({classList:{add(){},remove(){},toggle(){},contains(){return false}},setAttribute(){},getAttribute(){return null},addEventListener(){},appendChild(){},querySelector(){return null},querySelectorAll(){return[]},style:{}})
 const L={};const mkls=()=>{const o={};const d=(n,f)=>Object.defineProperty(o,n,{value:f,enumerable:false});d('getItem',k=>Object.prototype.hasOwnProperty.call(o,k)?o[k]:null);d('setItem',(k,v)=>{o[k]=String(v)});d('removeItem',k=>{delete o[k]});d('key',i=>Object.keys(o)[i]);Object.defineProperty(o,'length',{get:()=>Object.keys(o).length,enumerable:false});return o};const ls=mkls(),ss=mkls()
 const meta={server:'7'}
 const document={addEventListener:(t,f)=>{(L['d:'+t]=L['d:'+t]||[]).push(f)},querySelector:s=>{const m=/\[name=(\w+)\]/.exec(s);if(m&&meta[m[1]])return{content:meta[m[1]]};if(ctx.__sel&&ctx.__sel[s])return ctx.__sel[s];if(s==='#app')return ctx.__app;if(s==='#metodo'&&ctx.__app.innerHTML.includes('id="metodo"'))return ctx.__metodo;return null},querySelectorAll:()=>[],cookie:'',body:el(),documentElement:el(),createElement:el,hidden:false}
 const ctx={__L:L,document,window:{addEventListener(t,f){(L['w:'+t]=L['w:'+t]||[]).push(f)},scrollTo(){}},location:{hash:'',search:''},localStorage:ls,sessionStorage:ss,navigator:{},console,setTimeout:()=>0,clearTimeout(){},setInterval:()=>0,clearInterval(){},fetch:async()=>{throw Error('sem rede')},AbortController:class{abort(){}},URLSearchParams,CSS:{escape:s=>s},requestAnimationFrame:()=>0,MutationObserver:class{observe(){}},matchMedia:null,confirm:()=>true,alert(){},Element:class{},...extra}
 ctx.window.document=document;ctx.window.localStorage=ls;ctx.window.sessionStorage=ss;ctx.__log=[];const rec=n=>{const o=el();let h='';Object.defineProperty(o,'innerHTML',{get:()=>h,set:v=>{h=v;ctx.__log.push([n,v])}});return o};ctx.__app=rec('app');ctx.__metodo=rec('metodo');ctx.globalThis=ctx
 vm.createContext(ctx)
 const src=arquivos.map(f=>fs.readFileSync(raiz+'/dist/'+f,'utf8')).join('\n;\n')
 vm.runInContext(src+'\n;globalThis.__x=(s)=>eval(s)',ctx,{filename:'aluno.js'})
 return ctx
}
