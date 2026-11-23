<div align="center">

# A Rua das Casas Novas — Pipeline de Produção 3D

**Da bíblia da série ao `episodio.mp4`: uma série de animação 3D feita por código com Blender (`bpy`) e render no Google Colab.**

![Blender](https://img.shields.io/badge/Blender-bpy%205.0.1-E87D0D?logo=blender&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Google Colab](https://img.shields.io/badge/Colab-GPU%20T4-F9AB00?logo=googlecolab&logoColor=white)
![ffmpeg](https://img.shields.io/badge/ffmpeg-encode-007808?logo=ffmpeg&logoColor=white)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](./LICENSE)

</div>

---

## 📖 Sobre

Este repositório é o **pipeline de produção de vídeo 3D** da série animada **"A Rua das Casas Novas"**, pensada para TikTok e Instagram Reels. Cada episódio é um vídeo vertical **1080x1920 @ 30 fps**, com clara referência visual de "bonecos blocky estilo Roblox" com acabamento premium: luz de sol suave, sombras, cenário detalhado, câmera de cinema com cortes a cada 2–4 s e narração com legenda palavra por palavra. O protagonista é o Tito, um menino curioso que descobre que uma tartaruga gigante constrói as casas novas da rua durante a madrugada.

O fluxo de produção segue uma ordem fixa: **(1) bíblia da série** (`serie/bible.json`) que garante continuidade de personagens e mundo → **(2) roteiro/texto** do episódio → **(3) narração** em voz gerada pelo ElevenLabs → **(4) montagem da cena no Blender** pelo arquivo `cena.py` do episódio → **(5) checagem** com `auditoria.py` e `preview.py` → **(6) render** (Colab com GPU T4, local em CPU ou na nuvem via Modal) → **(7) entrega** de `saida/episodio.mp4` + `saida/legenda.txt` para o post, além da atualização da bíblia.

O problema que o projeto resolve é produzir um vídeo 3D completo e consistente **por código e de forma autônoma**, sem precisar montar cenas à mão no Blender e sem depender de hardware potente: a cena é descrita em Python (`bpy`) e renderizada onde houver GPU. Como o autor não "enxerga" o resultado, a verificação é feita por ferramentas objetivas (enquadramento, luz, cobertura dos planos e frames pretos/estourados), em vez de inspeção visual.

A série é feita para um usuário que posta um episódio por dia, então o projeto prioriza **velocidade, consistência e reaproveitamento**: o motor em `engine/` cresce a cada episódio (novos cenários, criaturas e objetos) e a narração termina com uma votação **A/B** cujo resultado é decidido pelo público nos comentários e retomado no episódio seguinte.

## ✨ Funcionalidades

- Motor 3D reutilizável em Blender `bpy` (`engine/lib.py`): primitivas com material e bevel, cenário de rua, personagens articulados, criaturas com pelo real e câmera com profundidade de campo.
- Sincronização com a fala: lê a narração, mede a duração e estima o tempo de cada palavra; `ctx.find("trecho")` ancora animações e cortes no texto exato.
- Legendas palavra-a-palavra e votação A/B (geradas com Pillow) compostas no frame e encodadas pelo ffmpeg junto do áudio.
- `preview.py`: folha de contato com 1 frame por plano e medição de tempo por frame que decide automaticamente o `STEP` do render.
- `auditoria.py`: revisão **estática** dos planos sem renderizar (câmera dentro de sólidos, linha de visão, enquadramento, tamanho em tela, luz dia/noite e cobertura/tempo).
- `check.py`: verificação objetiva de frames pretos, estourados ou sem contraste, além de duração e resolução do mp4.
- Render **retomável** (pula frames já existentes) em três modos: local em CPU (`render_local.py`), Colab com GPU T4 (`render_colab.ipynb`) e nuvem na Modal com várias GPUs em paralelo (`render_modal.py`).
- `gpu_check.py` confirma se o Cycles está realmente usando GPU, e `valida_notebook.py` testa o notebook de forma estática antes de executá-lo.
- Continuidade de série: `serie/bible.json` guarda premissa, personagens, locais, regras do mundo e o resumo/escolha de cada episódio.

## 🛠️ Tecnologias

![Blender](https://img.shields.io/badge/Blender%20(bpy)-5.0.1-E87D0D?logo=blender&logoColor=white)
![Cycles](https://img.shields.io/badge/Cycles-render-black?logo=blender&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Google Colab](https://img.shields.io/badge/Google%20Colab-T4%20GPU-F9AB00?logo=googlecolab&logoColor=white)
![Modal](https://img.shields.io/badge/Modal-render%20em%20nuvem-7FEE64)
![ffmpeg](https://img.shields.io/badge/ffmpeg%2Fffprobe-encode-007808?logo=ffmpeg&logoColor=white)
![Pillow](https://img.shields.io/badge/Pillow%20%2B%20NumPy-imagens-3776AB)
![ElevenLabs](https://img.shields.io/badge/ElevenLabs-narra%C3%A7%C3%A3o%20de%20voz-black)

## 📁 Estrutura do projeto

```
producao videos/
├── engine/                         # motor 3D (Blender/bpy) reutilizável
│   ├── lib.py                      # primitivas, personagens, câmera e render
│   ├── make_episode.py             # monta o episódio, legendas e encode
│   ├── criaturas.py                # criaturas (ex.: tartaruga gigante)
│   ├── mundos.py                   # cenários (rua, casa nova, relógio…)
│   ├── preview.py                  # folha de contato + estimativa de tempo
│   ├── auditoria.py                # revisão estática dos planos
│   ├── check.py                    # frames pretos/estourados + mp4
│   ├── gpu_check.py                # confere se o Cycles está em GPU
│   ├── valida_notebook.py          # teste estático do notebook
│   ├── render_local.py             # render local em CPU (retomável)
│   ├── render_modal.py             # render em nuvem (Modal, várias T4)
│   ├── time_test.py                # mede segundos por frame
│   └── timings_preview.py          # imprime o frame de cada palavra
├── episodios/
│   └── ep01/
│       ├── cena.py                 # montagem da cena (escrita por episódio)
│       ├── input/                  # narracao.mp3, texto.txt, tema.txt
│       └── saida/                  # legenda.txt, timings.json, episodio.mp4
├── serie/
│   └── bible.json                  # bíblia da série (continuidade)
├── historia1/                      # rascunho: tema, texto e narração
├── kit/                            # kit inicial (prompt + motor mínimo)
├── render_colab.ipynb              # notebook de render no Colab (T4 GPU)
├── LEIA-ME.txt
└── serie3d.zip
```

## 🚀 Como rodar

### Ambiente local (validado)

O Blender é usado como módulo Python (`bpy 5.0.1`), que **só instala no Python 3.11**. Também são necessários `ffmpeg` e `ffprobe` no PATH.

```bash
pip install uv
uv python install 3.11
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python bpy==5.0.1 numpy pillow

# Montar a cena SEM renderizar (confere a versão do Blender antes do render longo)
PYTHONPATH=engine .venv/bin/python engine/make_episode.py episodios/ep01 --no-render

# Checagem: folha de contato, auditoria estática e validação do notebook
PYTHONPATH=engine .venv/bin/python engine/preview.py episodios/ep01
PYTHONPATH=engine .venv/bin/python engine/auditoria.py episodios/ep01
PYTHONPATH=engine .venv/bin/python engine/valida_notebook.py

# Render final local em CPU (retomável)
PYTHONPATH=engine .venv/bin/python engine/render_local.py

# Render na nuvem (Modal, várias GPUs T4 em paralelo)
python engine/render_modal.py --samples 24 --shards 8
```

No Windows, use `.venv\Scripts\python` e `$env:PYTHONPATH="engine"`.

### Google Colab (GPU T4)

1. Suba o `serie3d.zip` para a raiz do Google Drive (ou para `MyDrive/serie3d/`).
2. Abra `render_colab.ipynb` e ative **Ambiente de execução → Alterar o tipo de ambiente → T4 GPU**.
3. Rode as células **1 a 9** em ordem. A célula 4b monta a cena sem renderizar; a 6 mostra a folha de contato e decide o `STEP`; a 7 renderiza (retomável) e grava `saida/episodio.mp4`; a 8 copia para o Drive e baixa.

O resultado final é `episodios/epNN/saida/episodio.mp4`, acompanhado da legenda do post em `episodios/epNN/saida/legenda.txt`.

## ⚙️ Configuração

Arquivos e chaves (apenas os nomes):

- `serie/bible.json` — `titulo`, `premissa`, `estilo`, `personagens`, `locais`, `regras_do_mundo`, `episodios`.
- `episodios/epNN/input/` — `narracao.(mp3|wav|m4a|ogg|aac)`, `texto.txt`, `tema.txt` (opcional) e `escolha.txt` (episódios 2+, opcional).
- `episodios/epNN/cena.py` — deve definir `build(ctx)` e o contrato `AUDIT` lido pela auditoria.
- Variável de ambiente do render na nuvem: `CASAS_VOLUME` (Modal).
- Flags dos scripts: `--quality`, `--scale`, `--step`, `--seconds`, `--engine`, `--no-render`; no Modal, `--samples`, `--shards`, `--teste`; no render local, `--seg`, `--frames`, `--work`, `--out`.

Saídas geradas em `saida/`: `timings.json`, `legenda.txt` e `episodio.mp4`.

## 📄 Licença

Distribuído sob a **Licença MIT**. Veja [`LICENSE`](./LICENSE).
