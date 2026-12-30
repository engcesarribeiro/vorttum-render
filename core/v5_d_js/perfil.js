// V25: /#perfil (troca de senha do /painel/) abre o Perfil com a troca de senha aberta.
const c=require('./comum')(),x=c.__x
const seg={open:false,scrollIntoView(){},querySelector(){return{focus(){}}}}
c.__sel={'#seguranca':seg}
c.location.hash='#perfil'
x(`api=async()=>({profile:{prova:'Caixa'},conta:{nome:'Ana',usuario:'ana'},treinos:[]})`)
;(async()=>{
 await x("init()")
 console.log('TELA:'+x("page"))
 console.log('SENHA:'+(seg.open?'aberta':'fechada'))
})()
