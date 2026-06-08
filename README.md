# Assistente Virtual Local

Assistente virtual local em Python com API FastAPI, Hub desktop/web, PWA, modelo GGUF via llama.cpp, plugins, memoria de sessoes, feedback de respostas, monitoramento do sistema e estilos de personalidade.

## Recursos

- LLM local com arquivo GGUF.
- API local com FastAPI.
- Hub desktop/web e PWA.
- Plugins para documentos, busca web, arquivos do workspace, notas, musica e midia.
- Sistema de feedback para melhorar respostas.
- Monitoramento de CPU, RAM, disco, GPU, temperatura e rede.
- Estilos de resposta, incluindo Jarvis, Engracado, Sarcastico e Zoeiro leve.

## Requisitos

- Windows.
- Python instalado e disponivel pelo comando `py`.
- Um modelo GGUF em `models/`.

## Instalar

```bat
bootstrap_venv.cmd
```

Esse comando cria a `.venv` local e instala as dependencias de `requirements.lock`.

## Configurar modelo

Baixe ou copie um modelo GGUF para a pasta `models/`.

O caminho padrao atual e:

```text
models/Qwen3-1.7B-Q4_K_M.gguf
```

Se quiser usar outro arquivo, altere `provider.model_path` em `config/app.json`.

## Rodar

Abrir o Hub principal:

```bat
run.cmd
```

Rodar apenas a API:

```bat
run.cmd api
```

Abrir a PWA no navegador:

```bat
run.cmd web
```

Rodar o Hub nativo:

```bat
run.cmd hub-native
```

## Testes

```bat
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## O que nao vai para o GitHub

O `.gitignore` bloqueia arquivos locais e grandes, como:

- `.venv/`
- `models/*.gguf`
- `runtime/`
- `data/`
- `musicas_salvas/`
- `playlists/`
- `temp_audio_*`
- `legacy_snapshot/`
- arquivos `.env` e chaves locais

Isso evita subir modelos grandes, caches, historico pessoal, dados de sessoes e segredos.
