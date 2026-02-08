# TikTok Scraper

Coleta de vídeos do TikTok (trending ou por hashtag) com export em JSON/TXT e relatório de nichos e tendências para análise de conteúdo.

---

## Requisitos

- **Python 3.10+**
- **TikTokApi** (e dependências, incluindo navegador para sessão)

---

## Instalação

1. Clone ou baixe o repositório e entre na pasta do projeto:

   ```bash
   cd tiktok-scrapper
   ```

2. Crie um ambiente virtual (recomendado):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   # ou: source .venv/bin/activate   # Linux/macOS
   ```

3. Instale a dependência:

   ```bash
   pip install TikTokApi
   ```

   O TikTokApi pode exigir um navegador (ex.: Chromium) para criar a sessão. Consulte a documentação do TikTokApi se precisar configurar o caminho do navegador.

---

## Configuração do token (obrigatório)

O scraper usa um **ms_token** do TikTok para autenticar a sessão. Configure de uma das formas abaixo.

### Opção 1: Variável de ambiente (recomendado)

- **Windows (PowerShell):**
  ```powershell
  $env:TIKTOK_MS_TOKEN = "seu_token_aqui"
  ```
- **Windows (CMD):**
  ```cmd
  set TIKTOK_MS_TOKEN=seu_token_aqui
  ```
- **Linux/macOS:**
  ```bash
  export TIKTOK_MS_TOKEN="seu_token_aqui"
  ```

### Opção 2: Arquivo `ms_token.txt`

Crie um arquivo `ms_token.txt` na raiz do projeto com apenas o token (uma linha, sem aspas).  
Esse arquivo é ignorado pelo Git (`.gitignore`) para não subir o token no repositório.

**Como obter o token:** acesse o TikTok no navegador, abra as ferramentas de desenvolvedor (F12), aba Application/Storage → Cookies → `msToken`, e copie o valor.

---

## Uso do scraper (`scrapper.py`)

O script coleta vídeos e gera três arquivos por execução: JSON bruto, TXT resumido e JSON para revisão/análise (com URL, hashtags, música, stats e `scraped_at`).

### Comandos básicos

```bash
# Trending (FYP) — 30 vídeos, pasta atual
python scrapper.py

# Trending com 50 vídeos
python scrapper.py --count 50

# Vídeos por hashtag (obrigatório informar --hashtag quando source=hashtag)
python scrapper.py --source hashtag --hashtag receitas
python scrapper.py --source hashtag --hashtag memes --count 40

# Salvar saída em outra pasta
python scrapper.py --output-dir ./saida
python scrapper.py --source hashtag --hashtag fitness --output-dir ./dados
```

### Flags do `scrapper.py`

| Flag | Descrição | Padrão |
|------|-----------|--------|
| `--source` | Origem dos vídeos: `trending` ou `hashtag` | `trending` |
| `--count` | Número máximo de vídeos a buscar | `30` |
| `--hashtag` | Nome da hashtag (sem `#`). Obrigatório se `--source hashtag` | — |
| `--output-dir` | Pasta onde salvar os arquivos gerados | `.` (pasta atual) |

### Arquivos gerados por execução

- **`{prefixo}.json`** — Dados brutos da API (um objeto por vídeo).
- **`{prefixo}.txt`** — Resumo legível: @usuário, id, descrição.
- **`{prefixo}_for_review.json`** — JSON organizado para análise:
  - `meta`: `source`, `scraped_at`, `total_videos`, `source_detail` (ex.: nome da hashtag).
  - `videos`: para cada vídeo — `url`, `id`, `author`, `description`, `hashtags`, `music`, `stats`, `createTime`.

O prefixo é `trending_{timestamp}` ou `hashtag_{nome}_{timestamp}`. Vídeos duplicados (mesmo `id`) são removidos antes de exportar.

### Navegador (opcional)

Se precisar usar outro navegador para a sessão:

```bash
set TIKTOK_BROWSER=chromium
python scrapper.py
```

(Valor depende do que o TikTokApi suporta no seu ambiente.)

---

## Relatório de nichos e tendências (`report.py`)

O `report.py` lê um ou mais arquivos `*_for_review.json` e gera contagens de **hashtags**, **músicas/sons** e **nichos** (com base no `niche_config.json`). Cada vídeo conta no máximo uma vez por hashtag e por nicho; vídeos duplicados (mesmo `id`) entre arquivos são ignorados na contagem.

### Uso básico

```bash
# Relatório a partir de um arquivo
python report.py trending_20260208_120000_for_review.json

# Salvar relatório em JSON
python report.py trending_20260208_120000_for_review.json -o report.json

# Usar todos os *_for_review.json de uma pasta
python report.py --dir . --output report.json

# Vários arquivos explícitos
python report.py arquivo1_for_review.json arquivo2_for_review.json -o report.json
```

### Flags do `report.py`

| Flag | Descrição | Padrão |
|------|-----------|--------|
| `files` | Caminhos dos `*_for_review.json` (posicional) | — |
| `--dir` | Pasta para buscar todos os `*_for_review.json` (usado se não passar `files`) | — |
| `--niche-config` | Caminho do arquivo de configuração de nichos | `niche_config.json` |
| `--exclude-generic` | Excluir hashtags genéricas (fyp, viral, etc.) das contagens | ativado |
| `--no-exclude-generic` | Incluir todas as hashtags nas contagens | — |
| `--output`, `-o` | Arquivo de saída do relatório (JSON) | só imprime no terminal |

### Conteúdo do relatório

- **meta:** arquivos carregados, total de vídeos (após deduplicar por `id`), fontes e datas da coleta, significado das contagens e que há deduplicação por vídeo.
- **hashtag_counts:** quantos vídeos (únicos) usam cada hashtag (uma “votação” por vídeo por hashtag).
- **music_counts:** quantos vídeos usam cada título/autor de música ou som.
- **niche_counts:** quantos vídeos foram classificados em cada nicho do `niche_config.json`.

---

## Configuração de nichos (`niche_config.json`)

Usado pelo `report.py` para classificar vídeos em nichos e opcionalmente ignorar hashtags genéricas.

- **`generic_hashtags`:** lista de hashtags que não entram nas contagens de tendência (ex.: `fyp`, `viral`, `trending`).
- **`niches`:** objeto em que cada chave é um nome de nicho e o valor é uma lista de hashtags/palavras-chave. Um vídeo é associado a um nicho se tiver ao menos uma hashtag que bata com a lista.

Exemplo de edição: adicionar um nicho ou mais palavras-chave a um nicho existente; depois rode o `report.py` normalmente.

---

## Estrutura do repositório

```
tiktok-scrapper/
├── scrapper.py        # Coleta (trending / hashtag) e export
├── report.py          # Relatório de hashtags, músicas e nichos
├── niche_config.json  # Mapeamento de nichos e hashtags genéricas
├── .gitignore         # Ignora ms_token.txt, .env, __pycache__, etc.
└── README.md          # Este arquivo
```

Arquivos gerados por você (não versionados se estiverem no `.gitignore`):

- `ms_token.txt` — token local (não commitar).
- `trending_*.json`, `*_for_review.json`, `report.json` etc. — conforme uso.

---

## Fluxo sugerido

1. Configurar o token (env ou `ms_token.txt`).
2. Rodar o scraper:
   - `python scrapper.py` para trending, ou
   - `python scrapper.py --source hashtag --hashtag <nome> --count 50` para hashtag.
3. Gerar o relatório:
   - `python report.py --dir . -o report.json`
4. Ajustar `niche_config.json` conforme seus nichos e rodar o relatório de novo para atualizar as contagens por nicho.

---

## Observações

- O TikTok pode bloquear ou limitar acesso; use com moderação e respeite os termos de uso.
- Para análises ao longo do tempo, rode o scraper em horários diferentes e use o `scraped_at` nos JSONs; o relatório deduplica por `id`, então você pode juntar vários `*_for_review.json` na mesma pasta e usar `--dir` para um único report.
