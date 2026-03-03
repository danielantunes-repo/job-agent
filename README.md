# Job Application Agent

Agente autônomo de candidatura a vagas de emprego com human-in-the-loop.

## O que faz

1. **Coleta** vagas de 6 fontes: LinkedIn, Indeed, Gupy, Remote.ok, Programathor, InfoJobs
2. **Filtra** por critérios técnicos (senioridade, stack)
3. **Pontua** compatibilidade com seu perfil (0–100)
4. **Gera** carta de apresentação personalizada via Claude (Anthropic)
5. **Você revisa** e aprova antes de qualquer envio
6. **Envia** via Gmail com autenticação OAuth2
7. **Registra** tudo em SQLite local

---

## Setup

### 1. Instalar dependências

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Configurar seu perfil

Edite `config/profile.yaml` com sua stack, projetos e preferências.
O arquivo já está pré-preenchido com o perfil de Daniel Antunes.

### 3. Configurar API da Anthropic

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Ou crie um arquivo `.env` na raiz do projeto:
```
ANTHROPIC_API_KEY=sk-ant-...
```

### 4. Configurar Gmail OAuth2

```bash
python main.py --setup-gmail
```

Siga as instruções para criar credenciais no Google Cloud Console e salvar em `config/gmail_credentials.json`.

---

## Uso

### Ciclo principal

```bash
# 1. Coletar vagas, filtrar e gerar cartas
python main.py --run

# 2. Revisar e aprovar candidaturas
python main.py --review

# 3. Enviar as aprovadas
python main.py --send
```

### Comandos auxiliares

```bash
# Ver métricas e estatísticas
python main.py --metrics

# Ver vagas rejeitadas automaticamente
python main.py --show-rejected

# Exportar candidaturas para CSV
python main.py --export
```

---

## Interface de revisão

Durante o `--review`, use as teclas:

| Tecla | Ação |
|-------|------|
| `A` | Aprovar candidatura |
| `E` | Editar carta antes de aprovar |
| `R` | Rejeitar (com motivo opcional) |
| `P` | Pular para depois |
| `Q` | Sair da revisão |

---

## Estrutura do projeto

```
job-agent/
├── config/
│   ├── profile.yaml        ← seu perfil e stack
│   ├── sources.yaml        ← fontes de vagas
│   ├── settings.yaml       ← configurações gerais
│   └── gmail_credentials.json  ← (você cria)
├── src/
│   ├── collectors/         ← coletores por fonte
│   ├── pipeline/           ← filtro, score, carta
│   ├── delivery/           ← envio de email
│   ├── storage/            ← SQLite + modelos
│   └── review/             ← CLI de revisão e métricas
├── data/
│   └── jobs.db             ← banco SQLite (criado automaticamente)
└── main.py
```

---

## Configurações de score

Edite `config/settings.yaml` para ajustar os pesos e threshold:

```yaml
scoring:
  threshold: 40          # vagas abaixo disso são descartadas
  weights:
    core_stack_match: 25 # por tecnologia core (máx 50)
    junior_friendly: 20  # aceita júnior explicitamente
    remote_hybrid: 15    # remoto ou híbrido
    adjacent_stack: 10   # tecnologias adjacentes
    learning_culture: 5  # sinais de cultura de aprendizado
```

---

## Sobre o rodapé nas cartas

Toda carta gerada inclui:

> P.S. Esta candidatura foi enviada via meu agente autônomo de aplicações —
> um projeto pessoal em Python. Código disponível em github.com/danielantunes-repo.

Isso transforma a automação em portfólio para empresas de tech.
