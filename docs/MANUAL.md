# Manual do Usuário — Editor de Reels

Guia rápido com o passo a passo completo para editar, revisar e exportar Reels em massa.

![Tela principal do Editor de Reels](img/01-tela-principal.png)

---

## 1. Instalar e abrir

1. Tenha o **Python 3.11+** e o **ffmpeg** instalados no Windows (ou use o executável `EditorReels.exe` gerado pelo build).
2. Dê duplo clique em **`start.bat`** na pasta do projeto.
   - Na primeira execução, o `start.bat` cria automaticamente o ambiente virtual `.venv`, instala as dependências do `requirements.txt` e abre o aplicativo.
3. Também é possível abrir um projeto direto pela linha de comando:
   ```bat
   python app.py edicoes\projeto.reelsproj
   ```

---

## 2. Adicionar e remover Reels e fotos

![Listas de Reels, filtros e fotos](img/02-listas-e-filtro.png)

- **Adicionar vídeos e fotos**: clique em **+ Adicionar** acima das listas **Reels originais** e **Fotos novas da modelo**, ou simplesmente **arraste e solte** os arquivos (ou pastas) direto na janela.
- **Escolher uma foto específica**: dê **duplo clique** numa foto da lista à esquerda para fixá-la no Reels selecionado, ou use **Escolher foto…** no painel da direita.
- **Remover um ou vários itens**: selecione um item (ou use `Ctrl` / `Shift` + clique para vários) e aperte a tecla **Delete**, clique no botão **Remover** ou clique com o **botão direito → Remover**. Os arquivos originais do computador não são apagados.

---

## 3. Abrir um projeto pronto (`.reelsproj`) e recarregar sozinho

- Vá no menu **Arquivo → Importar projeto…** (`Ctrl+O`) e selecione um arquivo `.reelsproj` (por exemplo, `edicoes/projeto.reelsproj`).
- Você também pode **arrastar e soltar** o arquivo `.reelsproj` direto na janela.
- Todos os Reels, fotos atribuídas, cortes, caixas de texto, frases, emojis originais, marcas de revisado (`✓`) e notas são carregados imediatamente, sem precisar rodar o OCR novamente.
- **Recarregamento automático (`git pull`)**: enquanto um projeto está aberto, o app monitora o arquivo `.reelsproj`. Sempre que ele for atualizado no disco (por exemplo, depois de um `git pull`), o app recarrega automaticamente mantendo o mesmo Reels selecionado e avisa na barra inferior: *"Projeto atualizado (git pull)"*. Se você tiver edições não salvas, o app pergunta antes de recarregar.

---

## 4. Conferir e editar cada Reels

![Prévia Original e Resultado lado a lado](img/04-previa-e-linha-do-tempo.png)

![Painel de frase, emojis e revisão](img/03-painel-frase-e-revisao.png)

- **Frase copiada (caixa editável)**: no modo **Copiar a frase do Reels original**, o texto lido aparece na caixa editável à direita. Corrija qualquer letra ou pontuação e a prévia **Resultado** atualiza na hora.
- **Botão 😀 Emojis**: abre o seletor de emojis por categoria para inserir no texto (também funciona o atalho `Win + .` do Windows).
- **Ler de novo** (`Ctrl+R`): executa o OCR novamente nas caixas marcadas (útil se você ajustou as caixas no quadro **Original**).
- **Marcar imagem**: use quando o Reels tiver um print, figurinha ou foto sobreposta ao vídeo. Ligue o botão **Marcar imagem** e arraste em volta da figura no quadro **Original** — essa região será copiada inteira do original. (Clique com o botão direito sobre qualquer caixa para apagá-la.)
- **Revisão rápida pelo teclado**:
  - `Ctrl + →` / `Ctrl + ←`: próximo / anterior Reels.
  - `Ctrl + Enter`: marca o Reels atual como revisado (`✓`) e avança para o próximo.
  - `Ctrl + R`: lê a frase de novo.
  - Use o **filtro** acima da lista (*Todos*, *Não revisados*, *Revisados*, *Sem frase*) e o campo de **Notas da revisão** abaixo da frase. O contador na barra inferior mostra o progresso (ex.: *37 de 103 revisados*).

---

## 5. Emojis de iPhone

- Quando a frase original do Reels contém emojis, o app recorta o desenho original do vídeo (estilo iPhone) e guarda junto ao layout do projeto.
- Ao editar o texto na caixa editável, esse recorte é preservado e **colado na foto nova** na posição correta, mantendo o visual original do Reels.
- Emojis novos adicionados pelo botão **😀 Emojis** ou por `Win + .` são desenhados usando a fonte de emojis coloridos do Windows (*Segoe UI Emoji*).

---

## 6. Exportar projeto e gerar os vídeos

- **Salvar o projeto**: use **Arquivo → Exportar projeto…** (`Ctrl+S`) ou **Arquivo → Exportar projeto como…** (`Ctrl+Shift+S`). As edições de corte, frase, foto, marca de revisado (`✓`) e notas ficam salvas no arquivo `.reelsproj` com caminhos relativos (pronto para `git commit` e `git push`).
- **Gerar os vídeos finais**:
  1. Confira a **Pasta de saída** na barra lateral esquerda (e clique em **Abrir pasta** depois de concluir).
  2. Mantenha **Limpar metadados** marcado para remover EXIF, GPS e tags de software dos vídeos exportados.
  3. Clique no botão azul **Gerar X vídeos** no canto inferior direito.

---

## 7. Problemas comuns

- **OCR lendo palavras sem acento (ex.: `voce` em vez de `você`)**:
  - O reconhecimento nativo do Windows precisa do pacote de idioma **Português (Brasil)** instalado. Vá em **Configurações do Windows → Hora e idioma → Idioma e região → Adicionar um idioma → Português (Brasil)** e reinicie o app.
- **`ffmpeg` ou `ffprobe` não encontrado**:
  - Instale o FFmpeg no Windows (por exemplo, `winget install Gyan.FFmpeg` no terminal) e reabra o aplicativo, ou coloque `ffmpeg.exe` e `ffprobe.exe` na mesma pasta do `EditorReels.exe`.
- **Frase não detectada automaticamente**:
  - Arraste o mouse diretamente sobre o quadro **Original** em volta da frase para criar a caixa manualmente e clique em **Ler de novo** (`Ctrl+R`).
