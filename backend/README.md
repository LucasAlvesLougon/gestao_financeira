# Backend — Gestão Financeira Pessoal

API em FastAPI para controle de receitas, despesas e contas. Valores monetários
são sempre **inteiros em centavos** (ADR-001) e todo dado é isolado por usuário.

## Rodando localmente

Dentro de `backend/`:

```bash
uv sync
uv run alembic upgrade head      # cria o banco SQLite (financeiro.db)
uv run uvicorn app.main:app --reload
```

- Documentação interativa: <http://127.0.0.1:8000/docs> (só em desenvolvimento)
- Testes: `uv run pytest`
- Nova migração: `uv run alembic revision --autogenerate -m "descricao"`

## Endpoints

| Área | Rotas |
|---|---|
| Autenticação | `POST /auth/register` (bloqueável por `ALLOW_REGISTRATION`), `POST /auth/login`, `GET /auth/me`, `GET /auth/config` (público: se o cadastro está aberto) |
| Contas | `/accounts` (CRUD) |
| Categorias | `/categories` (CRUD; cada usuário recebe um conjunto padrão no cadastro) |
| Transações | `/transactions` (CRUD; filtros `start` e `end`), `POST /transactions/bulk-delete`, `PATCH /transactions/bulk` |
| Recorrentes | `/recurring-rules` (CRUD; `PUT ...?apply_to_existing=true` também reclassifica o que já foi gerado) `POST /recurring-rules/generate?year=&month=` (só datas já vencidas) e `GET /recurring-rules/upcoming` |
| Relatórios | `GET /reports/balance`, `/reports/monthly-summary`, `/reports/monthly-history?months=`, `/reports/expenses-by-category` |
| Exportação | `GET /export/transactions.csv?start=&end=` |
| Importação | `POST /imports/preview` (arquivo CSV + `account_id`), `POST /imports/commit` |
| Dívidas | `/debts` (CRUD), `GET/POST /debts/{id}/payments` |
| Saúde | `GET /health`, `GET /health/ready` (testa o banco) |

## Importação de extrato (CSV)
Formatos reconhecidos pelo cabeçalho:
- **Fatura do cartão Nubank:** `date,title,amount`. O valor pode vir com vírgula decimal e entre
  aspas (`"1.234,56"`). Positivo é compra; negativo é estorno ou o pagamento da fatura, que fica
  desmarcado por padrão.
- **Extrato da conta Nubank:** `Data,Valor,Identificador,Descrição`. Negativo é saída. Pagamento de
  fatura e aplicação/resgate de investimento ficam desmarcados por padrão (evitam contar em dobro).
- **Genérico:** qualquer CSV com colunas de data, valor e descrição (`,` ou `;`, UTF-8 ou Latin-1).

Valores viram centavos com `Decimal`. Cada linha recebe um `external_id` (o identificador do banco
ou um hash da linha) e a restrição única `(account_id, external_id)` impede importar duas vezes.
A prévia sugere a categoria usada da última vez para a mesma descrição. Limites: 2 MB e 5.000 linhas.

## Dívidas
Uma dívida tem valor total, quanto já foi pago antes de ser cadastrada e, opcionalmente, um prazo.
Cada pagamento é uma **despesa ligada à dívida** (`transactions.debt_id`), então saldo, relatórios e
progresso ficam sempre coerentes: editar ou excluir o lançamento atualiza a dívida. Sem categoria
informada, o pagamento usa (ou cria) a categoria "Dívidas".

A API calcula: pago, restante, progresso (em pontos-base), meses até o prazo e a parcela mensal
sugerida (`ceil(restante / meses)`, sem `float`). Se a parcela do mês atual já foi paga, a conta
começa no mês seguinte.

## Configuração (variáveis de ambiente)

| Variável | Padrão | Descrição |
|---|---|---|
| `ENVIRONMENT` | `development` | Com `production`: exige `SECRET_KEY` forte, esconde `/docs` e zera o CORS padrão |
| `SECRET_KEY` | chave de dev | Assina os tokens JWT. Em produção: aleatória, mínimo 32 caracteres |
| `DATABASE_URL` | `sqlite:///./financeiro.db` | Aceita `postgres://` e `postgresql://` (o driver é ajustado sozinho) |
| `CORS_ORIGINS` | localhost (dev) / vazio (prod) | Origens do frontend separadas por vírgula |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validade do token |
| `ALLOW_REGISTRATION` | `true` | Com `false`, `POST /auth/register` responde `403` e a tela esconde o cadastro (use em app pessoal publicado) |
| `LOGIN_MAX_ATTEMPTS` | `5` | Falhas de login permitidas por IP + e-mail na janela |
| `LOGIN_WINDOW_SECONDS` | `900` | Janela do limite de login (15 min) |

Se `ENVIRONMENT=production` e a `SECRET_KEY` for a de desenvolvimento ou tiver menos de
32 caracteres, a aplicação **recusa subir**.

## Copiar os dados do banco local para o PostgreSQL

`app/copiar_banco.py` leva tudo do SQLite local para o PostgreSQL (ex.: o do Railway),
preservando IDs, valores em centavos e senhas (o login continua o mesmo).

```bash
cp financeiro.db financeiro.db.bak                      # cópia de segurança
export DESTINO_DATABASE_URL='<DATABASE_PUBLIC_URL do Postgres>'
uv run python -m app.copiar_banco --dry-run             # só confere
uv run python -m app.copiar_banco                       # copia
```

- Use a URL **pública** do Postgres (no Railway: serviço do Postgres → Variables →
  `DATABASE_PUBLIC_URL`). Ela é uma senha: não a commite nem cole em chats.
- O destino precisa estar **vazio** e com as migrações aplicadas (o deploy já faz isso).
  Se você criou uma conta de teste lá, esvazie o banco antes.
- Origem e destino precisam estar na mesma versão de migração.
- É uma transação única: se algo falhar ou a conferência (contagens e soma em centavos)
  não bater, nada é gravado. No PostgreSQL as sequências de ID são reajustadas.

## Deploy com Docker

A imagem (`Dockerfile` na raiz) inclui o frontend: com `STATIC_DIR` definido, a API passa a ficar
sob `/api` e o mesmo serviço entrega as telas (sem CORS). Sem `STATIC_DIR` (desenvolvimento), a API
fica na raiz, como antes. Na raiz do repositório:

```bash
cp .env.example .env
# preencha SECRET_KEY e POSTGRES_PASSWORD
docker compose up --build -d
```

O contêiner aplica as migrações (`alembic upgrade head`) ao iniciar e publica a API em
`127.0.0.1:8000`. Para acesso público, ponha na frente um proxy com **HTTPS**
(Caddy, Nginx ou o roteador da própria hospedagem) e defina `FORWARDED_ALLOW_IPS` com o IP
do proxy, para o limite de login enxergar o IP real do cliente.

Em hospedagens que recebem o contêiner pronto (Railway, Render, Fly.io etc.), use o
`Dockerfile` da raiz e configure as variáveis da tabela acima. A hospedagem costuma
fornecer `DATABASE_URL` e `PORT`.

## Segurança: o que está e o que não está coberto

Implementado:
- senhas com hash argon2; tokens JWT com expiração;
- toda consulta filtra por `user_id` e o recurso de outro usuário responde `404`;
- limite de tentativas de login (`429` com `Retry-After`);
- CORS restrito às origens declaradas; `/docs` desligado em produção;
- contêiner sem privilégios de root; segredos só por variável de ambiente;
- exportação CSV protegida contra injeção de fórmula.

Limitações conhecidas:
- o limite de login fica **em memória**, por processo. Com várias réplicas cada uma conta
  separado; para um limite global use Redis ou o limitador do proxy;
- as migrações rodam na inicialização. Com várias réplicas, rode-as em uma etapa separada;
- não há backup automático do banco: configure o do provedor ou um `pg_dump` agendado;
- o token não pode ser revogado antes de expirar (não há logout no servidor);
- as despesas recorrentes são geradas sob demanda por `POST /recurring-rules/generate`
  (o frontend chama ao abrir), não por um agendador; só entram as datas já vencidas;
- dívidas não calculam juros: se o saldo devedor crescer, edite o valor total;
- a importação reconhece formatos pelo cabeçalho; se um banco mudar o CSV, pode ser preciso ajustar
  `app/services/importer.py`.
