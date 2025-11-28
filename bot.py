import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, ChatMemberHandler
from telegram.error import TelegramError
import os
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot token from environment variable
BOT_TOKEN = os.getenv('BOT_TOKEN')

# File to store chat data
CHATS_FILE = 'admin_chats.json'

def load_admin_chats():
    """Load admin chats from file."""
    try:
        if os.path.exists(CHATS_FILE):
            with open(CHATS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Erro ao carregar chats: {e}")
    return []

def save_admin_chats(chats):
    """Save admin chats to file."""
    try:
        with open(CHATS_FILE, 'w', encoding='utf-8') as f:
            json.dump(chats, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Erro ao salvar chats: {e}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /start is issued."""
    await update.message.reply_text(
        'Olá! Use /criarlinks para gerar links de convite de todos os canais/grupos onde sou administrador.'
    )

async def track_chats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Track when bot is added/removed as admin in chats."""
    try:
        result = update.my_chat_member
        chat = update.effective_chat
        
        if result.new_chat_member.user.id == context.bot.id:
            # Bot's status changed
            old_status = result.old_chat_member.status
            new_status = result.new_chat_member.status
            
            # Load existing chats
            admin_chats = load_admin_chats()
            chat_ids = [chat_info['id'] for chat_info in admin_chats]
            
            if new_status in ['administrator', 'creator']:
                # Bot became admin
                if chat.id not in chat_ids:
                    chat_info = {
                        'id': chat.id,
                        'title': chat.title or chat.first_name or "Chat sem nome",
                        'type': chat.type,
                        'username': chat.username
                    }
                    admin_chats.append(chat_info)
                    save_admin_chats(admin_chats)
                    
                    logger.info(f"Bot adicionado como admin em: {chat_info['title']} ({chat.id})")
                    
                    # Try to send confirmation message
                    try:
                        chat_type = "Canal" if chat.type == "channel" else "Grupo"
                        await context.bot.send_message(
                            chat_id=chat.id,
                            text=f"✅ **Detectado automaticamente!**\n\n"
                                 f"📝 **{chat_info['title']}** foi adicionado à lista de {chat_type.lower()}s.\n\n"
                                 f"💬 Use `/criarlinks` no privado comigo para gerar links de convite.",
                            parse_mode='Markdown'
                        )
                    except:
                        # If can't send message (no permission), just log
                        logger.info(f"Não foi possível enviar mensagem de confirmação para {chat.id}")
                        
            elif old_status in ['administrator', 'creator'] and new_status not in ['administrator', 'creator']:
                # Bot is no longer admin
                if chat.id in chat_ids:
                    admin_chats = [chat_info for chat_info in admin_chats if chat_info['id'] != chat.id]
                    save_admin_chats(admin_chats)
                    
                    logger.info(f"Bot removido como admin de: {chat.title} ({chat.id})")
                    
    except Exception as e:
        logger.error(f"Erro ao rastrear mudanças de chat: {e}")

async def criar_links(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Create invite links for all chats where the bot is admin."""
    try:
        # Check if command was sent in private chat
        if update.effective_chat.type != 'private':
            await update.message.reply_text(
                "❌ Este comando só funciona em chat privado comigo."
            )
            return
        
        await update.message.reply_text("🔄 Buscando canais/grupos onde sou administrador...")
        
        # Load admin chats from file
        admin_chats = load_admin_chats()
        
        if not admin_chats:
            await update.message.reply_text(
                "📝 Nenhum canal/grupo encontrado onde sou administrador.\n\n"
                "💡 **Como resolver:**\n"
                "1. Me adicione como administrador nos seus canais/grupos\n"
                "2. Eu detectarei automaticamente quando for adicionado\n"
                "3. Depois use /criarlinks aqui no privado\n\n"
                "🤖 **Detecção automática ativada!** Não precisa mais usar `/addchat`"
            )
            return
        
        links_created = []
        invalid_chats = []
        
        for chat_info in admin_chats:
            try:
                chat_id = chat_info['id']
                
                # Verify if bot is still admin
                bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
                
                if bot_member.status in ['administrator', 'creator']:
                    # Create invite link
                    invite_link = await context.bot.create_chat_invite_link(chat_id)
                    
                    # Get updated chat info
                    chat = await context.bot.get_chat(chat_id)
                    chat_name = chat.title or chat.first_name or "Chat sem nome"
                    chat_type = "Canal" if chat.type == "channel" else "Grupo"
                    
                    links_created.append({
                        'name': chat_name,
                        'type': chat_type,
                        'link': invite_link.invite_link
                    })
                else:
                    invalid_chats.append(chat_info)
                    
            except Exception as e:
                logger.error(f"Erro ao processar chat {chat_info.get('id')}: {e}")
                invalid_chats.append(chat_info)
                continue
        
        # Remove invalid chats from storage
        if invalid_chats:
            valid_chats = [chat for chat in admin_chats if chat not in invalid_chats]
            save_admin_chats(valid_chats)
        
        if not links_created:
            await update.message.reply_text(
                "❌ Não foi possível criar links para nenhum canal/grupo.\n\n"
                "🔍 **Possíveis motivos:**\n"
                "• Não sou mais administrador nos chats\n"
                "• Os chats foram removidos\n"
                "• Não tenho permissão para criar links\n\n"
                "💡 **Solução:** Use `/addchat` novamente nos canais/grupos onde sou admin"
            )
            return
        
        # Format the response
        response = "✅ **Links de convite criados:**\n\n"
        
        for i, link_info in enumerate(links_created, 1):
            response += (
                f"**{i}. {link_info['name']}** ({link_info['type']})\n"
                f"🔗 `{link_info['link']}`\n\n"
            )
        
        response += f"📊 Total: {len(links_created)} link(s) criado(s)"
        
        # Split long messages if needed
        if len(response) > 4000:
            # Send in chunks
            parts = []
            current_part = "✅ **Links de convite criados:**\n\n"
            
            for i, link_info in enumerate(links_created, 1):
                link_text = (
                    f"**{i}. {link_info['name']}** ({link_info['type']})\n"
                    f"🔗 `{link_info['link']}`\n\n"
                )
                
                if len(current_part + link_text) > 4000:
                    parts.append(current_part)
                    current_part = link_text
                else:
                    current_part += link_text
            
            if current_part:
                current_part += f"📊 Total: {len(links_created)} link(s) criado(s)"
                parts.append(current_part)
            
            for part in parts:
                await update.message.reply_text(part, parse_mode='Markdown')
        else:
            await update.message.reply_text(response, parse_mode='Markdown')
        
    except Exception as e:
        logger.error(f"Erro inesperado: {e}")
        await update.message.reply_text(
            "❌ Ocorreu um erro inesperado. Tente novamente mais tarde."
        )

async def add_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add current chat to admin chats list (manual fallback)."""
    try:
        chat_id = update.effective_chat.id
        
        # Don't add private chats
        if update.effective_chat.type == 'private':
            await update.message.reply_text(
                "❌ Este comando não funciona em chat privado.\n\n"
                "💡 **Novo:** Agora eu detecto automaticamente quando sou adicionado como admin!\n"
                "Apenas me adicione como administrador nos canais/grupos."
            )
            return
        
        # Check if bot is admin
        bot_member = await context.bot.get_chat_member(chat_id, context.bot.id)
        
        if not bot_member.status in ['administrator', 'creator']:
            await update.message.reply_text(
                "❌ Preciso ser administrador neste chat para criar links de convite.\n\n"
                "🔧 **Como resolver:**\n"
                "1. Vá nas configurações do chat\n"
                "2. Adicione-me como administrador\n"
                "3. Eu detectarei automaticamente!"
            )
            return
        
        # Load existing chats
        admin_chats = load_admin_chats()
        
        # Check if chat is already added
        chat_ids = [chat['id'] for chat in admin_chats]
        
        if chat_id not in chat_ids:
            chat_info = {
                'id': chat_id,
                'title': update.effective_chat.title or update.effective_chat.first_name,
                'type': update.effective_chat.type,
                'username': update.effective_chat.username
            }
            admin_chats.append(chat_info)
            save_admin_chats(admin_chats)
            
            await update.message.reply_text(
                f"✅ **Chat adicionado manualmente!**\n\n"
                f"📝 **Nome:** {chat_info['title']}\n"
                f"🔖 **Tipo:** {'Canal' if chat_info['type'] == 'channel' else 'Grupo'}\n\n"
                f"💬 Agora você pode usar `/criarlinks` no privado comigo.\n\n"
                f"🤖 **Nota:** A partir de agora, detectarei automaticamente quando for adicionado como admin!"
            )
        else:
            await update.message.reply_text(
                "ℹ️ **Este chat já está na lista!**\n\n"
                "📋 Use `/criarlinks` no privado comigo para gerar os links."
            )
            
    except Exception as e:
        logger.error(f"Erro ao adicionar chat: {e}")
        await update.message.reply_text(
            "❌ Erro ao adicionar chat. Verifique minhas permissões e tente novamente."
        )

async def scan_chats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Manually scan for chats where bot is admin (fallback method)."""
    try:
        if update.effective_chat.type != 'private':
            await update.message.reply_text(
                "❌ Este comando só funciona em chat privado comigo."
            )
            return
        
        await update.message.reply_text(
            "🔄 **Escaneando chats...**\n\n"
            "⚠️ **Limitação:** Devido às restrições do Telegram, só posso detectar chats onde:\n"
            "• Fui adicionado recentemente como admin\n"
            "• Alguém usou `/addchat` manualmente\n\n"
            "💡 **Recomendação:** Use `/addchat` nos canais/grupos se a detecção automática falhar."
        )
        
    except Exception as e:
        logger.error(f"Erro ao escanear chats: {e}")
        await update.message.reply_text(
            "❌ Erro ao escanear chats."
        )

async def list_chats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all chats where the bot is admin."""
    try:
        if update.effective_chat.type != 'private':
            await update.message.reply_text(
                "❌ Este comando só funciona em chat privado comigo."
            )
            return

        admin_chats = load_admin_chats()
        if not admin_chats:
            await update.message.reply_text(
                "📝 Nenhum canal/grupo registrado onde sou administrador."
            )
            return

        response = "📋 **Canais/Grupos registrados:**\n\n"
        for i, chat in enumerate(admin_chats, 1):
            chat_type = "Canal" if chat['type'] == "channel" else "Grupo"
            response += f"{i}. {chat.get('title', 'Sem nome')} ({chat_type})\n"
        response += f"\nTotal: {len(admin_chats)}"

        await update.message.reply_text(response, parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Erro ao listar chats: {e}")
        await update.message.reply_text(
            "❌ Erro ao listar chats."
        )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message with help information."""
    help_text = """
🤖 **Comandos disponíveis:**

**No chat privado:**
/start - Iniciar o bot
/criarlinks - Criar links de convite para todos os canais/grupos
/listchats - Ver lista de canais/grupos registrados
/help - Mostrar esta mensagem de ajuda

**Nos canais/grupos (opcional):**
/addchat - Adicionar este chat manualmente (fallback)

⚠️ **Como usar:**
1. Me adicione como administrador nos seus canais/grupos
2. ✨ **Novo:** Eu detectarei automaticamente!
3. Use /criarlinks no privado para gerar links

💡 **Dicas:**
• Use /listchats para ver todos os chats registrados
• Use /addchat apenas se a detecção automática falhar
• Certifique-se de que tenho permissão para "Convidar usuários"
    """
    await update.message.reply_text(help_text, parse_mode='Markdown')

def main() -> None:
    """Start the bot."""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN não encontrado! Verifique o arquivo .env")
        return
    
    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Register handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("criarlinks", criar_links))
    application.add_handler(CommandHandler("addchat", add_chat))  # Fallback manual
    application.add_handler(CommandHandler("listchats", list_chats))
    application.add_handler(CommandHandler("scanchats", scan_chats))  # Manual scan
    application.add_handler(CommandHandler("help", help_command))
    
    # Add chat member handler for automatic detection
    application.add_handler(ChatMemberHandler(track_chats, ChatMemberHandler.MY_CHAT_MEMBER))
    
    # Run the bot
    logger.info("Bot iniciado com detecção automática!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
