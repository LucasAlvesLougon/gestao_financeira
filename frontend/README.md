# Frontend — Gestão Financeira Pessoal

Aplicação web (React 19 + TypeScript + Vite) que consome a API do `backend/`.

## Telas
- **Resumo:** lançamento rápido, saldo total, receitas/despesas/saldo do mês, gráfico de despesas por categoria e saldo por conta.
- **Lançamentos:** extrato do mês com edição, exclusão e exportação em CSV.
- **Cadastros:** contas e categorias.
- **Entrar / Criar conta.**

## Lançamento rápido
O campo de valor funciona como o de um caixa eletrônico: digitar `1050` resulta em `10,50`
(sem vírgula). O formulário lembra a última conta e categoria de cada tipo, então lançar uma
despesa repetida é **valor + Enter**. Depois de lançar, o foco volta para o campo de valor.

## Rodando localmente
Com o backend rodando em `127.0.0.1:8000` (veja `backend/README.md`):

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

O Vite repassa `/api/*` para o backend (`vite.config.ts`), então não há chamadas entre origens e
o CORS não é necessário em desenvolvimento.

| Comando | O que faz |
|---|---|
| `npm run dev` | servidor de desenvolvimento |
| `npm test` | testes (Vitest + Testing Library) |
| `npm run lint` | análise estática (oxlint) |
| `npm run build` | checa os tipos e gera `dist/` |

## Configuração
| Variável | Padrão | Descrição |
|---|---|---|
| `VITE_API_URL` | `/api` | Endereço público da API em produção, sem barra final (ex.: `https://api.exemplo.com`) |

Em produção o frontend e a API ficam em origens diferentes. Defina `VITE_API_URL` **no build** e
inclua o endereço do frontend em `CORS_ORIGINS` no backend.

## Decisões de projeto
- **Dinheiro:** sempre inteiros em centavos (ADR-001). `src/lib/money.ts` formata e lê valores
  com aritmética inteira, sem dividir por 100 em ponto flutuante.
- **Datas:** texto `AAAA-MM-DD`, nunca `new Date("AAAA-MM-DD")` nem `toISOString()`, que
  interpretam em UTC e erram o dia no fuso do Brasil (`src/lib/dates.ts`).
- **Dados do servidor:** TanStack Query. Cada lançamento invalida saldo, resumo, gráfico e
  extrato de uma vez.
- **Sessão:** o token JWT fica no `localStorage`. É simples, mas um script injetado (XSS)
  conseguiria lê-lo; por isso o app não usa `innerHTML` e o token expira em 60 minutos. Ao sair
  ou ao receber `401`, o cache de dados é descartado.
- **Gráfico:** Recharts, carregado sob demanda (é o maior pacote). A legenda em texto traz os
  mesmos dados do gráfico, para leitores de tela.
- **Tema:** claro/escuro automático pelo sistema; layout responsivo.

## Limitações conhecidas
- Despesas recorrentes ainda não têm tela (a API existe: `/recurring-rules`).
- Renomear conta usa `window.prompt`; excluir usa `window.confirm`.
- Não há renovação de token: ao expirar, o usuário volta para a tela de login.
