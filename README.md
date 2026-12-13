# SAGU — Solicitação de Viagens e Gestão de Frotas (Embrapa CNPMF)

Sistema da Embrapa Mandioca e Fruticultura (CNPMF) para solicitação de viagem,
aprovação, diárias, frota e prestação de contas. A interface e as mensagens estão
em português do Brasil.

A análise do que já existia está em [docs/ANALISE_ATUAL.md](docs/ANALISE_ATUAL.md).
As regras (decreto, SAGU e o que ainda falta do SDP) estão em
[docs/REQUISITOS.md](docs/REQUISITOS.md).
O preenchimento da tela Nova SV do SDP usa o botão Preencher SV.
O passo a passo está em [docs/preenchimento-sdp.md](docs/preenchimento-sdp.md).

## Como rodar localmente (sem Docker)

É o caminho mais curto para ver o sistema. Exige Python 3.12+ e Node 20+.

```bash
# API
cd backend
python3 -m pip install -r requirements.txt
export DB_ENGINE=sqlite3
python3 manage.py migrate
python3 manage.py loaddata fixtures/initial_data.json
python3 manage.py seed_demo
python3 manage.py runserver
```

```bash
# Portal, em outro terminal
cd sav-frontend
npm install
npm run dev
```

Abra http://localhost:5173. A API fica em http://127.0.0.1:8000/api/v1/ e o admin em http://127.0.0.1:8000/admin/.

O `seed_demo` grava só dados de exemplo (`is_example` ou o prefixo `[EXEMPLO]`). Senha de todos: `sav@2026`.

| Usuário | Papel |
|---|---|
| `cassio` | Administrador e solicitante de exemplo |
| `chefe` | Chefia |
| `sil` | SLT (logística e frota) |
| `sof` | SOF (orçamento e prestação de contas) |
| `ordenador` | Ordenador de despesa |
| `chadm` | CHADM (recurso de veículo) |

Testes:

```bash
cd backend
export DB_ENGINE=sqlite3
python3 -m pytest tests/ -q
```

Prazo da prestação de contas e alerta de CNH (no servidor, agendar uma vez por dia):

```bash
python3 manage.py checar_prazos
python3 manage.py checar_prazos --hoje 2026-12-17
```

E-mail em desenvolvimento sai no console do `runserver` (`EMAIL_BACKEND` padrão). Para envio real, preencha o SMTP no `.env` a partir de `.env.example`.

## Docker

```bash
cp .env.example .env
docker compose up -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
```

Frontend em http://localhost:3000 e API em http://localhost:8000/api/v1/, conforme o `docker-compose.yml`.

---

## Stack que o código usa

| Camada | Tecnologia |
|---|---|
| Backend | Django 5 + Django REST Framework |
| Autenticação | JWT (SimpleJWT), acesso de 8 h e refresh de 24 h |
| Frontend | React 19 + Vite (JavaScript) |
| Banco | SQLite no desenvolvimento local; PostgreSQL no Docker e em produção |
| Filas | Redis + Celery (notificação por e-mail) |

O desenho antigo previa TypeScript, Ant Design e Zustand. Isso não está neste repositório.

---

## Variáveis de Ambiente (.env)

```env
# Django
SECRET_KEY=sua-chave-secreta-aqui
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Banco de dados
DB_NAME=sav_embrapa
DB_USER=sav_user
DB_PASSWORD=sav_password
DB_HOST=db
DB_PORT=5432

# Redis
REDIS_URL=redis://redis:6379/0

# E-mail
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=noreply@embrapa.br

# Frontend URL (para links nos e-mails)
FRONTEND_URL=http://localhost:3000

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000
```

---

## Fluxo de Uso Básico

```
1. Usuário faz login  →  JWT retornado
2. Preenche formulário de solicitação  →  Salva como DRAFT
3. Envia para aprovação  →  Status: SUBMITTED
4. Sistema notifica supervisor por e-mail (Celery)
5. Supervisor aprova/rejeita com assinatura eletrônica SHA-256
6. Solicitante é notificado da decisão
7. Após a viagem, preenche prestação de contas
8. Setor financeiro analisa e encerra
```

---

## Estrutura do Projeto

```
sav_embrapa/
├── backend/
│   ├── config/              # Settings, URLs, WSGI, Celery
│   ├── apps/
│   │   ├── users/           # Perfis, favorecidos, seed de exemplo
│   │   ├── travel_requests/ # Solicitação, cálculo, fluxo, orçamento, relatórios
│   │   ├── fleet/           # Veículos, motoristas, agenda, abastecimento
│   │   ├── accountability/  # Prestação de contas, comprovantes, prazos
│   │   └── notifications/   # E-mails
│   ├── core/                # BaseModel, SystemConfig, prazos, auditoria
│   └── tests/
├── sav-frontend/            # React + Vite
├── docs/
│   ├── ANALISE_ATUAL.md
│   └── REQUISITOS.md
└── docker-compose.yml
```

---

## Perfis de Acesso

| Perfil          | Permissões Principais |
|-----------------|-----------------------|
| REQUESTER       | Criar/editar suas solicitações, prestação de contas |
| SUPERVISOR      | + Aprovar/rejeitar da equipe |
| TRAVEL_ANALYST  | Visualizar tudo, registrar passagens |
| FINANCE         | Diárias e prestações de contas |
| DIRECTOR        | Aprovação nível 2 (viagens acima do threshold) |
| ADMIN           | Acesso total + configurações + audit_log |

---

## Segurança

- ✅ JWT com expiração 8h + refresh 24h
- ✅ Rate limiting no endpoint de login
- ✅ CORS restrito a domínios autorizados
- ✅ ORM Django exclusivo (sem SQL raw)
- ✅ Upload validado por MIME type + limite 10MB
- ✅ Dados sensíveis nunca logados (CPF, dados bancários)
- ✅ Audit log imutável (apenas INSERT)
- ✅ Assinatura eletrônica SHA-256 em aprovações
- ✅ Permissões por objeto (usuário vê só seus dados)

---

## Testes

```bash
cd backend && DB_ENGINE=sqlite3 python3 -m pytest tests/ -q
```

A suíte cobre a tabela de diárias da Embrapa (Deliberação nº 17/2012, valores de 01/05/2025),
dias úteis da prestação de contas, reserva e consumo orçamentário, cancelamento
pelo solicitante, CNH vencida, além do fluxo de status e do wizard que já existiam.

---

## Integrações Futuras

O módulo `apps/integrations/` define a interface abstrata `FlightAPIProvider`
para futura integração com provedores de passagens aéreas:
- **CWT / BCD Travel** — agências corporativas
- **Amadeus / Sabre** — GDS (Global Distribution System)
- **GOL / LATAM** — APIs diretas das companhias

As implementações concretas dependerão de contratos com os provedores.

---

*Sistema desenvolvido para a Empresa Brasileira de Pesquisa Agropecuária — Embrapa*
*Vinculada ao Ministério da Agricultura, Pecuária e Abastecimento — MAPA*
