// Arquivos do aluno, na ordem da página, para os testes de tela do grupo D (core/tests_v5_d.py).
module.exports=(extra)=>require('./carregar')(process.argv[2],['eventos.js','formulas.js','rico.js','app.js','fila.js','perfil.js','desempenho.js','duvidas.js','conversa.js','visuais.js'],{canManage:false,...extra})
