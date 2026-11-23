# Kit: série 3D por código (Blender + Python)

1. Abra o projeto no OpenCode/DeepSeek com esta pasta como raiz.
2. Cole o conteúdo de `PROMPT.md` como instrução inicial (ou salve como AGENTS.md).
3. Para cada episódio crie `episodios/ep01/input/` e coloque:
   - `narracao.mp3` (ElevenLabs)
   - `texto.txt` (texto exato da voz)
   - `tema.txt` (só no 1º episódio: a premissa)
   - `escolha.txt` (eps 2+: a opção que ganhou)
4. Diga ao agente: "Faça o episódio ep01".
5. O vídeo sai em `episodios/ep01/saida/episodio.mp4`.

`episodios/exemplo/` tem um mini-episódio de 5 s já renderizado (saida/episodio.mp4) para ver o resultado do motor.
Testado: Blender 5.0.1 via pip (`bpy`), Python 3.11, render Cycles em CPU.
