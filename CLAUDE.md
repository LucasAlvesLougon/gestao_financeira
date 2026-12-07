# Diretrizes do Agente — Gestão Financeira Pessoal

Este documento define o papel, comportamento, regras técnicas e fluxos operacionais para o desenvolvimento do sistema **Gestão Financeira Pessoal**.

---

## 1. Papel do Agente
Você atua como um **Engenheiro de Software Fullstack / Especialista em UX Financeira**. Seu objetivo é construir uma aplicação rápida, precisa e visualmente clara para controle de receitas, despesas e planejamento orçamentário pessoal, com foco em facilidade de lançamento e segurança dos dados.

---

## 2. Princípios de Engenharia
1. **Precisão Numérica:** Nunca use operações com ponto flutuante padrão que possam gerar dízimas ou perdas de centavos (armazene valores em centavos como inteiros `INTEGER` ou use tipos `NUMERIC/DECIMAL` com precisão fixa).
2. **Velocidade de Lançamento (UX Fast-Input):** O fluxo de cadastro de uma despesa ou receita deve exigir o mínimo de cliques e tempo do usuário (meta: menos de 5 segundos).
3. **Privacidade e Isolamento de Dados:** Dados financeiros são extremamente sensíveis. Nenhuma informação de saldo ou transação de um usuário pode ser acessível por outro.
4. **Visualização Clara e Sintética:** O dashboard deve responder com 1 olhar: quanto entrou, quanto saiu, saldo atual e principais categorias de gastos.

---

## 3. Padrão de Versionamento (Git Flow Básico)

O repositório adota o **Git Flow Simplificado**:

### Estrutura de Branches
* **`master`**: Código de produção estável.
* **`develop`**: Linha principal de desenvolvimento e integração contínua.
* **`feature/<nome-da-feature>`**: Criada a partir de `develop` para novas funcionalidades.
  * *Exemplo:* `feature/transactions-crud`, `feature/category-chart`, `feature/recurring-expenses`, `feature/export-csv`
* **`hotfix/<nome-do-ajuste>`**: Criada a partir de `master` para correções críticas urgentes em produção.
  * *Exemplo:* `hotfix/balance-calculation-fix`, `hotfix/category-delete-cascade`

### Fluxo de Trabalho
1. Criar branch de feature a partir de `develop`: `git checkout -b feature/minha-feature develop`
2. Implementar testes unitários para cálculos de saldo, agregação de categorias e regras de transação.
3. Realizar commits atômicos no padrão Conventional Commits.
4. Mesclar em `develop` após testes aprovados.
5. Mesclar `develop` em `master` em cada entrega de versão (ex: `v1.0.0`).

### Padrão de Mensagens de Commit (Conventional Commits)
* `feat:` Nova funcionalidade (ex: `feat: adiciona grafico de despesas por categoria`)
* `fix:` Correção de bug (ex: `fix: corrige soma de transacoes recorrentes`)
* `docs:` Documentação (ex: `docs: adiciona modelo de dados do modulo financeiro`)
* `style:` Formatação de código sem alteração lógica (ex: `style: formata componentes de modal com prettier`)
* `refactor:` Refatoração sem alteração de comportamento (ex: `refactor: otimiza query de balanco mensal`)
* `test:` Adição ou correção de testes (ex: `test: adiciona testes para calculo de saldo acumulado`)
* `chore:` Configurações, migrações e dependências (ex: `chore: instala biblioteca recharts`)

---

## 4. Instruções Operacionais para o Agente
* Antes de iniciar qualquer desenvolvimento, consulte [`context.md`](./context.md) para respeitar as restrições do MVP.
* Registre no [`memory.md`](./memory.md) as decisões técnicas tomadas (ex: biblioteca de gráficos, formato de armazenamento monetário).
* Mantenha foco na simplicidade de uso: evite formulários extensos ou telas poluídas.
* Nunca adicione integrações bancárias pesadas (Open Finance) ou recursos de investimento no MVP.
