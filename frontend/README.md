# Frontend — Gestão Financeira Pessoal

Aplicação web (React 19 + TypeScript + Vite) que consome a API do `backend/`.

## Telas
- **Resumo:** lançamento rápido, saldo total, receitas/despesas/saldo do mês, recorrentes a vencer, evolução dos últimos 6 meses, despesas por categoria e saldo por conta.
- **Lançamentos:** extrato do mês com edição, exclusão, exportação e **importação** de CSV. Dá para
  marcar vários (ou todos do mês) e, de uma vez, trocar a categoria, mover de conta ou excluir.
- **Importar extrato:** envia o CSV do banco (fatura ou extrato Nubank, ou genérico), revisa a
  prévia (marcar/desmarcar linhas, trocar categorias) e lança só o que foi escolhido. Reenviar o
  mesmo arquivo não duplica.
- **Dívidas:** valor total, quanto já foi pago, prazo para quitar, barra de progresso e parcela
  mensal sugerida. Registrar um pagamento cria a despesa no extrato.
- **Recorrentes:** aluguel, assinaturas, salário… Criar, pausar/retomar, excluir e lançar um mês específico.
- **Cadastros:** contas e categorias.
- **Entrar / Criar conta.**

## Lançamento rápido
O campo de valor funciona como o de um caixa eletrônico: digitar `1050` resulta em `10,50`
(sem vírgula). O formulário lembra a última conta e categoria de cada tipo, então lançar uma
despesa repetida é **valor + Enter**. Depois de lançar, o foco volta para o campo de valor.

## Recorrentes
Ao abrir o app logado, as recorrentes do mês atual **que já venceram** são lançadas
automaticamente. Uma cobrança futura (ex.: internet no dia 23, hoje sendo dia 7) só vira lançamento
quando a data chega; até lá aparece no Resumo, no cartão **"A vencer"**, com o saldo previsto do mês,
sem entrar no saldo.
Uma recorrente pode ser editada (o tipo despesa/receita é fixo). Por padrão, a nova descrição,
categoria e conta também são aplicadas aos lançamentos que ela já gerou; valores e datas antigos
nunca mudam, para um reajuste não reescrever o que já foi pago. Ao criar uma
regra, o lançamento do mês atual já entra. Para meses anteriores, use "Lançar mês" na tela de
Recorrentes. O backend é idempotente: repetir nunca duplica.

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

Para rodar uma segunda cópia apontando para outro backend (ex.: testes), use
`API_PROXY_TARGET=http://127.0.0.1:8001 npx vite --port 5174 --bypass-lock`.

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
- **Gráficos:** Recharts, carregado sob demanda (é o maior pacote). Cada gráfico tem uma versão
  em texto (legenda ou tabela oculta) com os mesmos dados, para leitores de tela.
- **Tema:** claro/escuro automático pelo sistema; layout responsivo, verificado em 375 px de
  largura sem rolagem horizontal da página (o extrato rola dentro da própria caixa).

## Limitações conhecidas
- Renomear conta usa `window.prompt`; excluir usa `window.confirm`.
- Não há renovação de token: ao expirar, o usuário volta para a tela de login.
- A geração automática acontece ao abrir o app; quem não abrir o app num mês terá aquele mês
  lançado quando usar "Lançar mês".
