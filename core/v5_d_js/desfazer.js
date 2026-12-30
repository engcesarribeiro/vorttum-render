// V23: excluir um treino com outro sendo gerado, a consulta de 8 s no meio e o Desfazer.
const timers=[]
const c=require('./comum')(),x=c.__x
c.setTimeout=(f,ms)=>{timers.push({f,ms});return timers.length}
c.__srv=[{id:1,titulo:'Gerando',status:'gerando',assuntos:[]},{id:2,titulo:'Porcentagem',status:'pronto',assuntos:[]}]
x(`db={profile:{},conta:{nome:'Ana'},treinos:__srv.slice()};chamarTreinos=async()=>({treinos:__srv.slice()})`)
x('vigiarTreinos()')
const vigia=timers.at(-1)
x('excluirTreino(2)')
;(async()=>{
 await vigia.f()
 console.log('CONSULTA:'+JSON.stringify(x('db.treinos.map(t=>t.id)')))
 x('desfazerExclusao(2)')
 console.log('DESFEITO:'+JSON.stringify(x('db.treinos.map(t=>t.id)')))
 console.log('CARTOES:'+(x('cardsTreinos()').match(/data-treino="2"/g)||[]).length)
})()
