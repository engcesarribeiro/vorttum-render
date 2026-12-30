// V12: o cartão Continuar com folha no limite do dia, parada ou ainda sendo preparada.
const c=require('./comum')(),x=c.__x
x("met={mapa:{alvo:{id:'a',nome:'A',tipo_nome:'x'},nos:[{id:'N01',nome:'Porcentagem simples'}],contagem:{},total:1},sessao:{sessao:3,revisao:{itens:[]},no:{tipo:'folha',no:'N01',folha:'B',versao:'original',pronta:false,limite:true,questoes:10}}}")
console.log('LIMITE:'+x("cartaoContinuar()"))
x("met.sessao.no.limite=false;met.sessao.no.parada=true")
console.log('PARADA:'+x("cartaoContinuar()"))
x("met.sessao.no.parada=false")
console.log('PREPARANDO:'+x("cartaoContinuar()"))
