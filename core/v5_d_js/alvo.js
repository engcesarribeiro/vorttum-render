// V11: trocar o alvo na Hoje relê /dados/ e redesenha o topo, o Perfil e o treino "do meu alvo".
const c=require('./comum')(),x=c.__x
c.__sel={'#selAlvo':{value:'concurso-caixa'}}
x(`db={profile:{prova:'Banco do Brasil',cargo:'Agente Comercial'},conta:{nome:'Ana'},metodo:{alvo:'bb',alvo_nome:'BB'},assuntos_treino:{assuntos:[{assunto:'Antigo',nos:[]}],folhas:{},max_nos:5},treinos:[],trains:[{id:'local'}]}
page=PAG_HOJE
const novoMapa={alvo:{id:'concurso-caixa',nome:'Caixa · Técnico Bancário',tipo_nome:'Concurso'},nos:[],contagem:{},total:5}
chamarFila=async(u,d)=>{if(u==='/fila/mapa/')return novoMapa;if(u==='/fila/diagnostica/')return{diagnostica:null};if(u.startsWith('/fila/sessao/'))return{falta:'diagnostica'};return{}}
chamarTreinos=async u=>u==='/dados/'?{profile:{prova:'Caixa',cargo:'Técnico Bancário',alvo:'concurso-caixa'},conta:{nome:'Ana'},metodo:{alvo:'concurso-caixa',alvo_nome:'Caixa'},assuntos_treino:{assuntos:[{assunto:'Novo',nos:[]}],folhas:{},max_nos:5},treinos:[]}:{}`)
;(async()=>{
 await x("salvarAlvo({disabled:false})")
 for(let i=0;i<5;i++)await new Promise(r=>setImmediate(r))
 const html=c.__log.filter(([n])=>n==='app').at(-1)[1]
 console.log('TOPO:'+/<h1>Hoje<\/h1><p>([^<]*)<\/p>/.exec(html)?.[1])
 console.log('PERFIL:'+x("alvoDoAluno()"))
 console.log('ASSUNTOS:'+JSON.stringify(x("assuntosDo('alvo')")))
 console.log('LOCAIS:'+JSON.stringify(x("db.trains")))
 console.log('CARTAO:'+x("met.mapa.alvo.nome"))
})()
