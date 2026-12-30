// V21: "Sim, fechar o ciclo" na ficha da última folha; a comemoração fica depois da consulta que troca o met.
const c=require('./comum')(),x=c.__x
x(`db={profile:{},conta:{nome:'Ana'},metodo:{ciclos_7dias:3,sessoes:3,total:10,dominados:2}}
met={mapa:{alvo:{id:'a',nome:'A',tipo_nome:'x'},nos:[],contagem:{},total:10},sessao:{sessao:3,revisao:{itens:[]},no:{tipo:'feito'}}}
page=PAG_HOJE
chamarFila=async(u,d)=>{if(u==='/fila/sessao/'&&d)return{sessao:{sessao:4,revisao:{itens:[]},no:{tipo:'feito'}}};if(u.startsWith('/fila/sessao/'))return{sessao:4,revisao:{itens:[]},no:{tipo:'feito'}};if(u==='/fila/mapa/')return{alvo:{id:'a',nome:'A',tipo_nome:'x'},nos:[],contagem:{},total:10};if(u==='/fila/diagnostica/')return{diagnostica:null};return{}}
chamarTreinos=async()=>({previsao:null,metodo:{ciclos_7dias:4,sessoes:4}})
shell('<div class="narrow">ficha '+perguntaFechar()+'</div>',PAG_HOJE)`)
c.__log.length=0
;(async()=>{
 await x("concluirSessao({disabled:false},1)")
 for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r))
 const ultimo=c.__log.filter(([n])=>n==='metodo').at(-1)
 console.log('FICA:'+(ultimo&&ultimo[1].includes('Ciclo 3 feito')?'com':'sem'))
 x("go(2)");x("go(6)")
 for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r))
 const volta=c.__log.filter(([n])=>n==='metodo').at(-1)
 console.log('VOLTANDO:'+(volta&&volta[1].includes('Ciclo 3 feito')?'com':'sem'))
})()
