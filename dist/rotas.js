// Entrada do app: decide entre a área do aluno e o admin (achado B13 da auditoria, 28/12/2026).
// O código das telas da equipe (admin.js, gestao.js, mapa.js, edicoes.js) só vem para quem é da
// equipe: o servidor tira esses arquivos da página do aluno e os serve em /equipe/js/ com login.
// Na prévia sem servidor (!server) a página traz tudo.
const canManage = !server || !!document.querySelector('meta[name=catalogo]')
// custo-ia/<teste> e custo-ia/<teste>/<folha>: tela do teste de custo da IA (achado B22 da auditoria de 28/12)
function isAdmin(){return canManage&&/^#admin((\/(questoes|reportes|lotes|alunos|editais))?(\/\d+)?|\/(mapa|teoria)(\/[A-Za-z0-9_-]+)?|\/custo-ia\/\d+(\/\d+)?)$/.test(location.hash)}
let bb
async function carregarBB(){
 if(!server&&!bb){
  const response=await fetch('previa-bb.json')
  if(!response.ok)throw Error("Acervo indisponível")
  bb=await response.json()
 }
}
async function route(){
 if(isAdmin()&&typeof loadCatalog==='function'){
  if(!server)db=JSON.parse(localStorage.getItem(key)||'{}')
  const banco=new URLSearchParams(location.search).get('banco')
  if(server&&gRota()!==false)return
  const id=(location.hash.match(/^#admin\/(\d+)$/)||[])[1]
  filters={banco:banco||bancos[0],q:id||'',recorte:id?'':'Históricas'}
  await carregarBB()
  await loadCatalog()
 }else await init()
}
window.addEventListener('hashchange',route)
route()
