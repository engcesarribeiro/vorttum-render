// V22 e V29: "Sair da conta" apaga o andamento e o tema do aparelho, e o pagehide da saída não grava de novo.
const c=require('./comum')(),x=c.__x,ls=c.localStorage
ls.setItem('vortte-tema','escuro')
x(`db={profile:{entrada:'Já estudo'},conta:{nome:'Ana'},trains:[],treinos:[]}
run={id:900,i:0,answers:[{pick:2,seconds:40,status:'Respondida',note:'errei o juros composto'}]};runs={900:run};save()`)
const chaves=()=>{const k=[];for(let i=0;i<ls.length;i++)k.push(ls.key(i));return k}
console.log('ANTES:'+JSON.stringify(chaves()))
c.__L['d:submit'].forEach(f=>f({target:{matches:s=>s==='form[action="/sair/"]'}}))
c.__L['w:pagehide'].forEach(f=>f({}))
console.log('DEPOIS:'+JSON.stringify(chaves()))
