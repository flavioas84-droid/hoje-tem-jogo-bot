# Hoje Tem Jogo — bot de resultados

Posta no canal t.me/hojetemjogobr os resultados dos jogos da agenda do dia, com os autores dos gols.

- `agenda/AAAA-MM-DD.json`: agenda do dia (enviada todo dia às 00:10 pelo Hark).
- `agenda/resultados.py`: consulta a ESPN e posta os jogos encerrados ainda não publicados.
- `posts.json`: registro dos posts do canal (usado pela limpeza diária).
- `.github/workflows/resultados.yml`: roda a cada 15 minutos, das 11h às 23h45 (Brasília).

Precisa do segredo `TELEGRAM_TOKEN` em Settings > Secrets and variables > Actions.

## Vídeo do YouTube (pasta `video/`)

Cada pasta em `video/jogos/AAAA-MM-DD/` vira um vídeo 1920x1080 com a narração do Charon:
- `jogos.json`: competição, horário, times e escudos (em `video/escudos/`)
- `previsoes.json`: saída do modelo (`video/scripts/modelo.py`)
- `narracao.txt`: abertura (falada já sobre o card do 1º jogo, sem capa), um parágrafo por jogo (na ordem do jogos.json) e encerramento, separados por linha em branco.

Ao subir a pasta, o workflow "Gerar video (YouTube)" faz a voz numa chamada só ao Gemini TTS. Depois ele sincroniza cada card com o seu parágrafo e publica o MP4 em Releases. Precisa do segredo `GEMINI_API_KEY`; sem ele, o vídeo sai mudo.
