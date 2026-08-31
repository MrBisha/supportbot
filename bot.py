# ============================================================
# SUPPORT VERIFICATION BOT
# Python 3.12
# disnake
#
# Установка:
# pip install disnake
#
# Команды:
# /verif
# ============================================================

import os
import datetime
import disnake
from disnake.ext import commands

# ============================================================
# ТОКЕН (из переменных окружения)
# ============================================================

TOKEN = os.getenv("DISCORD_TOKEN", "")

# ============================================================
# ТАБЛИЦА НАСТРОЕК (ЗАПОЛНИТЕ ID)
# ============================================================

# Роль, которая имеет право использовать команду /verif (Саппорты / Верификаторы)
SUPPORT_ROLE_ID = 1542961183500533890  

# Роли, которые выдаются при верификации
ROLE_MALE = 1542961259027103835        # Роль Мужчины
ROLE_FEMALE = 1542961258381443243      # Роль Девушки
ROLE_DENIED = 1542961240765366376      # Роль Недопуска
ROLE_VERIFY = 1542961240077369466      # Роль Ожидание верификации (снимается)

# Роль саппортов, которую бот будет ПИНГОВАТЬ при вызове в канал
SUPPORT_PING_ROLE_ID = 1542961183500533890  

# Канал, в который бот будет отправлять уведомления о том, что юзер зашел в канал без саппортов
SUPPORT_ALERTS_CHANNEL_ID = 1542961420004491264  

# Канал для логов верификации
LOGS_CHANNEL_ID = 1542961627660292229

# Список каналов, за которыми бот должен следить (например, "Ожидание верификации" или "Приемная")
WATCH_CHANNELS_IDS = [
    1542961427520819310, 
    1542961429047549983, 
    1542961430473474238, 
    1542961431648010330, 
    1542961432797122663
]

# ============================================================
# БОТ
# ============================================================

intents = disnake.Intents.default()
intents.guilds = True
intents.members = True
intents.voice_states = True

bot = commands.InteractionBot(intents=intents)

# ============================================================
# ФУНКЦИЯ ДЛЯ ОТПРАВКИ ЛОГА
# ============================================================

async def send_log(guild: disnake.Guild, moderator: disnake.Member, target: disnake.Member, role: str, voice_channel: str = None):
    logs_channel = guild.get_channel(LOGS_CHANNEL_ID)
    if not logs_channel:
        return
    
    embed = disnake.Embed(
        title="📋 Лог верификации",
        color=disnake.Color.blurple(),
        timestamp=disnake.utils.utcnow()
    )
    
    embed.add_field(name="Модератор", value=f"{moderator.mention} ({moderator.name})", inline=True)
    embed.add_field(name="Пользователь", value=f"{target.mention} ({target.name})", inline=True)
    embed.add_field(name="ID пользователя", value=f"`{target.id}`", inline=True)
    embed.add_field(name="Выдана роль", value=role, inline=True)
    
    if voice_channel:
        embed.add_field(name="Голосовой канал", value=voice_channel, inline=True)
    
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.set_footer(text=f"Верификатор: {moderator.name}")
    
    await logs_channel.send(embed=embed)

# ============================================================
# ПРОВЕРКА ПРАВ
# ============================================================

def is_support(interaction: disnake.ApplicationCommandInteraction) -> bool:
    if not interaction.guild:
        return False
    return any(role.id == SUPPORT_ROLE_ID for role in interaction.author.roles) or interaction.author.guild_permissions.administrator

# ============================================================
# МОДАЛЬНОЕ ОКНО ДЛЯ НЕДОПУСКА
# ============================================================

class DenyModal(disnake.ui.Modal):
    def __init__(self, target_member: disnake.Member):
        self.target_member = target_member
        
        components = [
            disnake.ui.TextInput(
                label="Срок недопуска",
                custom_id="duration",
                placeholder="Например: 3 дня, 1 неделя, навсегда",
                style=disnake.TextInputStyle.short,
                required=True
            ),
            disnake.ui.TextInput(
                label="Причина",
                custom_id="reason",
                placeholder="Укажите подробную причину недопуска...",
                style=disnake.TextInputStyle.paragraph,
                required=True
            )
        ]
        
        super().__init__(
            title="Оформление Недопуска",
            custom_id="deny_modal",
            components=components
        )

    async def callback(self, interaction: disnake.ModalInteraction):
        duration = interaction.text_values["duration"]
        reason = interaction.text_values["reason"]
        
        await interaction.response.defer(ephemeral=True)
        
        guild = interaction.guild
        role_denied = guild.get_role(ROLE_DENIED)
        role_verify = guild.get_role(ROLE_VERIFY)
        
        if role_denied:
            bot_member = guild.me
            if bot_member and role_denied >= bot_member.top_role:
                await interaction.followup.send(
                    "Роль недопуска находится выше или на уровне роли бота! Переместите роль бота выше.",
                    ephemeral=True
                )
                return
            
            # Снимаем все роли
            roles_to_remove = [
                guild.get_role(ROLE_MALE), 
                guild.get_role(ROLE_FEMALE),
                guild.get_role(ROLE_VERIFY)
            ]
            roles_to_remove = [r for r in roles_to_remove if r in self.target_member.roles]
            
            if roles_to_remove:
                await self.target_member.remove_roles(*roles_to_remove)
            
            await self.target_member.add_roles(role_denied, reason=f"Недопуск от {interaction.author}")
            
            # Отправляем лог
            voice_channel = None
            if self.target_member.voice and self.target_member.voice.channel:
                voice_channel = self.target_member.voice.channel.mention
            
            await send_log(
                guild,
                interaction.author,
                self.target_member,
                f"Недопуск (срок: {duration})",
                voice_channel
            )
            
            # Уведомление в ЛС пользователю
            try:
                embed_dm = disnake.Embed(
                    title="Вам выдан недопуск",
                    description=f"Вы получили ограничение на сервере **{guild.name}**.",
                    color=disnake.Color.red()
                )
                embed_dm.add_field(name="Срок", value=duration, inline=True)
                embed_dm.add_field(name="Верификатор", value=interaction.author.name, inline=True)
                embed_dm.add_field(name="Причина", value=reason, inline=False)
                await self.target_member.send(embed=embed_dm)
            except:
                pass
            
            await interaction.followup.send(f"Пользователю {self.target_member.mention} успешно выдан **Недопуск** на срок `{duration}`.")
        else:
            await interaction.followup.send("Роль недопуска не найдена на сервере! Проверьте ID таблицы.", ephemeral=True)

# ============================================================
# ВЫПАДАЮЩЕЕ МЕНЮ ДЛЯ ВЫБОРА РОЛИ
# ============================================================

class VerificationSelect(disnake.ui.Select):
    def __init__(self, target_member: disnake.Member):
        self.target_member = target_member
        
        options = [
            disnake.SelectOption(label="Мужчина", description="Выдать роль мужчины", emoji="👨", value="male"),
            disnake.SelectOption(label="Девушка", description="Выдать роль девушки", emoji="👩", value="female"),
            disnake.SelectOption(label="Недопуск", description="Выдать роль недопуска с указанием причины", emoji="❌", value="deny")
        ]
        
        super().__init__(
            placeholder="Выберите вердикт для пользователя...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="verification_select"
        )

    async def callback(self, interaction: disnake.MessageInteraction):
        guild = interaction.guild
        
        bot_member = guild.me
        if not bot_member:
            await interaction.response.send_message("Ошибка: не удалось определить бота на сервере.", ephemeral=True)
            return
        
        role_verify = guild.get_role(ROLE_VERIFY)
        
        if self.values[0] == "male":
            await interaction.response.defer(ephemeral=True)
            role = guild.get_role(ROLE_MALE)
            if role:
                if role >= bot_member.top_role:
                    await interaction.followup.send(
                        "Роль Мужчины находится выше роли бота! Переместите роль бота выше в иерархии.",
                        ephemeral=True
                    )
                    return
                
                # Снимаем роль ожидания верификации, если есть
                if role_verify and role_verify in self.target_member.roles:
                    await self.target_member.remove_roles(role_verify)
                
                await self.target_member.add_roles(role)
                
                # Снимаем другие роли
                for r_id in [ROLE_FEMALE, ROLE_DENIED]:
                    r = guild.get_role(r_id)
                    if r in self.target_member.roles:
                        await self.target_member.remove_roles(r)
                
                # Отправляем лог
                voice_channel = None
                if self.target_member.voice and self.target_member.voice.channel:
                    voice_channel = self.target_member.voice.channel.mention
                
                await send_log(
                    guild,
                    interaction.author,
                    self.target_member,
                    "Мужчина",
                    voice_channel
                )
                
                await interaction.followup.send(f"Пользователю {self.target_member.mention} выдана роль **Мужчина**.")
            else:
                await interaction.followup.send("Роль Мужчины не найдена. Проверьте ID.", ephemeral=True)

        elif self.values[0] == "female":
            await interaction.response.defer(ephemeral=True)
            role = guild.get_role(ROLE_FEMALE)
            if role:
                if role >= bot_member.top_role:
                    await interaction.followup.send(
                        "Роль Девушки находится выше роли бота! Переместите роль бота выше в иерархии.",
                        ephemeral=True
                    )
                    return
                
                # Снимаем роль ожидания верификации, если есть
                if role_verify and role_verify in self.target_member.roles:
                    await self.target_member.remove_roles(role_verify)
                
                await self.target_member.add_roles(role)
                
                # Снимаем другие роли
                for r_id in [ROLE_MALE, ROLE_DENIED]:
                    r = guild.get_role(r_id)
                    if r in self.target_member.roles:
                        await self.target_member.remove_roles(r)
                
                # Отправляем лог
                voice_channel = None
                if self.target_member.voice and self.target_member.voice.channel:
                    voice_channel = self.target_member.voice.channel.mention
                
                await send_log(
                    guild,
                    interaction.author,
                    self.target_member,
                    "Девушка",
                    voice_channel
                )
                
                await interaction.followup.send(f"Пользователю {self.target_member.mention} выдана роль **Девушка**.")
            else:
                await interaction.followup.send("Роль Девушки не найдена. Проверьте ID.", ephemeral=True)

        elif self.values[0] == "deny":
            await interaction.response.send_modal(DenyModal(self.target_member))

# ============================================================
# ПАНЕЛЬ ВЕРИФИКАЦИИ
# ============================================================

class VerificationView(disnake.ui.View):
    def __init__(self, target_member: disnake.Member):
        super().__init__(timeout=60)
        self.add_item(VerificationSelect(target_member))

# ============================================================
# КОМАНДА /VERIF
# ============================================================

@bot.slash_command(name="verif", description="Открыть меню верификации для пользователя")
async def verif_cmd(
    interaction: disnake.ApplicationCommandInteraction,
    member: disnake.Member
):
    # Проверка прав
    if not is_support(interaction):
        await interaction.response.send_message(
            "У вас нет роли саппорта для использования этой команды.",
            ephemeral=True
        )
        return
    
    embed = disnake.Embed(
        title="Меню верификации",
        description=f"Выберите соответствующий статус для пользователя {member.mention} ({member.name}).",
        color=disnake.Color.blurple()
    )
    embed.set_footer(text=f"Верификатор: {interaction.author.name}")
    
    await interaction.response.send_message(
        embed=embed,
        view=VerificationView(member),
        ephemeral=True
    )

# ============================================================
# ОТСЛЕЖИВАНИЕ ЗАХОДА В ГОЛОСОВЫЕ КАНАЛЫ
# ============================================================

@bot.event
async def on_voice_state_update(
    member: disnake.Member,
    before: disnake.VoiceState,
    after: disnake.VoiceState
):
    if after.channel and after.channel.id in WATCH_CHANNELS_IDS:
        if before.channel != after.channel:
            channel = after.channel
            guild = member.guild
            
            supports_in_channel = 0
            for m in channel.members:
                if any(role.id == SUPPORT_ROLE_ID for role in m.roles):
                    supports_in_channel += 1
            
            if supports_in_channel == 0:
                alert_channel = guild.get_channel(SUPPORT_ALERTS_CHANNEL_ID)
                ping_role = guild.get_role(SUPPORT_PING_ROLE_ID)
                
                if alert_channel:
                    embed = disnake.Embed(
                        title="Нужен саппорт в комнату!",
                        description=f"Пользователь {member.mention} зашёл в голосовой канал {channel.mention}, где сейчас **нет саппортов**!",
                        color=disnake.Color.dark_red(),
                        timestamp=disnake.utils.utcnow()
                    )
                    embed.set_thumbnail(url=member.display_avatar.url)
                    
                    ping_text = ping_role.mention if ping_role else "@Саппорты"
                    await alert_channel.send(content=ping_text, embed=embed)

# ============================================================
# СОБЫТИЯ
# ============================================================

@bot.event
async def on_ready():
    print("=" * 50)
    print(f"Бот: {bot.user}")
    print(f"ID: {bot.user.id}")
    print(f"Серверов: {len(bot.guilds)}")
    print("Support Bot: ONLINE")
    print("=" * 50)
    
    try:
        await bot.sync_commands()
        print("Команды синхронизированы!")
    except Exception as e:
        print(f"Ошибка синхронизации: {e}")

# ============================================================
# ОБРАБОТКА ОШИБОК
# ============================================================

@bot.event
async def on_slash_command_error(interaction, error):
    print(f"[COMMAND ERROR] {repr(error)}")
    
    try:
        if interaction.response.is_done():
            await interaction.followup.send("Произошла ошибка.", ephemeral=True)
        else:
            await interaction.response.send_message("Произошла ошибка.", ephemeral=True)
    except:
        pass

# ============================================================
# ЗАПУСК
# ============================================================

if not TOKEN:
    raise RuntimeError("Токен не найден! Установите переменную окружения DISCORD_TOKEN")

bot.run(TOKEN)