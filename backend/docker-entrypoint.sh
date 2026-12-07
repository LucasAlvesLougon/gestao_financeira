#!/bin/sh
set -e

# Aplica as migrações pendentes antes de aceitar tráfego. Com várias réplicas
# subindo ao mesmo tempo, rode as migrações em uma etapa separada do deploy.
alembic upgrade head

# --proxy-headers faz o IP real do cliente vir de X-Forwarded-For (necessário
# para o limite de login funcionar atrás de um proxy). Defina FORWARDED_ALLOW_IPS
# com o IP do proxy; o padrão do uvicorn só confia em 127.0.0.1.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
