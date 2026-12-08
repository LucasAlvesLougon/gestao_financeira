# Gestão Financeira Pessoal

Aplicação web para controlar receitas, despesas, contas e dívidas, pensada para **lançar um gasto em segundos** e entender a saúde financeira do mês em **um único olhar**.

> Muita gente abandona planilhas e apps financeiros porque registrar é burocrático e demorado. Este projeto ataca exatamente isso: lançamento rápido, dados precisos ao centavo e um painel que responde quanto entrou, quanto saiu, qual o saldo e onde o dinheiro está indo.

---

## Característica principal

**Lançamento ultrarrápido com precisão ao centavo.**

- **Fast-input (meta: < 5 s por lançamento):** o campo de valor funciona como o de um caixa eletrônico (digitar `1050` vira `10,50`). O formulário lembra a última conta e categoria de cada tipo, então repetir uma despesa é **valor + Enter**, e o foco volta ao campo de valor.
- **Zero perda de centavos:** todo valor monetário é guardado como **inteiro em centavos** (R$ 10,50 = `1050`). Nada de `float` em lugar nenhum: nem no banco, nem na API, nem no frontend. As somas são feitas no banco com `SUM` sobre inteiros.
- **Privacidade por isolamento:** toda consulta filtra por `user_id`; o recurso de outro usuário responde `404`.

---

## Funcionalidades

| Área | O que faz |
|---|---|
| **Autenticação** | Cadastro, login com JWT, senhas com hash argon2, limite de tentativas de login |
| **Contas / carteiras** | Várias contas (corrente, carteira, cartão), com saldo inicial |
| **Categorias** | Conjunto padrão criado no cadastro + categorias personalizadas |
| **Transações** | CRUD de receitas e despesas, filtros por período, edição/exclusão/troca de categoria/mudança de conta **em lote** |
| **Dashboard** | Saldo total, receitas × despesas × saldo do mês, evolução dos últimos 6 meses, despesas por categoria, saldo por conta |
| **Recorrentes** | Aluguel, assinaturas, salário… lançados automaticamente na data do vencimento; cartão **"A vencer"** com saldo previsto do mês |
| **Importação de CSV** | Fatura e extrato Nubank + CSV genérico, com prévia, categoria sugerida pelo histórico e **deduplicação** (reenviar o arquivo não duplica) |
| **Dívidas** | Valor total, quanto já foi pago, prazo, progresso e parcela mensal sugerida; cada pagamento vira uma despesa no extrato |
| **Exportação** | Extrato em CSV no formato pt-BR para Excel (`;`, vírgula decimal, UTF-8 com BOM, proteção contra injeção de fórmula) |
| **Interface** | Responsiva (testada em 375 px), tema claro/escuro automático, gráficos com alternativa em texto para leitores de tela |

**Fora do escopo (por decisão):** Open Finance / integração bancária direta, investimentos e cotações, contabilidade PJ, contas compartilhadas e app mobile nativo.

---

## Stack tecnológica

### Backend (`backend/`)

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.12+ |
| Framework web | FastAPI |
| Servidor ASGI | Uvicorn |
| ORM | SQLAlchemy 2.x |
| Migrações | Alembic (`render_as_batch` por causa do SQLite) |
| Validação | Pydantic v2 |
| Banco de dados | SQLite (desenvolvimento) · PostgreSQL 16 (produção) |
| Driver PostgreSQL | psycopg 3 |
| Autenticação | JWT (PyJWT) + hash de senha argon2 (pwdlib) |
| Upload de arquivos | python-multipart |
| Validação de e-mail | email-validator |
| Testes | pytest + httpx |
| Gerenciador de pacotes | uv |

### Frontend (`frontend/`)

| Camada | Tecnologia |
|---|---|
| UI | React 19 |
| Linguagem | TypeScript |
| Build / dev server | Vite |
| Roteamento | React Router |
| Dados do servidor | TanStack Query |
| Gráficos | Recharts (carregado sob demanda) |
| Testes | Vitest + Testing Library (jsdom) |
| Lint | oxlint |
| Gerenciador de pacotes | npm |

### Infraestrutura

| Item | Tecnologia |
|---|---|
| Contêineres | Docker multi-estágio (`Dockerfile` na raiz: build Node + API Python) e Docker Compose (app + PostgreSQL) |
| Hospedagem | Serviço único (alvo: Railway com PostgreSQL gerenciado) |
| Versionamento | Git Flow simplificado (`main`, `develop`, `feature/*`, `hotfix/*`) e Conventional Commits |

---

## Estrutura do repositório

```text
gestao_financeira/
├── backend/                # API FastAPI
│   ├── app/
│   │   ├── models/         # Modelos SQLAlchemy
│   │   ├── schemas/        # Schemas Pydantic
│   │   ├── routers/        # Endpoints (auth, accounts, transactions, reports...)
│   │   ├── services/       # Regras de negócio (relatórios, importação, recorrentes, dívidas)
│   │   ├── config.py       # Configuração por variáveis de ambiente
│   │   ├── security.py     # Hash de senha e JWT
│   │   └── ratelimit.py    # Limite de tentativas de login
│   ├── migrations/         # Migrações Alembic
│   ├── tests/              # Testes (isolamento entre usuários, cálculos, importação...)
│   └── README.md           # Detalhes da API, endpoints e segurança
├── frontend/               # SPA React
│   ├── src/
│   │   ├── pages/          # Resumo, Lançamentos, Importar, Dívidas, Recorrentes, Cadastros
│   │   ├── components/     # Formulário rápido, gráficos, ações em lote...
│   │   └── lib/            # money.ts (centavos), dates.ts, api.ts, queries.ts
│   └── README.md           # Detalhes do frontend
├── Dockerfile              # Imagem única: frontend + API
├── docker-compose.yml      # App + PostgreSQL
├── .env.example            # Variáveis de ambiente para o deploy
├── iniciar.sh              # Sobe backend + frontend localmente
├── CLAUDE.md               # Diretrizes de engenharia e Git Flow
├── context.md              # Escopo do MVP e modelo de domínio
└── memory.md               # Diário de bordo e decisões técnicas (ADRs)
```

---

## Como rodar localmente

**Pré-requisitos:** [uv](https://docs.astral.sh/uv/) e Node.js com npm.

### Tudo de uma vez

```bash
./iniciar.sh
```

Aplica as migrações, instala as dependências e sobe o backend em `http://localhost:8000` e o frontend em `http://localhost:5173`. `Ctrl+C` encerra os dois. As portas podem ser trocadas com `BACKEND_PORT` e `FRONTEND_PORT`.

### Separadamente

```bash
# Backend (dentro de backend/)
uv sync
uv run alembic upgrade head          # cria o banco SQLite (financeiro.db)
uv run uvicorn app.main:app --reload # http://127.0.0.1:8000/docs
```

```bash
# Frontend (dentro de frontend/)
npm install
npm run dev                          # http://localhost:5173
```

Em desenvolvimento o Vite repassa `/api/*` para o backend, então não há chamadas entre origens.

### Testes e qualidade

```bash
cd backend && uv run pytest          # testes do backend
cd frontend && npm test              # testes do frontend
cd frontend && npm run lint          # análise estática
cd frontend && npm run build         # checa tipos e gera dist/
```

---

## Configuração

Variáveis de ambiente do backend:

| Variável | Padrão | Descrição |
|---|---|---|
| `ENVIRONMENT` | `development` | Com `production`: exige `SECRET_KEY` forte, esconde `/docs` e zera o CORS padrão |
| `SECRET_KEY` | chave de dev | Assina os tokens JWT. Em produção: aleatória, mínimo 32 caracteres |
| `DATABASE_URL` | `sqlite:///./financeiro.db` | Aceita `postgres://` e `postgresql://` (o driver é ajustado sozinho) |
| `CORS_ORIGINS` | localhost (dev) / vazio (prod) | Origens do frontend, separadas por vírgula |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validade do token |
| `ALLOW_REGISTRATION` | `true` | Com `false`, novas contas não podem ser criadas (recomendado em uso pessoal) |
| `LOGIN_MAX_ATTEMPTS` | `5` | Falhas de login permitidas por IP + e-mail na janela |
| `LOGIN_WINDOW_SECONDS` | `900` | Janela do limite de login (15 min) |

Frontend: `VITE_API_URL` (padrão `/api`) só precisa ser definido se o frontend ficar numa origem separada da API. No serviço único, `STATIC_DIR` (definido na imagem) indica onde está o build do frontend.

---

## Deploy

O deploy é um **serviço único**: a imagem do `Dockerfile` (na raiz) constrói o frontend e o serve junto com a API. O navegador fala com uma origem só (a API fica em `/api`), então **não há CORS nem `VITE_API_URL`**.

### Railway

1. Crie um projeto a partir do repositório do GitHub; o Railway detecta o `Dockerfile` da raiz.
2. Adicione o plugin **PostgreSQL** ao projeto.
3. No serviço do app, defina as variáveis:
   - `SECRET_KEY`: `python -c "import secrets; print(secrets.token_hex(32))"`
   - `DATABASE_URL`: referência ao banco, `${{Postgres.DATABASE_URL}}`
   - `ALLOW_REGISTRATION`: `false` depois de criar sua conta (ou migrar seus dados), para ninguém mais se cadastrar
   - `FORWARDED_ALLOW_IPS`: `*` (o contêiner só é alcançável pelo proxy do Railway; sem isso o limite de login enxerga o IP do proxy)
4. Em *Settings → Networking*, gere o domínio público (HTTPS já vem pronto). Healthcheck: `/api/health/ready`.

O Railway fornece `PORT`; as migrações rodam ao iniciar. Use 1 réplica (o limite de login é em memória).

### Docker Compose (qualquer servidor)

```bash
cp .env.example .env
# preencha SECRET_KEY e POSTGRES_PASSWORD
docker compose up --build -d
```

Publica o app em `127.0.0.1:8000`; para acesso público, ponha um proxy com **HTTPS** na frente. Detalhes e limitações em [`backend/README.md`](backend/README.md).

---

## Segurança

- Senhas com hash **argon2**; tokens **JWT** com expiração.
- **Isolamento por usuário** em todas as consultas, com testes dedicados.
- Limite de tentativas de login (`429` com `Retry-After`).
- CORS restrito às origens declaradas; `/docs` desligado em produção; a aplicação recusa subir em produção com chave fraca.
- Contêiner sem privilégios de root; segredos apenas por variável de ambiente.
- Exportação CSV protegida contra injeção de fórmula.

---

## Decisões de projeto

- **Dinheiro em centavos inteiros:** evita imprecisão de ponto flutuante (`0.1 + 0.2 ≠ 0.3`). O frontend lê e formata valores só com aritmética inteira (`src/lib/money.ts`).
- **Datas como texto `AAAA-MM-DD`:** evita o erro de fuso (UTC) de `new Date("AAAA-MM-DD")` no Brasil.
- **Enum como `VARCHAR` (`native_enum=False`):** mantém SQLite e PostgreSQL idênticos e evita o erro de tipo duplicado nas migrações.
- **Dívida como despesa:** cada pagamento é uma transação ligada à dívida, então saldo, relatórios e progresso nunca divergem.
- **Recorrentes idempotentes:** restrição única (`recurring_rule_id`, `date`) impede duplicar lançamentos.
- **Importação sem integração bancária:** upload manual de CSV em duas etapas (prévia e confirmação).

O histórico completo está em [`memory.md`](memory.md).

---

## Status

MVP funcional com importação de CSV e controle de dívidas. Pendências:

- [ ] Testar Docker e PostgreSQL reais (só SQLite foi exercitado até agora)
- [ ] Publicar o serviço com URL pública (Railway)

---

## Documentação complementar

- [`backend/README.md`](backend/README.md): endpoints, importação, dívidas, segurança
- [`frontend/README.md`](frontend/README.md): telas, decisões de UI, limitações
- [`context.md`](context.md): escopo do MVP e modelo de domínio
- [`memory.md`](memory.md): decisões técnicas e histórico
- [`CLAUDE.md`](CLAUDE.md): diretrizes de engenharia e Git Flow
