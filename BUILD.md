# Protótipo Android 0.1

O APK de teste inclui a ROM enviada. Use apenas no seu aparelho. A chave de teste é temporária e muda a cada build, então desinstale a versão anterior antes de instalar outra.

No Android 7 ou superior com suporte a arm64-v8a, abra FireRed • Diálogo. Confira as duas linhas iniciais e toque em Avançar para ler a resposta. Repetir volta ao início. O marcador FA do GBA é tratado como troca de página nesta demonstração. O aplicativo usa fontes do sistema e lê um trecho fixo da tradução. Não executa scripts ou a lógica do jogo.

## Compilação no Linux x86_64

Use Java 21, zip, Bash e as ferramentas abaixo extraídas em TOOLS_DIR (padrão /tmp/build).

- Android Build Tools 35 (build-tools_r35_linux.zip extraído em android-15)
- Android SDK Platform 35 (android-35/android.jar)
- NDK r27c (android-ndk-r27c)
- Eclipse ECJ 3.38.0 como ecj.jar

Na raiz do código, execute:

    g++ -std=c++17 native/dialog.cpp -o /tmp/dialog
    /tmp/dialog "/caminho/rom.gba"
    bash build.sh "/caminho/rom.gba"

O resultado será FireRed.apk. O teste de host verifica o texto, a rejeição de entrada truncada, checksum errado e o limite de saída. O arquivo README.md registra a análise anterior ao protótipo.
