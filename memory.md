# Memória do Projeto — Gestão Financeira Pessoal

Este documento é incremental e serve como diário de bordo para registrar o progresso, decisões arquiteturais (ADRs), marcos concluídos e próximos passos.

---

## 1. Status Geral do Projeto
* **Fase Atual:** Fase 3 — Gestão Financeira Pessoal (2º Produto Funcional)
* **Estado:** Desenvolvimento do backend (agregadores do dashboard concluídos)
* **Última Atualização:** 2026-12-07

---

## 2. Backlog de Tarefas

### A Fazer (Sprint Atual / Próximos Passos)
- [ ] Definição da stack do frontend (backend já definido no ADR-002; Frontend com biblioteca de gráficos, Backend, Banco de dados)
- [ ] Modelagem do banco de dados (tabelas `users`, `accounts`, `categories`, `transactions`, `recurring_rules`)
- [ ] Implementação de autenticação segura e isolamento de tenant por `user_id`
- [ ] Criação dos endpoints CRUD de transações, contas e categorias
- [ ] Implementação de agregadores de balanço mensal e saldo acumulado
- [ ] Criação do componente de lançamento rápido de transações (Fast-Input UX)
- [ ] Construção do dashboard com gráficos de despesas por categoria e evolução mensal
- [ ] Módulo de exportação de extrato para CSV
- [ ] Testes unitários para regras financeiras e cálculos de saldo
- [ ] Deploy da aplicação em ambiente de produção

### Em Andamento
- [ ] Estruturação inicial da documentação e padrões de projeto

### Concluído
- [x] Criação da estratégia e documentação base (`AGENT.md`, `context.md`, `memory.md`)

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
* **Consequência:** Ritmo maior de entrega. O agente continua explicando decisões relevantes, e `git commit`, `git push` e merges seguem com o usuário, salvo pedido explícito.

---

## 4. Histórico de Sessões e Marcos Concluídos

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
*(Preencher conforme o desenvolvimento avançar)*
