// V24: no simulado, "Faltam 5 minutos." uma vez por prova; outro simulado avisa de novo.
const c=require('./comum')(),x=c.__x,avisos=[];c.__avisos=avisos
x("aviso=(m)=>__avisos.push(m);db={profile:{},conta:{nome:'Ana'}}")
c.__sel={'#relogioFila':{textContent:'',classList:{toggle(){}}}}
const questao=(id,q)=>x(`met={mapa:{nos:[]},diag:{id:${id},tipo:'simulado',nome:'Simulado',usado:${56*60+q*20},limite:3600,respondidas:${20+q},total:30}}
 metRun={tipo:'prova',p:{tempo:120},q:{enunciado:'x',opcoes:['a','b']},pick:null,inicio:Date.now()};telaQuestaoProva()`)
for(let q=1;q<=4;q++)questao(10,q)
console.log('PROVA1:'+avisos.length)
for(let q=1;q<=3;q++)questao(11,q)
console.log('PROVA2:'+avisos.length)
