# Contexto do Projeto — Gestão Financeira Pessoal

---

## 1. Visão Geral e Propósito
O **Gestão Financeira Pessoal** é uma aplicação web focada em gerar consciência financeira rápida e prática para o usuário. Seu objetivo é simplificar ao máximo o registro de receitas e despesas e apresentar resumos visuais claros sobre onde o dinheiro está sendo gasto.

---

## 2. Público-Alvo e Problema
* **Problema:** Muitas pessoas abandonam planilhas e aplicativos financeiros porque o processo de registro é burocrático e demorado, ou porque os dados são confusos.
* **Solução:** Uma ferramenta ágil que permite lançar transações em segundos e entender a saúde financeira mensal em um único dashboard intuitivo.

---

## 3. Escopo do MVP

### O que INCLUI no MVP:
* **Autenticação:** Cadastro, login seguro e isolamento de contas por usuário.
* **Transações:** Cadastro, edição, listagem e exclusão de receitas e despesas.
* **Categorias:** Gestão de categorias personalizadas ou predefinidas (ex: Alimentação, Moradia, Transporte, Lazer).
* **Contas / Carteiras:** Criação de múltiplas contas (ex: Conta Corrente, Carteira Física, Cartão de Crédito).
* **Dashboard Visual:**
  * Saldo total acumulado.
  * Resumo do mês (Total Receitas vs. Total Despesas vs. Saldo do Mês).
  * Gráfico interativo de distribuição de despesas por categoria.
* **Filtros Temporais:** Filtro por mês/ano e períodos customizados.
* **Despesas Recorrentes Simples:** Marcação de gastos que se repetem mensalmente (ex: aluguel, assinaturas).
* **Exportação:** Exportação do extrato financeiro para CSV.
* **Deploy:** Aplicação publicada e funcional com URL pública.

### O que NÃO INCLUI no MVP:
* Integração direta com bancos / Open Finance automático.
* Módulo de investimentos e cotação de ações/criptomoedas.
* Emissão de notas fiscais ou controle contábil para empresas (PJ).
* Recomendações e algoritmos de assessoria automatizada de investimentos.
* Compartilhamento familiar de contas (multi-tenancy colaborativo).
* Aplicativo mobile nativo (será web app responsivo).

---

## 4. Entidades Principais do Domínio

```text
┌──────────────┐       1:N       ┌────────────────────────┐
│   Usuario    │ ─────────────── │     Conta / Carteira   │
│ (id, email)  │                 │  (id, nome, saldo_ini) │
└──────┬───────┘                 └───────────┬────────────┘
       │                                     │ 1:N
       │ 1:N                                 │
       ▼                                     ▼
┌──────────────┐       1:N       ┌────────────────────────┐
│  Categoria   │ ─────────────── │       Transacao        │
│ (id, nome,   │                 │ (id, valor_centavos,   │
│  tipo, cor)  │                 │  data, tipo, conta_id) │
└──────────────┘                 └────────────────────────┘
```

---

## 5. Roteiro do Estudo de Caso (Para o Portfólio)
Ao finalizar este projeto, as seguintes perguntas serão respondidas no estudo de caso:
1. Como foi pensada a experiência do usuário (UX) para permitir registros rápidos de despesas?
2. Como os dados monetários foram modelados para evitar imprecisão de cálculos?
3. Como os gráficos e resumos foram estruturados para garantir carregamento instantâneo?
4. Quais medidas de segurança e isolamento de dados pessoais foram adotadas?
5. Quais métricas de uso e lições de usabilidade foram aprendidas durante o desenvolvimento?
