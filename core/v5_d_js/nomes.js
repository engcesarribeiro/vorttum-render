// V20: revisão de nó que ficou fora do alvo: a tela usa o nome que vem no item da sessão, nunca o código do nó.
const c=require('./comum')(),x=c.__x
x(`db={profile:{},conta:{nome:'Ana'}}
met={mapa:{alvo:{id:'a',nome:'A',tipo_nome:'x'},nos:[{id:'N01',nome:'Porcentagem simples'}],contagem:{},total:1},
 sessao:{sessao:3,revisao:{itens:[{tipo:'R',no:'X38',nome:'Juros compostos',revisao:'R1',pronta:true,tempo:600,ids:[1]},{tipo:'RX',no:'Q77',revisao:'RX1',pronta:false,tempo:600}]},
 no:{tipo:'espera',nos:['X38'],nomes:['Juros compostos']}}}`)
console.log('CONTINUAR:'+x("cartaoContinuar()"))
console.log('SESSAO:'+x("cartaoSessao()"))
console.log('ITEM:'+x("nomeItem(met.sessao.revisao.itens[0])"))
console.log('SEMNOME:'+x("nomeNo('Q77')"))
