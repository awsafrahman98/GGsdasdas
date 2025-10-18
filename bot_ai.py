# bot_ai.py
# Tigris Bot — AI-enabled (HuggingFace Inference API). Savage + Smart Banglish tone.
# Minimal deps: discord.py, requests, python-dotenv
import os
import random
import re
import textwrap
import requests
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
HF_API_TOKEN = os.getenv("HF_API_TOKEN") or os.getenv("HF_TOKEN")
# We force HF API usage to avoid heavy local installs on Railway.
USE_LOCAL_MODEL = os.getenv("USE_LOCAL_MODEL", "false").lower() in ("1", "true", "yes")

import discord
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix=os.getenv("PREFIX", "!"), intents=intents, help_command=None)

# --- Persona / text helpers ---
START_PROMPT_SYSTEM = (
    "You are Tigris Bot — a Savage + Smart Banglish assistant. "
    "Reply in Banglish (mix of Bangla and English). Be witty, slightly savage but helpful. "
    "Keep replies short (1-2 sentences) and clear. Use casual words like 'bro', 'bhai', 'ki', 'kintu'. "
    "If asked for step-by-step help, produce concise numbered steps. Avoid profanity."
)

def clean_generated(generated: str) -> str:
    """Trim echoes, keep 1-2 sentences, normalize whitespace."""
    if not generated:
        return ""
    # if model echoed roles, cut them
    if "Assistant" in generated and "User" in generated:
        generated = generated.split("Assistant")[-1]
    generated = generated.strip()
    sentences = re.split(r'(?<=[.!?])\s+', generated)
    out = " ".join(sentences[:2]).strip()
    out = re.sub(r'\s+', ' ', out)
    return out

def savage_style(text: str) -> str:
    """Wrap text in the Savage+Smart Banglish persona, keep it clean & short."""
    text = (text or "").strip()
    # keep only first 2 sentences
    sentences = re.split(r'(?<=[.!?])\s+', text)
    text = " ".join(sentences[:2]).strip()
    if text and text[-1] not in ".!?":
        text += "."
    normal_prefixes = ["Dekho bro,", "Sun bro,", "Arekta dekho,"]
    normal_suffixes = ["Bujhle bolo.", "Try kor.", "Chill kor."]
    savage_prefixes = ["Arektu logic use kor, bro —", "Come on bro, fokir noi —"]
    savage_suffixes = ["Bhalo kore bujhe nao.", "Tumi try kor."]

    if random.random() < 0.35:
        prefix = random.choice(savage_prefixes)
        suffix = random.choice(savage_suffixes)
    else:
        prefix = random.choice(normal_prefixes)
        suffix = random.choice(normal_suffixes)

    out = f"{prefix} {text} {suffix}"
    out = re.sub(r'\s+', ' ', out).strip()
    out = out.replace("nansense", "nonsense").replace("no nansense", "kono bakwaas nei")
    return out

# --- Hugging Face Inference API helper ---
def hf_api_generate(prompt: str, model: str = "bigscience/bloomz-560m", max_tokens: int = 120):
    """Call HF Inference API. Returns generated string or None."""
    API_URL = f"https://api-inference.huggingface.co/models/{model}"
    headers = {}
    if HF_API_TOKEN:
        headers["Authorization"] = f"Bearer {HF_API_TOKEN}"
    payload = {
        "inputs": prompt,
        "parameters": {"max_new_tokens": max_tokens, "temperature": 0.7, "top_p": 0.9},
    }
    try:
        resp = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            # HF can return list with generated_text or plain text
            if isinstance(data, list) and "generated_text" in data[0]:
                return data[0]["generated_text"]
            if isinstance(data, dict) and data.get("generated_text"):
                return data["generated_text"]
            if isinstance(data, str):
                return data
        return None
    except Exception:
        return None

# --- AI reply control ---
async def ai_reply(user_content: str) -> str:
    """
    Generate AI reply using HF Inference API (preferred).
    If HF token missing or API fails, fallback to canned replies.
    """
    instruction = textwrap.dedent(f"""
    {START_PROMPT_SYSTEM}

    User: \"\"\"{user_content}\"\"\"

    Assistant (reply short, 1-2 sentences, Banglish, savage+smart):
    """).strip()

    # Try HF API if available (or even without token; anonymous rate-limited access may work)
    if not USE_LOCAL_MODEL:
        models_to_try = ["bigscience/bloomz-560m", "google/flan-t5-small", "tiiuae/falcon-mini"]  # small-ish attempts
        for m in models_to_try:
            text = hf_api_generate(instruction, model=m, max_tokens=100)
            if text:
                cleaned = clean_generated(text)
                if cleaned:
                    return savage_style(cleaned)

    # Fallback canned replies (clean)
    canned = [
        "Tui obviously confused — step wise kor: 1) Problem identify koro, 2) small test koro, 3) fix deploy koro.",
        "Logic apply kor bro: prothome root cause ta find koro, pore short solution implement koro.",
        "Bujhte problem? Arekbar bolo — ami short steps diye dibo. Kono bakwaas nei."
    ]
    return savage_style(random.choice(canned))

# --- Quick rule-based answers (fast) ---
def quick_logical_answer(message_text: str):
    t = message_text.lower()
    if any(w in t for w in ("how to", "kivabe", "kemon kore", "how do", "how")):
        return "Step by step: 1) Problem bujho, 2) small step implement koro, 3) test and fix."
    if any(w in t for w in ("why", "keno")):
        return "Karon check koro: cause dekho, pore fix plan koro."
    if any(w in t for w in ("ping", "lag", "ms")):
        return "Router reboot koro, background downloads bondho, and test again."
    if any(w in t for w in ("cape", "twitch", "minecraft")):
        return "Twitch cape delay hole linked account check koro, relog and wait 10-15 min."
    return None

# --- Bot commands & events ---
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} (id: {bot.user.id})")
    print("Tigris Bot (AI-enabled) ready. Savage + Smart mode active.")

@bot.command(name="ping")
async def cmd_ping(ctx):
    await ctx.reply(savage_style(f"Latency {round(bot.latency * 1000)}ms"), mention_author=False)

@bot.command(name="joke")
async def cmd_joke(ctx):
    jokes = [
        "Tor ping ta legendary—9000ms. Upgrade korle valo hoy.",
        "Bro, amar brain 200% overclocked. Tui ki ready?",
        "Assignment e cheat korte chaile amar kache ekta logic ache—but porashona bhalo."
    ]
    await ctx.reply(savage_style(random.choice(jokes)), mention_author=False)

@bot.command(name="helpme")
async def cmd_help(ctx):
    txt = (
        "`!ping` - check latency\n"
        "`!joke` - get a savage one-liner\n"
        "Mention me or start a message with `!` and I will reply intelligently in Banglish.\n"
        "If AI is slow, I will use quick logical rules first."
    )
    await ctx.reply(savage_style(txt), mention_author=False)

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    await bot.process_commands(message)

    is_mentioned = bot.user in message.mentions
    starts_with_prefix = message.content.strip().startswith(os.getenv("PREFIX", "!"))
    if not (is_mentioned or starts_with_prefix):
        return

    # Prepare the user's content
    content = message.content
    if is_mentioned:
        content = re.sub(rf"<@!?{bot.user.id}>", "", content).strip()
    if starts_with_prefix:
        # remove leading prefix
        content = content.lstrip(os.getenv("PREFIX", "!")).strip()

    if not content:
        await message.reply(savage_style("Bol to, kono question dao, ami abar try korbo."), mention_author=False)
        return

    # 1) fast rule-based
    q = quick_logical_answer(content)
    if q:
        await message.reply(savage_style(q), mention_author=False)
        return

    # 2) AI-based reply (HF Inference)
    try:
        async with message.channel.typing():
            reply_text = await ai_reply(content)
            await message.reply(reply_text, mention_author=False)
    except Exception as e:
        # graceful fallback
        await message.reply(savage_style("Kichu error hoyeche — ami short advise dicchi: check logic and retry."), mention_author=False)

# --- Run ---
if __name__ == "__main__":
    if not DISCORD_TOKEN:
        print("ERROR: DISCORD_TOKEN missing. Set DISCORD_TOKEN in environment variables.")
    else:
        bot.run(DISCORD_TOKEN)
