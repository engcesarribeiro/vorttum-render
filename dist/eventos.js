// Eventos sem script no HTML (CSP sem 'unsafe-inline', achado B1 da auditoria, 28/12/2026).
// As telas são montadas em texto e, em vez de onclick="go(4)", os elementos levam
// data-ao-click="go(4)" (também data-ao-change, -input, -submit, -toggle e -focus).
// Um ouvinte só, no documento, lê o atributo e chama a função pelo nome.
// Nada é avaliado como código: o texto tem que ser nome(argumentos), o nome tem que estar
// registrado em `acoes(...)` e cada argumento só pode ser número, texto entre aspas, true, false,
// null, this (o elemento), this.value ou event. A função que devolve false cancela o padrão
// (como o antigo onclick="return f()").
const ACOES=Object.create(null)
function acoes(fns){for(const[k,f]of Object.entries(fns))if(typeof f==='function')ACOES[k]=f}
function lerAcao(txt){
 const m=/^\s*([A-Za-z_$][\w$]*)\s*\(([\s\S]*)\)\s*;?\s*$/.exec(txt||'')
 if(!m)throw Error('ação inválida: '+txt)
 const args=[],s=m[2];let i=0
 const pula=()=>{while(i<s.length&&/\s/.test(s[i]))i++}
 pula()
 while(i<s.length){
  let fim,v
  if(s[i]==="'"||s[i]==='"'){
   const q=s[i];let j=i+1,t=''
   while(j<s.length&&s[j]!==q){if(s[j]==='\\'&&j+1<s.length){t+=s[j]+s[j+1];j+=2}else t+=s[j++]}
   if(j>=s.length)throw Error('aspas abertas: '+txt)
   v=q==='"'?JSON.parse('"'+t+'"'):t.replace(/\\(.)/g,'$1');fim=j+1
   args.push({v})
  }else{
   const r=/^[^,]*/.exec(s.slice(i))[0];fim=i+r.length
   const w=r.trim()
   if(w==='this'||w==='this.value'||w==='event')args.push({ref:w})
   else if(w==='true'||w==='false')args.push({v:w==='true'})
   else if(w==='null')args.push({v:null})
   else if(/^-?\d+(\.\d+)?$/.test(w))args.push({v:Number(w)})
   else throw Error('argumento não aceito: '+w)
  }
  i=fim;pula()
  if(i<s.length){if(s[i]!==',')throw Error('vírgula esperada: '+txt);i++;pula()}
 }
 return{nome:m[1],args}
}
function rodarAcao(el,tipo,ev){
 const txt=el.getAttribute('data-ao-'+tipo)
 let a
 try{a=lerAcao(txt)}catch(e){console.error(e);return}
 const f=ACOES[a.nome]
 if(!f){console.error('ação não registrada: '+a.nome);return}
 const vals=a.args.map(x=>x.ref==='this'?el:x.ref==='this.value'?el.value:x.ref==='event'?ev:x.v)
 if(f.apply(el,vals)===false)ev.preventDefault()
}
// Fase de captura: pega também o que não sobe na árvore (toggle do details, change disparado
// pelo próprio app). Só o elemento mais próximo do alvo roda, como o clique de dentro que
// antes parava a propagação para o de fora.
for(const[tipo,evento]of[['click','click'],['change','change'],['input','input'],['submit','submit'],['toggle','toggle'],['focus','focusin']])
 document.addEventListener(evento,ev=>{
  const alvo=ev.target instanceof Element?ev.target:ev.target?.parentElement
  const el=alvo?.closest('[data-ao-'+tipo+']')
  if(el)rodarAcao(el,tipo,ev)
 },true)
