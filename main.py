import os
import asyncio
from flask import Flask
import nextcord
from nextcord import slash_command, SlashOption, Embed, Color
from nextcord.ext import commands
import threading
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime, timedelta
import dotenv

# Load environment variables
dotenv.load_dotenv()

# Flask app for keeping bot alive
flask_app = Flask(__name__)

@flask_app.route('/')
def home():
    return "Urban City Roleplay Bot is running!"

@flask_app.route('/health')
def health():
    return "OK", 200

def run_flask():
    port = int(os.getenv('PORT', 8080))
    flask_app.run(host='0.0.0.0', port=port)

# Start Flask in a separate thread
flask_thread = threading.Thread(target=run_flask, daemon=True)
flask_thread.start()

# Discord Bot Setup
intents = nextcord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
scheduler = AsyncIOScheduler()

# Your server's guild ID
GUILD_ID = 1476405945067245759

# Store scheduled jobs
scheduled_jobs = {}

@bot.event
async def on_ready():
    print(f'Bot is logged in as {bot.user}')
    
    # Start the scheduler
    scheduler.start()
    print("Scheduler started")
    print("Slash commands should be available now!")

def parse_hex_color(hex_code: str):
    """Parse hex color string to Discord Color"""
    hex_code = hex_code.strip('#')
    try:
        color_int = int(hex_code, 16)
        return Color(value=color_int)
    except ValueError:
        return Color.default()

async def send_scheduled_embed(job_id, channel_id, color, image1, text2, image3):
    """Send the scheduled embed"""
    channel = bot.get_channel(int(channel_id))
    if channel:
        embed = Embed(color=color)
        if image1:
            embed.set_image(url=image1)
        if text2:
            embed.description = text2
        if image3:
            embed.set_thumbnail(url=image3)
        
        await channel.send(embed=embed)
        print(f"Scheduled message sent to channel {channel_id}")
    
    # Remove job from storage
    if job_id in scheduled_jobs:
        del scheduled_jobs[job_id]

@slash_command(name="sendembed", description="Send a custom embed message", guild_ids=[GUILD_ID])
async def sendembed(
    interaction: nextcord.Interaction,
    sidebar_color: str = SlashOption(description="Hex color code (e.g., #FF5733)", required=True),
    image_embed_1: str = SlashOption(description="Image URL for main embed", required=False),
    text_embed_2: str = SlashOption(description="Text content for embed", required=False),
    image_embed_3: str = SlashOption(description="Thumbnail image URL", required=False),
    channel: nextcord.TextChannel = SlashOption(description="Target channel", required=False),
    time: str = SlashOption(description="Time to send (HH:MM:SS or YYYY-MM-DD HH:MM:SS)", required=False)
):
    """Send a custom embed with optional scheduled time"""
    
    # Parse the color
    color = parse_hex_color(sidebar_color)
    
    # If no channel specified, use the current channel
    target_channel = channel or interaction.channel
    
    # If no time provided, send immediately
    if not time:
        embed = Embed(color=color)
        
        if image_embed_1:
            embed.set_image(url=image_embed_1)
        
        if text_embed_2:
            embed.description = text_embed_2
        
        if image_embed_3:
            embed.set_thumbnail(url=image_embed_3)
        
        await target_channel.send(embed=embed)
        await interaction.response.send_message(f"Embed sent to {target_channel.mention}!", ephemeral=True)
        return
    
    # Parse time - expected format: YYYY-MM-DD HH:MM:SS or HH:MM:SS (today)
    try:
        # Try full datetime format
        try:
            scheduled_time = datetime.strptime(time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            # Try time only (today)
            time_only = datetime.strptime(time, "%H:%M:%S")
            scheduled_time = datetime.now().replace(
                hour=time_only.hour,
                minute=time_only.minute,
                second=time_only.second,
                microsecond=0
            )
            # If the time has passed today, schedule for tomorrow
            if scheduled_time < datetime.now():
                scheduled_time += timedelta(days=1)
        
        # Generate unique job ID
        job_id = f"embed_{interaction.id}"
        
        # Calculate delay
        delay = (scheduled_time - datetime.now()).total_seconds()
        
        if delay <= 0:
            await interaction.response.send_message("The specified time has already passed!", ephemeral=True)
            return
        
        # Schedule the job
        scheduler.add_job(
            send_scheduled_embed,
            'date',
            run_date=scheduled_time,
            args=[job_id, str(target_channel.id), color, image_embed_1, text_embed_2, image_embed_3]
        )
        
        scheduled_jobs[job_id] = {
            'channel': target_channel.id,
            'scheduled_time': scheduled_time
        }
        
        await interaction.response.send_message(
            f"Embed scheduled for {scheduled_time.strftime('%Y-%m-%d %H:%M:%S')} in {target_channel.mention}!",
            ephemeral=True
        )
        
    except ValueError:
        await interaction.response.send_message(
            "Invalid time format! Use HH:MM:SS or YYYY-MM-DD HH:MM:SS",
            ephemeral=True
        )

# Run the bot
if __name__ == "__main__":
    bot_token = os.getenv('DISCORD_BOT_TOKEN')
    
    if not bot_token:
        print("Error: DISCORD_BOT_TOKEN not found in environment variables!")
        print("Please set the DISCORD_BOT_TOKEN environment variable.")
        exit(1)
    
    bot.run(bot_token)

