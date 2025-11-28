# Bot Telegram - Criar Links de Convite

Bot simples para criar links de convite para canais/grupos onde o bot é administrador.

## Configuração

1. Instale as dependências:
```bash
pip install -r requirements.txt
```

2. Crie um bot no Telegram:
   - Fale com @BotFather
   - Use /newbot e siga as instruções
   - Copie o token do bot

3. Configure o arquivo `.env`:
   - Substitua `YOUR_BOT_TOKEN_HERE` pelo token do seu bot

4. Execute o bot:
```bash
python bot.py
```

## Comandos

- `/start` - Iniciar o bot
- `/criarlink` - Criar link de convite para o chat atual
- `/help` - Mostrar comandos disponíveis

## Importante

O bot precisa ser administrador no canal/grupo para criar links de convite.
