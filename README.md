# 🏘️ properties-for-sale — Levantamento de Propriedades à Venda no Upland

Ferramenta desenvolvida em Python para levantamento completo de propriedades à venda no mercado secundário do [Upland](https://upland.me), plataforma de metaverso baseada em blockchain. Permite varrer uma cidade específica ou todas as cidades simultaneamente.

---

## 📌 Sobre o Projeto

A ferramenta percorre todas as páginas de propriedades de cada cidade via paginação com `nextPageToken`, filtra as que estão à venda, busca os detalhes completos de cada uma em paralelo e gera uma planilha Excel com estatísticas consolidadas.

---

## ⚙️ Funcionalidades

- **Dois modos de busca:**
  - `SEARCH_ALL_CITIES = True` — varre todas as cidades disponíveis (~50 cidades)
  - `SEARCH_ALL_CITIES = False` — busca apenas nas cidades especificadas
- **Paralelismo em dois níveis:**
  - `WORKERS_CIDADES` — múltiplas cidades varridas simultaneamente
  - `WORKERS_DETALHES` — múltiplas propriedades com detalhes buscados em paralelo por cidade
- **Paginação automática** — percorre todas as páginas via `nextPageToken` até esgotar os resultados
- **Consulta a dois endpoints:**
  - API v2 autenticada — varredura paginada de propriedades por cidade
  - API pública — detalhes completos de cada propriedade à venda
- **Suporte a vendas em UPX e USD** — converte USD para equivalente em UPX automaticamente
- **Detecção de construções** — identifica e lista todas as construções presentes em cada propriedade
- **Geração de planilha Excel** com as seguintes informações por propriedade:
  - ID da propriedade
  - Endereço completo
  - Cidade e bairro
  - Vendedor
  - Moeda de venda (UPX ou USD)
  - Preço de venda
  - Mint price (UPX)
  - Construções presentes
  - Link direto para a propriedade no jogo
- **Resultados ordenados por cidade e preço de venda**
- **Estatísticas no terminal** ao final da execução:
  - Menor, maior e preço médio de venda
  - Quantidade de propriedades com e sem construção
  - Total de propriedades à venda por cidade

---

## 🛠️ Tecnologias Utilizadas

| Tecnologia | Uso |
|---|---|
| Python | Linguagem principal |
| Requests | Consulta às APIs pública e autenticada do Upland |
| concurrent.futures (ThreadPoolExecutor) | Paralelismo de cidades e de detalhes de propriedades |
| threading.Lock | Sincronização de prints em ambiente multi-thread |
| pandas / openpyxl | Geração e formatação da planilha Excel |
| base64 | Geração do token de autenticação Basic Auth |
| pathlib | Navegação e leitura de arquivos |

---

## 📁 Estrutura do Projeto

```
properties-for-sale/
├── for_sale.py                 # Script principal
├── salvar_boundaries.py        # Script para salvar boundaries das cidades
├── token_autenticacao.py       # Credenciais de autenticação (placeholder)
├── cities_data.json            # Dados e IDs das cidades disponíveis
├── boundaries_cidades/         # Boundaries geográficos por cidade (~50 cidades)
│   ├── boundaries_sao_paulo.json
│   ├── boundaries_new_york.json
│   └── ...
└── requirements.txt            # Dependências do projeto
```

> ⚠️ O arquivo `token_autenticacao.py` está incluído no repositório com um placeholder no lugar das credenciais. Substitua `"meu token de autenticação aqui"` pelo seu token de acesso do Upland antes de executar.

---

## ⚙️ Configuração

Antes de executar, ajuste as configurações no topo do arquivo `for_sale.py`:

```python
# Buscar em todas as cidades ou cidades específicas?
SEARCH_ALL_CITIES = True  # False = usa SPECIFIC_CITIES

SPECIFIC_CITIES = [
    "Washington",
    "Berlin",
]

# Paralelismo
WORKERS_CIDADES = 3   # Cidades varridas simultaneamente
WORKERS_DETALHES = 8  # Detalhes buscados simultaneamente por cidade

# Delays para respeitar rate limit da API
DELAY_PAGINAS = 0.2
DELAY_DETALHES = 0.1
```

---

## 🚀 Como Executar

**Pré-requisitos:**
- Python 3.x
- Credenciais de autenticação do Upland (APP_ID + SECRET_KEY)
- Compatível com Linux e Windows

**Instalação:**

```bash
pip install -r requirements.txt
```

**Execução:**

```bash
python for_sale.py
```

A planilha será gerada automaticamente na pasta do projeto com o timestamp da execução (ex: `propriedades_a_venda_20260222_203600.xlsx`).

> ⏱️ **Nota sobre tempo de execução:** devido ao volume de dados (~50 cidades, milhares de propriedades por cidade), a execução completa pode ser demorada mesmo com paralelismo ativo. Para testes, recomenda-se usar `SEARCH_ALL_CITIES = False` com uma ou duas cidades específicas.

---

## 📈 Exemplo de Saída

O repositório inclui a planilha **`propriedades_a_venda_20260222_203600.xlsx`** como exemplo de saída gerada pela ferramenta.

Ao final da execução, o terminal exibe um resumo como:

```
💰 Estatísticas de preço:
   • Menor : 5.000
   • Maior : 2.500.000
   • Médio : 48.320

🏗️  Com construção : 142
   Sem construção : 387

🌍 Por cidade:
   Berlin: 89
   Washington: 440
```

---

## 💡 Caso de Uso

Ideal para obter uma visão ampla do mercado secundário do Upland, permitindo:

- Mapear todas as propriedades à venda em qualquer cidade ou em todo o ecossistema
- Identificar oportunidades de compra comparando preços e presença de construções
- Analisar o volume de oferta por cidade para orientar estratégias de investimento

---

## 🤝 Desenvolvimento

Projeto desenvolvido de forma autônoma, com auxílio de ferramentas de Inteligência Artificial (Claude — Anthropic) como suporte ao desenvolvimento. Todas as decisões de arquitetura, configuração, testes e manutenção foram conduzidas pelo autor.

A implementação de paralelismo em dois níveis — cidades e detalhes de propriedades — foi uma decisão de otimização para lidar com o volume elevado de requisições necessárias para cobrir todo o ecossistema do jogo.

---

*Autor: Alexandre Toro Batista — São Paulo, SP*
*Iniciado em 2026*
