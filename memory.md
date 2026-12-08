# Memória do Projeto — Gestão Financeira Pessoal

Este documento é incremental e serve como diário de bordo para registrar o progresso, decisões arquiteturais (ADRs), marcos concluídos e próximos passos.

---

## 1. Status Geral do Projeto
* **Fase Atual:** Fase 3 — Gestão Financeira Pessoal (2º Produto Funcional)
* **Estado:** MVP + importação de CSV e dívidas, publicado no Railway (serviço único: frontend + API + PostgreSQL)
* **Última Atualização:** 2026-12-08

---

## 2. Backlog de Tarefas

### A Fazer (Sprint Atual / Próximos Passos)
- [ ] Estudo de caso do portfólio (`context.md` §5)
- [ ] Tag de versão (ex.: `v1.0.0`) e limpeza das branches de feature já mescladas

### Em Andamento

### Concluído
- [x] Excluir um lançamento gerado por recorrente não o recria mais (tabela `skipped_occurrences`, ADR-010; 137 testes no backend)
- [x] Produção: `ALLOW_REGISTRATION=false` aplicado, TCP Proxy do Postgres removido, saldo/extrato/dívidas conferidos e despesa nova lançada com sucesso (sequências de ID ok) — confirmado pelo usuário em 2026-12-08
- [x] Estratégia e documentação base (`CLAUDE.md`, `context.md`, `memory.md`)
- [x] Stack do backend e setup (FastAPI, SQLAlchemy, Alembic, pytest, uv)
- [x] Modelagem das tabelas `users`, `accounts`, `categories`, `transactions` e migração inicial
- [x] Autenticação (cadastro, login JWT, `/auth/me`) e isolamento por `user_id`
- [x] CRUD de contas, categorias (com padrão no cadastro) e transações
- [x] Agregadores de saldo, resumo mensal e despesas por categoria
- [x] Despesas recorrentes (`recurring_rules`, geração mensal idempotente)
- [x] Exportação do extrato em CSV
- [x] Frontend: login/cadastro, resumo com gráfico, lançamento rápido, extrato com edição/exclusão/CSV, contas e categorias (21 testes)
- [x] Edição de recorrentes (com opção de reclassificar os lançamentos já gerados)
- [x] Seleção múltipla nos lançamentos: excluir, trocar categoria e mover de conta em lote
- [x] Importação de extrato CSV (fatura e conta Nubank, genérico) com prévia e deduplicação
- [x] Controle de dívidas (progresso, prazo, parcela sugerida, pagamentos como despesas)
- [x] Tela de recorrentes (com lançamento automático do mês) e gráfico de evolução mensal (`/reports/monthly-history`)
- [x] Dados do SQLite local copiados para o PostgreSQL do Railway (`python -m app.copiar_banco`)
- [x] Bloqueio de novos cadastros (`ALLOW_REGISTRATION`)
- [x] Sistema de design Obsidiana aplicado ao front (tema escuro único, dourado `#d9b26a`, Fraunces + Hanken Grotesk via Google Fonts; tokens em `frontend/src/index.css`; variáveis antigas `--bg`, `--surface`, `--primary`… mantidas e remapeadas)
- [x] Cores padrão das categorias trocadas pelas do Obsidiana (`DEFAULT_CATEGORIES` + migração `b7d41c9e5a10`, que só altera categorias ainda com a cor padrão antiga; cores personalizadas ficam intactas)
- [x] Deploy em serviço único no Railway (Dockerfile multi-estágio, ADR-007); migração rodou no PostgreSQL real e `/api/health/ready` respondeu
- [x] Hardening (config por ambiente, CORS, limite de login, `/docs` fechado em produção) e Docker (testados sem Docker/PostgreSQL reais)
- [x] Testes de isolamento entre usuários e de cálculos financeiros (133 testes no backend, 27 no frontend)

---

## 3. Registro de Decisões Técnicas (ADRs Simples)

### [ADR-001] Armazenamento de Valores Monetários em Centavos (Inteiro)
* **Data:** 2026-09-03
* **Contexto:** Tipos `FLOAT` ou `DOUBLE` em bancos e linguagens sofrem com arredondamentos imprecisos de ponto flutuante (ex: `0.1 + 0.2 = 0.30000000000000004`).
* **Decisão:** Armazenar todos os valores monetários no banco como inteiros representando centavos (ex: R$ 10,50 = `1050`) ou usando tipo de precisão fixa (`DECIMAL(12,2)`).
* **Consequência:** Precisão matemática exata em somas, balanços e cálculos agregados.

### [ADR-002] Stack do Backend e Método de Desenvolvimento
* **Data:** 2026-12-01
* **Decisão:** Python + FastAPI, SQLAlchemy 2.x + Alembic, SQLite no início (PostgreSQL no deploy), Pydantic v2, pytest + httpx, JWT + hash de senha.
* **Método:** O usuário digita todo o código do backend para aprender; o agente explica, mostra código de referência no chat e revisa, sem escrever nos arquivos do backend.
* **Consequência:** Desenvolvimento mais lento, mas com aprendizado ativo. Uma feature branch por etapa.
* **Status:** O método foi substituído pelo ADR-003; a stack segue valendo.

### [ADR-003] Agente autorizado a escrever código e documentação
* **Data:** 2026-12-07
* **Contexto:** Até a Etapa 4 (auth, contas e categorias) o usuário digitou o backend para aprender (ADR-002).
* **Decisão:** A partir de agora o agente pode criar e editar código (backend, testes, migrações) e toda a documentação do projeto. Mantêm-se Git Flow, Conventional Commits e testes para cada regra financeira.
* **Consequência:** Ritmo maior de entrega. O agente continua explicando decisões relevantes. O usuário autorizou o agente a rodar `git commit`, merge em `develop` e `git push` das branches de feature; o merge em `main` segue com o usuário.

### [ADR-004] Stack do Frontend
* **Data:** 2026-12-07
* **Decisão:** React 19 + TypeScript + Vite, React Router, TanStack Query (cache e atualização do dashboard após cada lançamento), Recharts (gráfico, carregado sob demanda), Vitest + Testing Library. CSS próprio com variáveis e tema claro/escuro, sem biblioteca de componentes.
* **Consequência:** poucas dependências e bundle pequeno (JS principal de ~100 kB comprimido). Em desenvolvimento o Vite faz proxy de `/api` para o backend; em produção é preciso `VITE_API_URL` no build e `CORS_ORIGINS` no backend.

### [ADR-005] Importação de extrato por CSV
* **Data:** 2026-12-07
* **Contexto:** O usuário concentra os gastos no cartão Nubank e quer lançar a partir do CSV exportado pelo app do banco. O CLAUDE.md proíbe integrações bancárias pesadas (Open Finance) no MVP.
* **Decisão:** Importação manual de arquivo, em dois passos (prévia e confirmação), sem nenhuma conexão com o banco. Formatos reconhecidos pelo cabeçalho: fatura do cartão Nubank, extrato da conta Nubank e CSV genérico. Valores lidos com `Decimal` para centavos. Deduplicação por `external_id` (identificador do banco ou hash de data+valor+descrição+ocorrência) com restrição única por conta. Pagamento de fatura e movimentos de investimento entram desmarcados para não contar em dobro. Categoria sugerida pelo histórico de descrições.
* **Consequência:** Lançamento em lote sem digitação e sem risco de duplicar ao reenviar. Validado contra uma fatura real do usuário (44 linhas conferidas centavo a centavo; o arquivo não foi versionado). Se o banco mudar o formato do CSV, o leitor precisa de ajuste.

### [ADR-006] Dívidas com pagamentos como transações
* **Data:** 2026-12-07
* **Decisão:** Tabela `debts` (total, já pago antes, início, prazo opcional). Cada pagamento é uma despesa com `transactions.debt_id`, em vez de uma tabela de pagamentos separada. Categoria "Dívidas" criada sob demanda. Parcela sugerida = teto(restante ÷ meses até o prazo), descontando o mês atual se a parcela dele já foi paga.
* **Consequência:** Uma única fonte de verdade: editar ou excluir o lançamento atualiza a dívida, e o pagamento aparece no saldo e nos relatórios. Sem cálculo de juros (o usuário ajusta o total).

---

### [ADR-010] Ocorrências dispensadas de recorrentes
* **Data:** 2026-12-08
* **Contexto:** Excluir um lançamento já gerado por uma regra recorrente fazia a geração automática recriá-lo ao abrir o app.
* **Decisão:** Tabela `skipped_occurrences` (regra, data, usuário; única por regra+data). Excluir um lançamento com `recurring_rule_id` (individual ou em lote) registra a dispensa; a geração e o "a vencer" ignoram essas datas. Excluir a regra apaga as dispensas dela.
* **Consequência:** A exclusão vale só para aquele mês; os próximos continuam sendo gerados. Não há tela para desfazer uma dispensa (recriar à mão o lançamento resolve). Mudar a data de um lançamento gerado ainda deixa a data original livre para ser regerada (caso não tratado).

---

### [ADR-009] Sem backup automatizado do banco
* **Data:** 2026-12-08
* **Contexto:** O backup nativo do Railway não existe no plano gratuito, e o app é de uso pessoal de um único usuário, sem intenção de pagar pela hospedagem.
* **Decisão:** Não configurar backup do banco. Alternativas avaliadas e descartadas por ora: `pg_dump` manual com TCP Proxy temporário, endpoint de backup no app, e apenas o CSV de extrato.
* **Consequência:** Risco aceito de perda de dados se o banco do Railway falhar ou for apagado. O CSV de extrato cobre só os lançamentos. Reavaliar se o uso crescer ou os dados passarem a ser críticos.

---

### [ADR-008] Cadastro de novas contas desativável
* **Data:** 2026-12-07
* **Decisão:** Variável `ALLOW_REGISTRATION` (padrão `true`). Com `false`, o backend recusa o cadastro com 403 (a regra é do servidor; a tela só esconde o link, e um erro na consulta de `/auth/config` mantém o comportamento antigo).
* **Consequência:** Um app pessoal publicado não vira cadastro aberto ao público. Para criar outra conta, é preciso religar a variável temporariamente.

---

### [ADR-007] Deploy em serviço único (frontend servido pela API)
* **Data:** 2026-12-07
* **Decisão:** Um `Dockerfile` multi-estágio na raiz constrói o frontend (Node) e o copia para a imagem Python. Com `STATIC_DIR` definido, `app/web.py` monta a API em `/api` e serve os estáticos com fallback para `index.html` (React Router). Alvo de hospedagem: Railway + PostgreSQL do próprio Railway.
* **Consequência:** Uma origem só: sem CORS, sem `VITE_API_URL`, um deploy. Sem `STATIC_DIR` (desenvolvimento e testes) nada muda. Healthcheck passou a `/api/health/ready`. Descartado: Vercel + Render + Supabase (mais peças e superfície exposta; o Supabase expõe o schema `public` por API própria, exigindo RLS).

---

## 4. Histórico de Sessões e Marcos Concluídos

### [2026-12-07] — Migração dos dados e bloqueio de cadastro
* `backend/app/copiar_banco.py` copia o SQLite local para o PostgreSQL (IDs preservados, transação única, exige destino vazio e mesma versão de migração, confere contagens e soma em centavos, reajusta as sequências). A cópia para o Railway funcionou. Para rodar do computador é preciso a `DATABASE_PUBLIC_URL` (proxy TCP do Postgres ligado); o endereço `.railway.internal` só resolve dentro do Railway. A URL traz a senha: nunca é impressa.
* ADR-008: `ALLOW_REGISTRATION=false` desliga `POST /auth/register` (403) e a tela esconde o cadastro (`GET /auth/config`, público). Padrão `true`, então dev e testes não mudam. Login segue funcionando.

### [2026-12-07] — Deploy no Railway
* ADR-007: serviço único (frontend servido pela API sob `/api`), `Dockerfile` na raiz, `app/web.py`. Publicado no Railway com PostgreSQL do próprio Railway; a migração inicial rodou no PostgreSQL real (resolve a pendência de testar o banco real). O `docker build` local continua sem teste (sem Docker no ambiente do agente), mas o build do Railway funcionou.
* Variáveis necessárias no serviço do app: `SECRET_KEY` (32+ caracteres), `DATABASE_URL` (`${{Postgres.DATABASE_URL}}`), `FORWARDED_ALLOW_IPS=*`.
* A mensagem de erro da `SECRET_KEY` passou a dizer o motivo (ausente, vazia, chave de dev, curta) e, quando ausente, lista os nomes de variáveis parecidas e o ambiente/serviço da hospedagem, sem nunca mostrar valores.

### [2026-12-07] — Recorrentes só na data do vencimento
* Bug apontado pelo usuário: a internet (todo dia 23, início em 23/12) já aparecia no Resumo no dia 07/12 e descontava do saldo total. A geração criava todas as ocorrências do mês, inclusive as futuras.
* Correção: a geração cria só ocorrências com data <= hoje. As futuras aparecem no Resumo em "A vencer" (`GET /recurring-rules/upcoming`), com o saldo previsto do mês, sem entrar no saldo. "Hoje" virou dependência (`get_today`) para os testes fixarem a data.
* Achado no teste: o StrictMode chama a geração duas vezes; a segunda batia na restrição única e virava erro 500, e a primeira (bem-sucedida) não atualizava a tela. Agora o conflito é tratado (desfaz, recalcula, tenta de novo) e o frontend sempre atualiza quando algo é criado. O mesmo valia para o app aberto em duas abas.
* Banco do usuário: removido o lançamento antecipado de 23/12 (cópia de segurança feita antes). Ele entra sozinho no dia 23.

### [2026-12-07] — Edição de recorrentes
* Pedido do usuário: editar nome e categoria de uma recorrente e padronizar os botões com os de Lançamentos.
* `PUT /recurring-rules/{id}?apply_to_existing=true` aplica descrição, categoria e conta também aos lançamentos já gerados pela regra. Valor e data do histórico nunca mudam (um reajuste não reescreve o passado). Trocar o tipo (despesa/receita) é recusado com 422.
* Tela: botão "Editar" abre diálogo com o formulário preenchido; a opção de atualizar os já gerados vem marcada. Botões Editar/Pausar/Excluir no mesmo estilo de Lançamentos; no celular descem para baixo do texto. Cabeçalhos com mês e botões não quebram mais o texto.

### [2026-12-07] — Ações em lote nos lançamentos
* Pedido do usuário: apagar de uma vez (ex.: uma importação de teste) e corrigir os botões Editar/Excluir cortados.
* Backend: `POST /transactions/bulk-delete` e `PATCH /transactions/bulk` (categoria e/ou conta). Tudo ou nada: se algum ID não for do usuário, responde 404 e não altera nada. Categoria precisa ser do mesmo tipo de todos os selecionados; mover lançamentos importados para uma conta que já tem a mesma linha responde 409.
* Frontend: caixa de seleção por linha, "selecionar todos do mês" (com estado parcial) e barra de ações com contagem e total. Com despesas e receitas misturadas, a troca de categoria fica bloqueada.
* Causa dos botões cortados: a classe `.actions` (display: inline-flex) estava na própria `<td>`, que deixava de se comportar como célula; somado à descrição sem quebra de linha, Valor e ações saíam da área visível. Agora os botões ficam num `div` interno e a descrição quebra linha.
* Decisão do usuário (2026-12-07): manter as despesas na data da compra (não na data de vencimento da fatura).

### [2026-12-07] — Importação de CSV e dívidas
* Importação (ADR-005): `POST /imports/preview` e `/imports/commit`, tela "Importar extrato" com prévia editável. A fatura real do usuário revelou que o Nubank usa vírgula decimal e aspas (`"1.234,56"`, pagamento como `"- 2.000,00"`), diferente do suposto inicialmente; o leitor já tratava, e o formato real virou teste.
* Dívidas (ADR-006): CRUD, pagamentos, progresso e parcela sugerida; tela "Dívidas" com resumo, barra de progresso e histórico de pagamentos.
* Verificado no navegador: prévia, troca de categoria por linha, reenvio do mesmo arquivo sem duplicar; cadastro de dívida, pagamento (sugestão conferida à mão), exclusão do pagamento revertendo o progresso. Achados e corrigidos: parcela sugerida caía depois de pagar o mês atual; estorno caía em "Salário" (criada a categoria padrão "Outras receitas"); coluna de valor cortada na prévia; menu com 5 itens escondia "Cadastros" no celular.

### [2026-12-07] — Recorrentes e evolução mensal
* Backend: `GET /reports/monthly-history?months=&year=&month=` (1 a 24 meses, inclui meses vazios). Soma por dia no banco e agrupa em Python, para não depender de funções de data diferentes entre SQLite e PostgreSQL. 68 testes.
* Frontend: tela de Recorrentes (criar, pausar/retomar, excluir, "Lançar mês") e gráfico de barras receitas × despesas dos últimos 6 meses. As recorrentes do mês atual são geradas automaticamente ao abrir o app (idempotente).
* Verificado no navegador: valores conferidos à mão (saldo R$ 16.903,45), geração não duplica, pausar/retomar, exclusão com confirmação. No celular (375 px) foram achados e corrigidos três estouros de largura: menu com 4 itens, tabela `sr-only` e o `sr-only` do cabeçalho do extrato escapando do `overflow` (faltava `position: relative`).

### [2026-12-07] — Frontend
* `main` sincronizada com a `develop` no GitHub (backend do MVP). CLAUDE.md passou a chamar a branch de produção de `main`.
* Frontend criado em `frontend/` (ADR-004). Telas: login/cadastro, resumo (saldo, mês, gráfico de despesas por categoria, contas), lançamentos (edição, exclusão, CSV) e cadastros (contas, categorias). Lançamento rápido com valor "estilo caixa eletrônico", lembrando conta e categoria.
* Verificado no navegador contra o backend real (banco descartável): cadastro, login, saldo e resumo conferindo ao centavo, edição, CSV com BOM, sessão inválida volta ao login, senha errada mostra erro, celular sem rolagem horizontal. 21 testes do frontend e 64 do backend passando.

### [2026-12-07] — Hardening e preparação de deploy
* Etapa 9 (parte técnica) concluída: configuração por variáveis de ambiente (`ENVIRONMENT`, `SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS`); em produção a aplicação recusa subir com chave fraca. CORS restrito, `/docs` desligado em produção, `/health/ready`, limite de tentativas de login (429, em memória), `Dockerfile`, `docker-compose.yml` com PostgreSQL e `.env.example`. Documentação em `backend/README.md`. 64 testes passando.
* Corrigido antes do deploy: as migrações criariam o tipo enum `transactiontype` três vezes no PostgreSQL (erro "type already exists"). Passou-se a `native_enum=False` (coluna VARCHAR, igual ao SQLite). SQL gerado para PostgreSQL conferido offline.
* **Não verificado neste ambiente:** não havia Docker nem PostgreSQL (verificado depois, no deploy do Railway). `pytest` e `httpx2` foram movidos para o grupo de desenvolvimento.

### [2026-12-07] — Exportação CSV
* Etapa 8 concluída: `GET /export/transactions.csv?start=&end=`. Formato pt-BR para Excel: separador `;`, vírgula decimal, datas `dd/mm/aaaa`, UTF-8 com BOM, valor com sinal (despesa negativa) calculado só com inteiros. Células de texto iniciadas por `=`, `+`, `-` ou `@` recebem um `'` na frente (proteção contra injeção de fórmula em planilhas). As linhas são lidas antes de iniciar o streaming, porque a sessão do banco fecha ao fim da rota. 51 testes passando.

### [2026-12-07] — Despesas recorrentes
* Etapa 7 concluída: CRUD de `/recurring-rules` e `POST /recurring-rules/generate?year=&month=`. A transação gerada guarda `recurring_rule_id`, e a restrição única (`recurring_rule_id`, `date`) garante a idempotência. Dia 31 em mês curto cai no último dia; respeita `start_date`, `end_date` e `active`. Excluir a regra mantém as transações já geradas. Conta ou categoria com regra não pode ser excluída (409).
* Alembic passou a usar `render_as_batch=True` por causa do SQLite. Migração `1f346ffe2997` testada (upgrade, downgrade, upgrade e `alembic check` sem diferenças). 43 testes passando.

### [2026-12-07] — Transações e agregadores
* Etapa 5 concluída: CRUD de transações (valor inteiro positivo, conta e categoria do próprio usuário, tipo coerente, filtro por período) e bloqueio de exclusão de conta/categoria com transações (409).
* Etapa 6 concluída: `GET /reports/balance` (saldo por conta e total), `/reports/monthly-summary` (receitas, despesas e saldo do mês) e `/reports/expenses-by-category`. Somas feitas no banco com `SUM` sobre inteiros em centavos, sempre filtradas por `user_id`. 32 testes passando.

### [2026-12-07] — Categorias e mudança de método
* Concluído o CRUD de categorias com categorias padrão no cadastro (17 testes passando). Iniciada a Etapa 5 (transações). Agente autorizado a escrever código (ADR-003).

### [2026-12-02] — Base do Backend
* Concluídos: setup, modelos e migração inicial, autenticação (cadastro, login JWT, `/auth/me`) e CRUD de contas com testes de isolamento (14 testes passando).

### [2026-09-03] — Definição de Governança
* Estruturados os arquivos base, regras de Git Flow e mapeamento de escopo do MVP.

---

## 5. Problemas Conhecidos e Aprendizados
* Enum nativo do PostgreSQL compartilhado entre tabelas quebra a migração inicial; usar `native_enum=False` mantém SQLite e PostgreSQL iguais.
* O SQLite não altera restrições com `ALTER TABLE`; o Alembic precisa de `render_as_batch=True`.
* Limite de login em memória não é global entre réplicas; revisar se o deploy tiver mais de uma instância.
* `.sr-only` (position: absolute) dentro de um contêiner com `overflow` só é cortado se o contêiner tiver `position`; tabelas ignoram `width: 1px`. Ambos alargavam a página no celular.
* Itens de grid têm `min-width: auto`: uma tabela larga estica o card inteiro; usar `min-width: 0` nos filhos.
* Nunca aplicar `display: flex` numa `<td>`: ela deixa de ser célula. Alinhar o conteúdo com um `div` interno.
* Railway: variáveis do painel só valem depois de **Apply changes/Deploy**; criadas no serviço errado, em outro ambiente ou como variável compartilhada não vinculada, o app não as recebe (o contêiner subiu com 39 variáveis, só as da imagem). Um 502 com o contêiner em loop de reinício é sintoma disso, não de porta errada.
