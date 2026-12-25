# A Rua das Casas Novas — segurança e privacidade do pipeline

- O render local e o render Modal recebem caminhos de arquivos de entrada; use nomes de arquivo confiáveis e não execute scripts baixados de terceiros dentro da pasta do projeto.
- Os comandos FFmpeg/ffprobe de inspeção de áudio/vídeo usam listas de argumentos, sem shell=True, para evitar interpretação de caminhos pelo shell.
- Credenciais do Modal, chaves do ElevenLabs e outros segredos devem ficar em variáveis/secret stores locais, nunca em notebooks, JSON, scripts ou histórico Git.
- O notebook render_colab.ipynb foi inspecionado estaticamente e não contém marcadores comuns de chaves de API. Isso não elimina credenciais eventualmente presentes em outros arquivos privados.
- Áudio enviado a serviços externos de TTS deve ser conteúdo próprio ou autorizado. Não envie dados pessoais ou vozes de terceiros sem consentimento e base legal.
- `.gitignore` exclui `.env`, credenciais locais e mídia gerada. Confira `git status` antes de fazer commit de novos renders.
- A auditoria de frames e a checagem de notebook são verificações estáticas; não garantem qualidade visual nem isolam o código Blender/Colab.

Antes de publicar: execute o workflow, teste render curto em ambiente local/Colab e confirme que somente assets e roteiros autorizados entram no repositório.
