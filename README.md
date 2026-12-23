# Assistente Virtual Local

Aplicacao de assistente pessoal em Python com modelo GGUF local, API FastAPI, interfaces desktop e web, busca em documentos e plugins.

## Recursos

- Inferencia local com `llama-cpp-python` e modelos no formato GGUF.
- Respostas em streaming pela API e pela interface web.
- Hub desktop em PySide6, Hub em webview e PWA no navegador.
- Biblioteca de documentos PDF com busca lexical, semantica e hibrida.
- Pesquisa web com limpeza e ordenacao de resultados.
- Sessoes, feedback, memoria de respostas e roteador auxiliar persistidos localmente.
- Plugins para documentos, busca web, arquivos do workspace, notas e musica.
- Configuracao de personalidade, modo de desempenho e diagnosticos do sistema.

## Requisitos

- Windows 10 ou superior.
- Python 3.13 recomendado, acessivel pelo launcher `py`.
- Modelo GGUF compativel com `llama-cpp-python`.
- Memoria e armazenamento suficientes para o modelo escolhido.

## Instalacao

Abra o terminal nesta pasta e execute:

```bat
bootstrap_venv.cmd
```

O script cria o ambiente virtual `.venv` e instala as dependencias listadas em `requirements.lock`. A pasta `.venv` e local e nao deve ser copiada entre computadores; execute o bootstrap em cada maquina.

## Modelo local

Coloque o arquivo GGUF dentro de `models/`. A configuracao padrao aponta para:

```text
models/Qwen3-1.7B-Q4_K_M.gguf
```

Para usar outro arquivo, altere `provider.model_path` em `config/app.json`. Os arquivos `.gguf` nao fazem parte do repositorio por causa do tamanho e da licenca de cada modelo. Obtenha o modelo diretamente de uma fonte cuja licenca permita o seu uso.

## Executar

Iniciar o Hub principal:

```bat
run.cmd
```

Iniciar somente a API:

```bat
run.cmd api
```

Iniciar a API e abrir a interface web:

```bat
run.cmd web
```

Iniciar o Hub Qt nativo:

```bat
run.cmd hub-native
```

A API usa a porta `8765` por padrao. O endereco local e `http://127.0.0.1:8765/`.

## Testes

Com a `.venv` instalada:

```bat
set PYTHONPATH=src
\.venv\Scripts\python.exe -m unittest discover -s tests
```

Alguns testes usam providers, plugins e servicos simulados; eles nao substituem verificacoes com o modelo real ou com servicos externos.

## Configuracao e dados locais

As configuracoes principais ficam em `config/app.json`. Dados de sessoes, estado, caches, documentos e bancos SQLite ficam em `data/` e `runtime/`. Esses diretorios sao locais e estao excluidos do Git.

Chaves de APIs devem ficar em arquivo local de configuracao ignorado pelo Git. Nao publique tokens, senhas ou arquivos `.env`.

## Estrutura principal

```text
apps/                  Interfaces desktop, webview e PWA
config/                Configuracao da aplicacao
models/                Modelos GGUF locais
scripts/               Inicializacao e utilitarios de treinamento/teste
src/assistant_api/     API HTTP e schemas
src/assistant_core/    Servicos, orquestracao, providers e persistencia
src/assistant_plugins/ Plugins integrados
tests/                 Testes automatizados
```

## Licencas

As dependencias e os modelos podem ter licencas proprias. Verifique os termos de cada componente antes de redistribuir ou usar comercialmente.
