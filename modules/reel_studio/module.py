"""
Reel Studio: cartoon reels for Instagram, automatic or step by step.

Characters ("cast") - a library the owner builds: "drawn" characters (blob, cat, bear, bunny, robot with an
accessory; free, their mouth moves with the voice) or "ai" characters (a picture drawn by OpenAI's image
model from a description, with a see-through background). Each has a voice: an OpenAI voice (clear and
natural, costs a fraction of a cent per line), a free AI voice from the Soundbox app on this computer
(engine "soundbox", http://127.0.0.1:17494, needs the app open) or the computer's own voice (free).

Step by step ("drafts"): 1 idea -> 2 characters -> 3 script (AI writes, owner edits every line) ->
4 look (colour or AI-painted backgrounds, caption style, voice speed) -> 5 make (render.py builds the MP4).

Automatic ("run"): research (Apify, optional) -> analyse -> write N reels with the default characters ->
make them. Finished reels wait in Reels for approve / reject / remake / mark as posted.

Files live in static/reels/ (served at /static/reels/...): videos, posters, chars/, bg/, cache/ (voice clips).
The page static/den/DenReels.dc.html (plus DenReelCreate / DenReelCast) drives it through reels-* commands.
Each takes a JSON string and never raises: a problem comes back as {"error": "why"}.

A module, so a change here needs POST /modules/reel_studio/reload, never a restart.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import secrets as pysecrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from . import render

VIDEO_DIR = Path(__file__).resolve().parents[2] / "static" / "reels"
VIDEO_URL = "/static/reels/"
OPENAI_URL = "https://api.openai.com/v1"
APIFY_ACTOR = "apify~instagram-hashtag-scraper"
CHECK_SECONDS = 600
ART_STYLES = {
    "cute3d": ("Cute 3D (like kids' animated films)",
               "cute 3D animated movie style like a modern kids' animated film: soft rounded shapes, plush fluffy textures, "
               "big shiny expressive eyes, rosy cheeks, soft warm lighting, gentle pastel colours, high detail"),
    "flat2d": ("Flat 2D cartoon", "bright flat 2D cartoon, simple flat colours, clean thick dark outlines, soft colours"),
    "anime": ("Anime", "colourful anime style, clean line art, expressive faces, soft cel shading"),
    "storybook": ("Storybook painting", "warm storybook illustration, soft watercolour and gouache textures, cosy colours"),
}
DEFAULT_LOOK = {"background": "colors", "captions": "big", "speed": 1.0, "art_style": "bright flat 2D cartoon, soft colours"}
DEFAULT_SETTINGS = {"topic": "", "audience": "", "hashtags": "", "likes": "", "count": 3, "language": "English",
                    "auto_daily": False, "apify_token": "", "look": DEFAULT_LOOK,
                    "my_account": "", "competitors": "", "explore": "mine", "characters": "mine"}
LENGTHS = {"short": ("4 to 5", "about 20 seconds", 14), "medium": ("6 to 8", "about 35 seconds", 18), "long": ("9 to 12", "about 50 seconds", 22)}
TONES = {"funny": "funny and light, with a little joke or surprise", "helpful": "clear and helpful, like a smart friend",
         "story": "a mini story with a twist at the end", "motivating": "warm and motivating"}
OPENAI_VOICES = [("marin", "Marin · warm and natural"), ("cedar", "Cedar · warm and natural"), ("coral", "Coral · bright and friendly"),
                 ("nova", "Nova · young and upbeat"), ("shimmer", "Shimmer · soft"), ("sage", "Sage · calm"), ("ash", "Ash · clear"),
                 ("ballad", "Ballad · gentle"), ("echo", "Echo · steady"), ("fable", "Fable · storyteller"), ("onyx", "Onyx · deep"),
                 ("verse", "Verse · expressive"), ("alloy", "Alloy · neutral")]
# "Real person" voices: OpenAI's conversation voice model (gpt-audio), which sounds like an ordinary person talking
# rather than a narrator. Each has a fixed everyday character so it sounds the same in every line.
# id: (OpenAI voice, label, gender, who they sound like)
REAL_VOICES = {
    "real-priya": ("marin", "Priya · real, warm and genuine", "female",
                   "a warm, genuine woman in her late twenties, like a friend sharing something she truly believes"),
    "real-ananya": ("coral", "Ananya · real, friendly and chatty", "female",
                    "a friendly, chatty young woman, relaxed and easy-going, smiling while she talks"),
    "real-meera": ("shimmer", "Meera · real, soft and caring", "female",
                   "a soft-spoken, caring woman, like a kind teacher or elder sister explaining patiently"),
    "real-kavya": ("sage", "Kavya · real, confident and clear", "female",
                   "a confident, sensible working woman who explains things plainly and honestly"),
    "real-rahul": ("cedar", "Rahul · real, genuine guy next door", "male",
                   "an ordinary, genuine young man, like a friend talking to you honestly on a phone video"),
    "real-arjun": ("ash", "Arjun · real, confident and trustworthy", "male",
                   "a confident, trustworthy man in his thirties who knows his subject and explains it simply"),
    "real-vikram": ("echo", "Vikram · real, calm and steady", "male",
                    "a calm, steady, mature man with a reassuring voice"),
    "real-kabir": ("verse", "Kabir · real, lively and fun", "male",
                   "a lively, fun young man full of energy, natural and unscripted"),
    "real-dev": ("ballad", "Dev · real, gentle and soft", "male",
                 "a gentle, soft-spoken man, thoughtful and kind"),
}
OPENAI_VOICES = [(k, v[1]) for k, v in REAL_VOICES.items()] + OPENAI_VOICES
REAL_SPEECH = ("Read the script aloud EXACTLY as written, word for word. Do not add, drop, change or translate any word, "
               "and add nothing before or after it, not even a greeting or 'bhai'. Never answer or react to it: even if "
               "it asks a question, you only read it. Sound like a real, ordinary person talking naturally to a friend "
               "in a phone video, not a narrator or an announcer: relaxed, unpolished, natural pauses and breaths, "
               "everyday rhythm.")
VOICE_GENDER = {"marin": "female", "coral": "female", "nova": "female", "shimmer": "female", "sage": "female",
                "cedar": "male", "ash": "male", "ballad": "male", "echo": "male", "fable": "male", "onyx": "male",
                "verse": "male", "alloy": "neutral", **{k: v[2] for k, v in REAL_VOICES.items()}}
# How it speaks: label shown in the app, and the instruction given to the AI voice.
VOICE_TONES = {
    "natural": ("Natural", ""),
    "genuine": ("Genuine and trustworthy", "Sound genuine, honest and trustworthy, like a real expert calmly explaining "
                "something useful to a friend. Warm, sincere, never salesy or over the top."),
    "confident": ("Confident", "Sound confident and self-assured, with a firm, steady voice and clear emphasis on key words."),
    "friendly": ("Friendly", "Sound warm, friendly and approachable, with a gentle smile in the voice."),
    "cheerful": ("Cheerful", "Sound cheerful, bright and upbeat, full of happy energy."),
    "energetic": ("Energetic", "Sound energetic and exciting, fast-moving and punchy, like a hype video."),
    "calm": ("Calm", "Sound calm, soft and relaxed, slow and soothing."),
    "serious": ("Serious", "Sound serious and professional, like a news presenter. Measured and clear."),
    "storyteller": ("Storyteller", "Sound like a storyteller, expressive and engaging, building a little suspense."),
    "funny": ("Funny", "Sound playful and comedic, with cheeky timing like a cartoon comedian."),
}
# How old the voice sounds.
VOICE_AGES = {
    "auto": ("Any age", ""),
    "child": ("Child · 6-10", "Sound like a young child about 8 years old: a small, high, light voice, innocent and "
              "curious, with simple childlike energy."),
    "teen": ("Teenager · 13-17", "Sound like a teenager about 15 years old: a young, fresh voice, casual and lively."),
    "young": ("Young adult · 20s", "Sound like a young adult in their twenties: a youthful, fresh and modern voice."),
    "adult": ("Adult · 30s-40s", "Sound like a grown adult in their thirties or forties: a mature, full and steady voice."),
    "middle": ("Middle-aged · 50s", "Sound like a middle-aged person in their fifties: a rich, settled, slightly deeper "
               "voice with experience in it."),
    "elder": ("Elderly · 65+", "Sound like an elderly person over 65: an older, slightly slower and softer voice with a "
              "gentle warmth and a little age in it, like a wise grandparent."),
}
# The AI voice can't truly sound like a child or a teen from instructions, so the clip is also pitch-shifted towards a
# typical speaking pitch for that age (Hz, by gender), keeping its speed. (target, formants follow pitch, extra filter)
AGE_PITCH = {"child": ({"female": 285, "male": 270}, True, ""),
             "teen": ({"female": 225, "male": 150}, False, ""),
             "elder": ({"female": 0.93, "male": 0.94}, False, "vibrato=f=5:d=0.05")}
# Which language and accent it speaks in.
VOICE_LANGS = {
    "auto": ("Same as the script", ""),
    "hinglish": ("Hinglish", "Speak in a natural Indian accent, the way people in India mix Hindi and English in everyday "
                 "talk. Say Hindi words with correct Hindi pronunciation."),
    "hindi": ("Hindi", "Speak in fluent, natural Hindi with a native Indian accent and correct Hindi pronunciation."),
    "indian_english": ("Indian English", "Speak English with a clear, natural Indian accent."),
    "american": ("American English", "Speak English with a clear, natural American accent."),
    "british": ("British English", "Speak English with a clear, natural British accent."),
}
# What "Hear it" says, so the sample matches the chosen language and tone.
VOICE_SAMPLES = {
    "hindi": {"info": "नमस्ते! आज मैं आपको एक बहुत काम की बात बताने वाला हूँ। अगर आप हर महीने थोड़ा-थोड़ा बचाते हैं, तो साल के अंत में एक अच्छी रकम जुड़ जाती है।",
              "fun": "अरे वाह! आज तो मज़ा आने वाला है। चलो, कुछ नया और मज़ेदार करते हैं!",
              "story": "बहुत समय पहले की बात है, एक छोटे से गाँव में एक समझदार लड़का रहता था। एक दिन उसके साथ कुछ ऐसा हुआ, जो किसी ने सोचा भी नहीं था।"},
    "hinglish": {"info": "Namaste! Aaj main aapko ek bahut kaam ki baat batane wala hoon. Agar aap har mahine thoda thoda save karte ho, to saal ke end mein ek achhi amount jud jaati hai.",
                 "fun": "Arre wah! Aaj toh full maza aane wala hai. Chalo, kuch naya aur mazedaar karte hain!",
                 "story": "Bahut time pehle ki baat hai, ek chhote se gaon mein ek samajhdaar ladka rehta tha. Ek din uske saath kuch aisa hua, jo kisi ne socha bhi nahi tha."},
    "english": {"info": "Hello! Today I'm going to share something really useful with you. If you save a little every month, it quietly adds up to a lot by the end of the year.",
                "fun": "Hi! I'm your new cartoon friend. Let's make something fun today!",
                "story": "A long time ago, in a small village, there lived a clever young boy. One day, something happened that nobody expected."},
}
TONE_SAMPLE = {"genuine": "info", "confident": "info", "serious": "info", "calm": "info", "storyteller": "story"}
SCRIPT_LANG_FOR_VOICE = {"hindi": "Hindi", "hinglish": "Hinglish"}
TRANSLATE_PROMPT = """Translate this into natural, everyday spoken Hindi, the way a real person in India would say it in a
short video. Write it in Devanagari. Keep the meaning and tone; simple common words, not formal or bookish Hindi
(common English words like "phone" or "save" may stay, written in Devanagari). Keep names as they are.

Text:
{text}

Reply with ONLY a JSON object: {{"hindi": "..."}}"""
STRATEGY_PROMPT = """You are the head of social media strategy at a top consumer brand, running a short-form video team.
You plan Instagram Reels the way the best brand teams do: social listening, benchmarking against the niche and
competitors, outlier analysis (a reel with 3x its group's typical views tells you something worked), content pillars,
hook science (the first 1 to 3 seconds decide everything), recurring series that build a following, a content calendar,
deliberate experiments, and a weekly review of our own numbers.

The channel: cartoon reels with recurring cartoon characters.
Topic: {topic}
Audience: {audience}
Language of the reels: {language}
Our characters: {cast}
If the topic says EXPLORE, the content pillars are different subjects/niches (not one product), and every calendar
idea can be about something different.

=== DATA ===
{data}
=== END DATA ===

Build this channel's strategy from the data (quote real examples from it; where data is thin, say so and use what you
know works on Reels now). Copy what works in spirit (structure, hook type, pacing, emotion), never anyone's words.
Write for a non-technical owner: plain, specific, no jargon or explain it in a few words.

Reply with ONLY a JSON object:
{{"summary": "<4 to 6 sentences: what is winning in this niche right now, the opportunity for us, and the plan>",
  "audience": {{"persona": "<who they are, in 2 sentences>", "pains": ["..."], "wants": ["..."],
               "language": "<how they talk: words, mix of Hindi/English, tone>"}},
  "pillars": [{{"name": "<short>", "why": "...", "goal": "reach | engagement | saves | follows | trust", "share": <percent>}}],
  "hook_patterns": [{{"pattern": "<the hook type>", "example": "<a real first line or caption from the data, with who>",
                     "ours": "<the first line we would say, in the reel language>", "why": "<why it stops the scroll>"}}],
  "formats": [{{"name": "...", "how": "<how the reel is built, scene by scene, for cartoon characters>", "why": "..."}}],
  "series": [{{"name": "<a recurring series name>", "idea": "<what every episode is>"}}],
  "hashtag_sets": {{"broad": ["..."], "mid": ["..."], "niche": ["..."]}},
  "posting": {{"per_week": "...", "best_times": "<days and times for this audience, with time zone>", "length": "<ideal seconds and why>"}},
  "calendar": [{{"pillar": "...", "format": "...", "hook": "<first line>", "idea": "<the reel in 1 to 2 sentences>",
                "characters": "<who is in it, e.g. a shy baby elephant and its big brother>",
                "goal": "reach | engagement | saves | follows | trust"}}],
  "experiments": [{{"test": "...", "how": "...", "measure": "<which number tells us who won>"}}],
  "kpis": [{{"name": "...", "target": "<a number to aim for, based on the benchmarks>", "why": "..."}}],
  "gaps": ["<something the audience wants that nobody in the data is doing well>"],
  "dos": ["..."], "donts": ["..."],
  "own_review": "<if our own reels are in the data: what worked, what didn't, what to change. Else empty>"}}
3 to 4 pillars (shares add up to 100), 5 to 8 hook patterns, 3 to 5 formats, 2 to 3 series, exactly 14 calendar entries
(one per day, following the pillar mix), 3 experiments, 4 to 6 KPIs."""

TAG_SEED_PROMPT = """Pick Instagram hashtags to research for cartoon reels.
Topic: {topic}
Audience: {audience}
Language of the reels: {language}
Extra words from the owner: {extra}

Give 8 single hashtags (no #, no spaces) that real creators in this niche use on Reels right now: mix big broad ones
and specific niche ones, and include ones popular with Indian audiences if the language is Hindi or Hinglish.

Reply with ONLY a JSON object: {{"hashtags": ["..."]}}"""
PERSONA_PROMPT = """Describe the personality of "{who}" so an AI can write short lines for a cartoon version of them in Instagram reels.
{extra}
Cover in 3 to 5 short sentences: their key traits and values, how they talk (pace, words they like, typical sayings),
and how they treat others. If it is a real, historical, mythological or religious figure, base it on how they are
widely known and describe them with full respect. Plain text, no lists, under 600 characters.

Reply with ONLY a JSON object: {{"personality": "...", "gender": "female" | "male" | "", "tone": "one of {tones}", "age": "one of {ages}"}}"""

# The language a reel's script is written in.
SCRIPT_LANGS = {"settings": "Same as Settings", "English": "English", "Hinglish": "Hinglish (Hindi in English letters)",
                "Hindi": "Hindi (Hindi script)"}
CLEAR_SPEECH = ("Speak very clearly, with lively expression, at a natural conversational pace, like a voice actor in a "
                "cartoon. Pronounce every word fully. No long pauses.")

ANALYSE_PROMPT = """You are a short-form video strategist who studies what makes Instagram Reels go viral.
The owner wants to post cartoon reels about: {topic}
Audience: {audience}

{data}

Work out what the winning reels have in common and what this channel should copy in spirit (never the
words). Reply with ONLY a JSON object, no other text:
{{"summary": "<3 to 5 plain sentences for a non-technical owner>",
  "hooks": ["<a hook pattern that works, with an example first line>", ...4 to 6],
  "formats": ["<a story format, e.g. two friends: one has a problem, the other fixes it>", ...3 to 5],
  "topics": ["<a specific reel idea that fits this audience>", ...8 to 12],
  "tips": ["<a practical tip about length, pacing, captions or posting>", ...3 to 6]}}"""

WRITE_PROMPT = """You write scripts for short cartoon reels for Instagram.
Channel topic: {topic}
Audience: {audience}
Language for every spoken line: {language}

What works in this niche (from research):
{insights}

The cast (speaker numbers refer to this list):
{cast}

Write {count} NEW reel(s). {about}
Rules:
- Tone: {tone}.
- Original: never copy a line or caption from anyone else's video. No famous or trademarked characters.
- {scenes} scenes, {seconds} in total. Each line is spoken aloud by that character: at most {words} words, simple everyday words,
  natural and punchy, easy to understand when heard once. Match each character's personality.
- Use "narrator" as the speaker only when no character should say the line.
- Scene 1 is the hook: a surprising question or claim that stops the scroll in under 3 seconds.
- Give one clear, correct, useful takeaway. Don't give risky medical, legal or money advice as fact; keep it general.
- The last scene ends with a reason to follow, comment or save.
- mood is one of: happy, surprised, thinking, sad, angry, excited. bg is a bright hex colour; change it every scene or two.
- shot: the camera for that line: "both" (both characters side by side), "solo" (only the speaker, in the middle) or
  "close" (close-up of the speaker's face). Mix them like a real video: "both" to open, "solo" or "close" for key lines.
- move: body movement for that line: "auto" (fits the mood, best for most lines), "walk_in" (a character's first
  appearance), "lean", "nod", "hop", "shake", "sway" or "still".
- setting: where the scene happens, in a few words (e.g. "a cosy bedroom at night", "a busy supermarket aisle"). Reuse the same
  setting for scenes in the same place.
- caption: 1 to 3 short lines for the post, with a question to drive comments. hashtags: 5 to 10, without #.
{avoid}
Reply with ONLY a JSON object, no other text:
{{"reels": [{{"title": "<short internal name>", "caption": "...", "hashtags": ["..."],
  "scenes": [{{"speaker": 0, "line": "...", "mood": "surprised", "bg": "#RRGGBB", "shot": "both", "move": "auto", "setting": "..."}}]}}]}}"""

DESIGN_CAST_RULES = """
CHARACTERS: you design the cast of each reel yourself (1 to 3 characters), whatever suits the story best: cute animals,
kids, a grandma, a talking object... Make them adorable and memorable, with a clear look and a voice that fits
(a baby elephant sounds like a small child, a wise owl like an elderly person).
{reuse}
For each reel add "characters" (speaker numbers in the scenes refer to this list, starting at 0):
"characters": [{{"name": "<short, catchy>", "reuse": "<id from the list above, or empty for a new one>",
  "look": "<for a new one: species or type, body shape, colours, clothes, accessories, eyes - one detailed sentence>",
  "personality": "<one sentence>", "gender": "female" | "male", "age": "child" | "teen" | "young" | "adult" | "middle" | "elder",
  "tone": "one of {tones}"}}]
Reuse a character from the list when the reel is part of its series or it fits well; otherwise design new ones."""

EXPLORE_TOPIC = ("EXPLORE: any subject that is trending for cartoon / animated reels right now and fits the audience - "
                 "stories with a lesson, rhymes, funny animal skits, kids' learning, facts, festivals, motivation, everyday "
                 "comedy, money or tech tips... Follow what the data shows is winning.")

REMAKE_NOTE = "\nThe owner asked for changes to an earlier version. Their note: {note}\nEarlier version: {old}\nWrite exactly 1 reel."

DESIGN_PROMPT = """Design a cartoon character for short Instagram reels from the owner's description.
Description: {desc}

Pick from these options only:
- species: blob, cat, bear, bunny, robot (closest match; blob if nothing fits)
- accessory: none, glasses, hat, bow, crown
- color: a bright hex colour that suits it
- voice: one of {voices} (pick a female voice for a female character, male for male)
- tone: one of {tones}
- voice_style: how it should sound, in one short sentence (e.g. "cheerful and a bit cheeky")
- personality: one short sentence used when writing its lines

Reply with ONLY a JSON object:
{{"name": "<short catchy name>", "species": "...", "accessory": "...", "color": "#RRGGBB", "voice": "...", "tone": "...",
  "voice_style": "...", "personality": "..."}}"""

CHAR_IMAGE_PROMPT = ("{desc}. One single cute cartoon character for an animated short video, full body, standing, facing the "
                     "viewer, friendly expression, mouth closed in a gentle smile, no text, no background, centred, nothing else "
                     "in the picture. Style: {style}.")
MAX_REFS = 6
CHAR_REF_PROMPT = ("Turn the person or character in the reference picture(s) into one single cute cartoon character for an "
                   "animated short video. Keep what makes them recognisable: face shape, hairstyle, skin tone, clothes, colours "
                   "and accessories. If there are several pictures, they all show the same person from different sides: combine them. "
                   "{desc}Full body, standing, facing the viewer, friendly expression, no text, no background, centred, nothing "
                   "else in the picture. Style: {style}.")
TALK_PROMPT = ("The same character as in the reference picture: exactly the same art style, colours, clothes, body, pose, "
               "position, size and framing, same see-through background. The only change: its mouth is open, in the middle "
               "of saying 'aah' while talking happily (for an animal, its own mouth opens naturally). Nothing else changes.")
EXPRESSIONS = {   # mood -> how the face should look (the character's own picture is "happy")
    "surprised": "surprised: eyebrows raised high, eyes wide open, mouth a small open 'o'",
    "thinking": "thoughtful: one eyebrow raised, eyes looking up to one side, mouth closed in a small sideways pout",
    "sad": "sad: inner eyebrows tilted up, eyes a little droopy and glossy, mouth turned down",
    "angry": "annoyed: eyebrows pulled down and together, a frown, mouth pressed tight",
    "excited": "very excited: a big open happy smile, sparkling wide eyes, eyebrows up",
}
EXPR_PROMPT = ("The same character as in the reference picture: the same art style, colours, clothes, accessories, body, "
               "pose and size, full body, nothing else in the picture, no background. Change ONLY the face, to look {how}. "
               "It must stay clearly the same character.")
FACE_PROMPT = """This is a cartoon character. Find its face.
Give boxes as fractions of the image width and height (0 to 1), as [left, top, right, bottom]:
- "mouth": tightly around the mouth (lips). If the mouth is a small line, still box it.
- "eyes": a list with one box per visible eye, tightly around each eye.
Also "skin": the face skin colour as #RRGGBB.
If there is no clear face (for example a coin or a robot screen), reply {"mouth": null}.
Reply with JSON only: {"mouth": [...], "eyes": [[...],[...]], "skin": "#RRGGBB"}"""
BG_IMAGE_PROMPT = ("{setting}. Background scenery for a vertical cartoon video. No people, no characters, no animals, no text "
                   "or signs with words. Keep the lower half simple and open because characters will stand there. Style: {style}.")


def _median_pitch(wav: Path) -> float:
    """The typical speaking pitch of a WAV clip in Hz (0 if it can't tell)."""
    import wave
    import numpy as np
    with wave.open(str(wav)) as w:
        sr, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        if width != 2:
            return 0.0
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    found, lo, hi = [], sr // 600, sr // 70
    for i in range(0, len(x) - 2048, 1024):
        f = x[i:i + 2048]
        if np.abs(f).mean() < 500:
            continue
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[2047:]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]:
            found.append(sr / k)
    return float(np.median(found)) if len(found) >= 5 else 0.0


class ReelError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


# Soundbox (the free Mirli app, running on this computer) names its Kokoro voices like "af_heart": the first letter is the
# accent, the second the gender. Reels only use the English and Hindi ones.
SOUNDBOX_ACCENTS = {"a": "American", "b": "British", "h": "Hindi"}


def soundbox_voice_list(voice_ids: list[str]) -> list[dict[str, str]]:
    out = []
    for vid in voice_ids:
        if len(vid) > 3 and vid[2] == "_" and vid[0] in SOUNDBOX_ACCENTS and vid[1] in "fm":
            gender = "female" if vid[1] == "f" else "male"
            out.append({"id": vid, "label": f"{vid[3:].replace('_', ' ').title()} · {SOUNDBOX_ACCENTS[vid[0]]} {gender}",
                        "gender": gender})
    order = {"h": 0, "a": 1, "b": 2}
    return sorted(out, key=lambda v: (order[v["id"][0]], v["id"]))


def parse_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ReelError("The AI's answer wasn't in the expected shape - try again")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        raise ReelError("The AI's answer wasn't in the expected shape - try again")
    if not isinstance(data, dict):
        raise ReelError("The AI's answer wasn't in the expected shape - try again")
    return data


def hashtags_of(text: str) -> list[str]:
    tags = [t.strip().lstrip("#").lower() for t in str(text or "").replace(",", " ").split()]
    return [t for t in tags if t and t.replace("_", "").isalnum()][:8]


def usernames_of(text: Any) -> list[str]:
    """'@a, instagram.com/b c' -> ['a', 'b', 'c']"""
    out = []
    for w in re.split(r"[\s,]+", str(text or "")):
        w = re.sub(r"^(https?://)?(www\.)?instagram\.com/", "", w.strip()).strip("/@ ").split("/")[0].split("?")[0].lower()
        if re.fullmatch(r"[a-z0-9._]{1,30}", w) and w not in out:
            out.append(w)
    return out[:8]


def clean_look(look: Any, base: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    look = look if isinstance(look, dict) else {}
    out = {**DEFAULT_LOOK, **(base or {})}
    if look.get("background") in ("colors", "ai"):
        out["background"] = look["background"]
    if look.get("captions") in render.CAPTIONS:
        out["captions"] = look["captions"]
    if "speed" in look:
        try:
            out["speed"] = max(0.75, min(1.25, float(look["speed"])))
        except (TypeError, ValueError):
            pass
    if "art_style" in look:
        out["art_style"] = str(look.get("art_style") or "").strip()[:300] or DEFAULT_LOOK["art_style"]
    return out


def apify_items(token: str, actor: str, body: dict[str, Any], timeout: int = 280) -> list[Any]:
    """Run an Apify actor and return what it found (a list)."""
    url = (f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?"
           + urllib.parse.urlencode({"token": token, "timeout": timeout - 20}))
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            items = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ReelError("Apify didn't accept the key - check it in Reel Studio's settings")
        if e.code == 402:
            raise ReelError("Your Apify account is out of credit")
        raise ReelError(f"Apify said {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ReelError(f"Couldn't reach Apify: {e}")
    if not isinstance(items, list):
        raise ReelError("Apify sent back something unexpected")
    return items


def clean_tag(t: Any) -> str:
    t = str(t or "").strip().lstrip("#").lower()
    return t if re.fullmatch(r"[\w]{2,60}", t) else ""


def clean_posts(items: list[Any]) -> list[dict[str, Any]]:
    """Top posts from the hashtag scraper (reels and pictures), with their own hashtags, for ranking hashtags."""
    out, seen = [], set()
    for it in items:
        if not isinstance(it, dict) or it.get("error"):
            continue
        url = str(it.get("url") or "")
        if not url or url in seen:
            continue
        seen.add(url)
        video = it.get("type") == "Video" or it.get("productType") == "clips"
        tags = [clean_tag(t) for t in (it.get("hashtags") or [])]
        tags += [clean_tag(t) for t in re.findall(r"#(\w+)", str(it.get("caption") or ""))]
        out.append({"url": url, "owner": str(it.get("ownerUsername") or ""), "video": video,
                    "likes": max(0, int(it.get("likesCount") or 0)), "comments": max(0, int(it.get("commentsCount") or 0)),
                    "views": int(it.get("videoPlayCount") or it.get("videoViewCount") or it.get("playCount") or 0),
                    "posted": str(it.get("timestamp") or "")[:10], "caption": str(it.get("caption") or "")[:400],
                    "seconds": round(float(it.get("videoDuration") or 0), 1), "video_url": str(it.get("videoUrl") or ""),
                    "tags": list(dict.fromkeys(t for t in tags if t))[:30]})
    return out


APIFY_REELS = "apify~instagram-reel-scraper"


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    return float(xs[len(xs) // 2]) if xs else 0.0


def score_posts(posts: list[dict[str, Any]], group: str, today: Optional[str] = None) -> list[dict[str, Any]]:
    """The numbers a social team looks at, for each reel in one group (a hashtag or an account):
    outlier = views / the group's typical views (3x and up = something worked), engagement rate,
    comments per 1,000 views (conversation), and views per day since posting (speed)."""
    import datetime as _dt
    vids = [p for p in posts if p.get("video") and p.get("views")]
    typical = _median([p["views"] for p in vids]) or 1.0
    now = _dt.date.fromisoformat(today) if today else _dt.date.today()
    out = []
    for p in vids:
        try:
            age = max(1, (now - _dt.date.fromisoformat(p["posted"])).days) if p.get("posted") else 30
        except ValueError:
            age = 30
        out.append({**p, "group": group, "outlier": round(p["views"] / typical, 1),
                    "er": round(100 * (p["likes"] + p["comments"]) / p["views"], 2),
                    "cpk": round(1000 * p["comments"] / p["views"], 2), "per_day": int(p["views"] / age), "age_days": age})
    return out


def benchmarks_of(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {}
    views = sorted(r["views"] for r in rows)
    winners = [r for r in rows if r["outlier"] >= 2] or sorted(rows, key=lambda r: -r["outlier"])[:5]
    secs = [r["seconds"] for r in winners if r.get("seconds")]
    return {"reels": len(rows), "typical_views": int(_median(views)), "top10_views": int(views[int(len(views) * 0.9)]),
            "typical_er": round(_median([r["er"] for r in rows]), 2), "typical_cpk": round(_median([r["cpk"] for r in rows]), 2),
            "winner_seconds": round(_median(secs)) if secs else 0, "winners": len([r for r in rows if r["outlier"] >= 2])}


def clean_strategy(d: dict[str, Any]) -> dict[str, Any]:
    def s_(x, n=400):
        return str(x or "").strip()[:n]

    def objs(k, keys, n):
        return [{kk: s_(o.get(kk)) for kk in keys} for o in (d.get(k) or []) if isinstance(o, dict)][:n]

    def strs(x, n):
        return [s_(v, 300) for v in (x or []) if s_(v)][:n]
    aud = d.get("audience") if isinstance(d.get("audience"), dict) else {}
    pillars = []
    for o in (d.get("pillars") or [])[:5]:
        if isinstance(o, dict) and o.get("name"):
            try:
                share = max(0, min(100, int(float(o.get("share") or 0))))
            except (TypeError, ValueError):
                share = 0
            pillars.append({"name": s_(o.get("name"), 60), "why": s_(o.get("why")), "goal": s_(o.get("goal"), 40), "share": share})
    cal = []
    for i, o in enumerate((d.get("calendar") or [])[:14]):
        if isinstance(o, dict) and o.get("idea"):
            cal.append({"day": i + 1, "pillar": s_(o.get("pillar"), 60), "format": s_(o.get("format"), 120),
                        "hook": s_(o.get("hook"), 200), "idea": s_(o.get("idea"), 400), "goal": s_(o.get("goal"), 40),
                        "characters": s_(o.get("characters"), 200), "used": ""})
    tags = d.get("hashtag_sets") if isinstance(d.get("hashtag_sets"), dict) else {}
    plan = d.get("posting") if isinstance(d.get("posting"), dict) else {}
    out = {"summary": s_(d.get("summary"), 1500),
           "audience": {"persona": s_(aud.get("persona"), 500), "pains": strs(aud.get("pains"), 6),
                        "wants": strs(aud.get("wants"), 6), "language": s_(aud.get("language"))},
           "pillars": pillars,
           "hook_patterns": objs("hook_patterns", ("pattern", "example", "ours", "why"), 8),
           "formats": objs("formats", ("name", "how", "why"), 6),
           "series": objs("series", ("name", "idea"), 4),
           "hashtag_sets": {k: [clean_tag(t) for t in (tags.get(k) or []) if clean_tag(t)][:8] for k in ("broad", "mid", "niche")},
           "posting": {"per_week": s_(plan.get("per_week"), 200), "best_times": s_(plan.get("best_times"), 300),
                       "length": s_(plan.get("length"), 300)},
           "calendar": cal,
           "experiments": objs("experiments", ("test", "how", "measure"), 5),
           "kpis": objs("kpis", ("name", "target", "why"), 6),
           "gaps": strs(d.get("gaps"), 6), "dos": strs(d.get("dos"), 6), "donts": strs(d.get("donts"), 6),
           "own_review": s_(d.get("own_review"), 1200)}
    # Older pages and the writer read these simple lists too.
    out["hooks"] = [h["pattern"] + (" e.g. " + h["ours"] if h.get("ours") else "") for h in out["hook_patterns"]]
    out["topics"] = [c["idea"] for c in cal]
    out["tips"] = out["dos"]
    out["formats_text"] = [f["name"] + ": " + f["how"] for f in out["formats"]]
    return out


def clean_research(items: list[Any]) -> list[dict[str, Any]]:
    out, seen = [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        views = it.get("videoPlayCount") or it.get("videoViewCount") or it.get("playCount") or 0
        url = str(it.get("url") or "")
        if not url or url in seen or not (views or it.get("type") == "Video" or it.get("productType") == "clips"):
            continue
        seen.add(url)
        out.append({"url": url, "owner": str(it.get("ownerUsername") or ""),
                    "caption": str(it.get("caption") or "")[:500],
                    "views": int(views or 0), "likes": int(it.get("likesCount") or 0),
                    "comments": int(it.get("commentsCount") or 0),
                    "seconds": round(float(it.get("videoDuration") or 0), 1),
                    "posted": str(it.get("timestamp") or "")[:10]})
    out.sort(key=lambda r: (r["views"], r["likes"]), reverse=True)
    return out[:25]


def clean_scenes(scenes: Any, cast_len: int) -> list[dict[str, Any]]:
    """Scenes as the owner or the AI gave them, made safe (same rules as the renderer, empty lines kept out)."""
    try:
        return render.clean_reel({"cast": [{}] * max(1, cast_len), "scenes": scenes or []})["scenes"]
    except render.RenderError:
        return []


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self._lock = threading.Lock()          # one long job (write / paint / make) at a time
        self._state_lock = threading.RLock()   # read-modify-write of the stored lists
        self._job: dict[str, Any] = {"running": False, "step": "", "message": "", "progress": 0.0, "error": "", "kind": ""}
        self._cancel = threading.Event()
        self._stop = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._drawing: set[str] = set()
        self._expr_making: dict[str, set[str]] = {}
        self._warnings: list[str] = []
        for name, fn, desc in (
            ("reels-status", self.status, "Reel Studio: everything the page shows"),
            ("reels-settings", self.save_settings, "Reel Studio: save topic, hashtags, defaults and the Apify key"),
            ("reels-run", self.run, "Reel Studio: research, analyse, write and make new reels automatically"),
            ("reels-cancel", self.cancel, "Reel Studio: stop what's running"),
            ("reels-set", self.set_status, "Reel Studio: approve, reject or mark a reel as posted"),
            ("reels-rerender", self.rerender, "Reel Studio: make a reel's video again with the same script (e.g. after improving a character)"),
            ("reels-remake", self.remake, "Reel Studio: rewrite and remake one reel with a note"),
            ("reels-delete", self.delete, "Reel Studio: delete a reel and its video"),
            ("reels-cast-save", self.cast_save, "Reel Studio: add or change a character"),
            ("reels-cast-design", self.cast_design, "Reel Studio: let the AI suggest a drawn character from a description"),
            ("reels-draft-still", self.draft_still, "Reel Studio: a preview picture of one line of a draft"),
            ("reels-cast-talk", self.cast_talk, "Reel Studio: paint an AI character's open mouth, for natural lip-sync"),
            ("reels-cast-expressions", self.cast_expressions, "Reel Studio: draw an AI character's other faces"),
            ("reels-cast-photo", self.cast_photo, "Reel Studio: upload a reference picture for a character"),
            ("reels-plan-use", self.plan_use, "Reel Studio: make a reel (or a draft) from one day of the content plan"),
            ("reels-hashtags", self.find_hashtags, "Reel Studio: find trending Instagram hashtags for the topic (Apify)"),
            ("reels-translate", self.translate, "Reel Studio: turn English text into natural spoken Hindi"),
            ("reels-cast-persona", self.cast_persona, "Reel Studio: write a character's personality from who they are"),
            ("reels-cast-draw", self.cast_draw, "Reel Studio: draw an AI character picture from a description"),
            ("reels-cast-delete", self.cast_delete, "Reel Studio: delete a character"),
            ("reels-voice-preview", self.voice_preview, "Reel Studio: hear a voice"),
            ("reels-cast-preview", self.cast_preview, "Reel Studio: a picture of a drawn character before saving it"),
            ("reels-draft-new", self.draft_new, "Reel Studio: start a new reel step by step"),
            ("reels-draft-save", self.draft_save, "Reel Studio: save changes to a draft"),
            ("reels-draft-write", self.draft_write, "Reel Studio: (re)write a draft's script with AI"),
            ("reels-draft-paint", self.draft_paint, "Reel Studio: paint a draft's backgrounds with AI"),
            ("reels-draft-make", self.draft_make, "Reel Studio: make the video for a draft"),
            ("reels-draft-delete", self.draft_delete, "Reel Studio: delete a draft"),
        ):
            ctx.register_command(name, self._command(fn), desc)

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True, name="den-reel-studio")
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._cancel.set()
        self._thread.join(timeout=10)
        if self._worker:
            self._worker.join(timeout=30)

    def _loop(self):
        """Once a day, if switched on, make a fresh batch by itself."""
        while not self._stop.wait(CHECK_SECONDS):
            try:
                s = self.settings()
                today = datetime.now().strftime("%Y-%m-%d")
                if s.get("auto_daily") and s.get("topic") and self.ctx.get_state("last_auto") != today and not self._job["running"]:
                    self.ctx.set_state("last_auto", today)
                    self._begin("run", "Making today's reels…", lambda: self._pipeline("all", None))
            except Exception:
                self.ctx.log.exception("Reel Studio daily check failed")

    # ----------------------------------------------------------------- plumbing

    def _command(self, fn):
        def run(arg: str):
            try:
                data = json.loads(arg or "{}")
                if not isinstance(data, dict):
                    data = {}
            except ValueError:
                data = {}
            try:
                return fn(data)
            except ReelError as e:
                return {"error": str(e)}
            except Exception as e:
                self.ctx.log.exception("Reel Studio command failed")
                return {"error": f"Something went wrong: {e}"}
        return run

    def settings(self) -> dict[str, Any]:
        s = {**DEFAULT_SETTINGS, **(self.ctx.get_state("settings") or {})}
        s["look"] = clean_look(s.get("look"))
        return s

    def apify_token(self) -> str:
        return self.settings().get("apify_token") or self.ctx.secret("APIFY_TOKEN") or ""

    def _list(self, key: str) -> list[dict[str, Any]]:
        return list(self.ctx.get_state(key) or [])

    def _update(self, key: str, item_id: str, **changes: Any) -> Optional[dict[str, Any]]:
        with self._state_lock:
            items = self._list(key)
            for it in items:
                if it["id"] == item_id:
                    it.update(changes)
                    self.ctx.set_state(key, items)
                    return it
        return None

    def _get(self, key: str, item_id: Any) -> dict[str, Any]:
        it = next((x for x in self._list(key) if x["id"] == str(item_id)), None)
        if not it:
            raise ReelError({"cast": "That character", "drafts": "That draft", "reels": "That reel"}[key] + " isn't there any more")
        return it

    def reels(self) -> list[dict[str, Any]]:
        return self._list("reels")

    def _add_reels(self, new: list[dict[str, Any]]) -> None:
        with self._state_lock:
            reels = new + self.reels()
            keep = max(5, int(self.ctx.config.get("max_reels_kept", 60)))
            for old in reels[keep:]:
                self._remove_files(old)
            self.ctx.set_state("reels", reels[:keep])

    def _remove_files(self, reel: dict[str, Any]) -> None:
        for k in ("video", "poster"):
            if reel.get(k):
                (VIDEO_DIR / reel[k]).unlink(missing_ok=True)

    def _set_job(self, **kw: Any) -> None:
        self._job.update(kw)

    def ffmpeg(self) -> Optional[str]:
        return render.find_ffmpeg(self.ctx.config.get("ffmpeg_path") or "")

    def openai_ready(self) -> bool:
        try:
            import api_keys
            return bool(api_keys.keys_for("openai"))
        except Exception:
            return False

    def readiness(self) -> dict[str, Any]:
        try:
            import PIL  # noqa: F401
            pillow = True
        except ImportError:
            pillow = False
        return {"ffmpeg": bool(self.ffmpeg()), "pillow": pillow, "voice": render.voice_engine(),
                "apify": bool(self.apify_token()), "ai": bool(self._model(quiet=True)), "openai": self.openai_ready(),
                "soundbox": bool(self.soundbox_voices())}

    def _model(self, quiet: bool = False) -> Optional[dict[str, Any]]:
        import providers
        import router
        picked = router.get_model(self.ctx.config.get("model") or None)
        if picked and picked.get("provider") in providers.COMPLETERS and router.availability(picked)[0]:
            return picked
        fallback = router.cheapest_api_model()
        if not fallback and not quiet:
            raise ReelError("No AI model is available right now - try again in a bit")
        return fallback

    def ask(self, system: str, prompt: str, timeout: int = 300) -> dict[str, Any]:
        import db
        import providers
        model = self._model()
        try:
            out = providers.complete(model, [{"role": "user", "content": prompt}], system, timeout)
        except providers.ProviderError as e:
            raise ReelError(f"The AI couldn't answer: {e}")
        db.log_usage("reel_studio", model["id"], out.input_tokens, out.output_tokens,
                     providers.estimate_cost(model, out.input_tokens, out.output_tokens))
        return parse_json(out.text)

    # ----------------------------------------------------------------- OpenAI voice and pictures

    def _openai(self, path: str, body: dict[str, Any], timeout: int = 180) -> bytes:
        import api_keys
        keys = api_keys.keys_for("openai")
        if not keys:
            raise ReelError("No OpenAI key in the Den (AI providers page) - AI voices and pictures need one")
        last = ""
        for _, key in keys:
            req = urllib.request.Request(OPENAI_URL + path, data=json.dumps(body).encode(), method="POST",
                                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:300]
                try:
                    detail = json.loads(detail)["error"]["message"]
                except Exception:
                    pass
                last = f"OpenAI said {e.code}: {detail}"
                if e.code not in (401, 403, 429):
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = f"Couldn't reach OpenAI: {e}"
                break
        raise ReelError(last)

    def ai_voice(self, text: str, voice: dict[str, Any], speed: float = 1.0) -> Path:
        """An OpenAI voice clip (WAV), kept in cache/ so the same line is never paid for twice."""
        import db
        name = voice.get("voice") if voice.get("voice") in dict(OPENAI_VOICES) else "marin"
        style = " ".join(x for x in (VOICE_LANGS.get(voice.get("lang"), ("", ""))[1],
                                     VOICE_AGES.get(voice.get("age"), ("", ""))[1],
                                     VOICE_TONES.get(voice.get("tone"), ("", ""))[1],
                                     str(voice.get("style") or "").strip(), CLEAR_SPEECH) if x)
        if name in REAL_VOICES:
            return self.real_voice(text, voice, name, speed)
        model = self.ctx.config.get("tts_model") or "gpt-4o-mini-tts"
        out = VIDEO_DIR / "cache" / f"v-{_sha(model, name, style, round(speed, 2), text)}.wav"
        if out.exists() and out.stat().st_size > 1000:
            return out
        audio = self._openai("/audio/speech", {"model": model, "voice": name, "input": text[:4000], "instructions": style,
                                               "response_format": "wav", "speed": round(speed, 2)}, timeout=120)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(audio)
        db.log_usage("reel_studio_voice", model, None, None, None)
        self.age_shift(out, voice.get("age"), voice.get("gender") or VOICE_GENDER.get(name, ""))
        return out

    def soundbox_voices(self) -> list[dict[str, str]]:
        """The Soundbox voices on offer, or [] when the Soundbox app isn't open. Asked at most once every 30 seconds."""
        now = time.monotonic()
        cached = getattr(self, "_sb_cache", None)
        if cached and now - cached[0] < 30:
            return cached[1]
        voices: list[dict[str, str]] = []
        want = self.ctx.config.get("soundbox_model") or "audiocpp-kokoro"
        try:
            base = (self.ctx.config.get("soundbox_url") or "http://127.0.0.1:17494").rstrip("/")
            with urllib.request.urlopen(base + "/api/models", timeout=2) as r:
                data = json.loads(r.read())
            models = data.get("models", data) if isinstance(data, dict) else data
            for m in models or []:
                if m.get("id") == want and m.get("status") in ("installed", "loaded", "ready"):
                    voices = soundbox_voice_list(list(m.get("voice_ids") or []))
        except Exception:  # noqa: BLE001 - not running is the normal "off" state
            voices = []
        self._sb_cache = (now, voices)
        return voices

    def soundbox_voice(self, text: str, voice: dict[str, Any], speed: float = 1.0) -> Path:
        """A free voice clip (WAV) from the Soundbox app on this computer. Kept in cache/ like the OpenAI clips."""
        import db
        model = self.ctx.config.get("soundbox_model") or "audiocpp-kokoro"
        name = str(voice.get("voice") or "af_heart")
        out = VIDEO_DIR / "cache" / f"s-{_sha(model, name, round(speed, 2), text)}.wav"
        if out.exists() and out.stat().st_size > 1000:
            return out
        base = (self.ctx.config.get("soundbox_url") or "http://127.0.0.1:17494").rstrip("/")
        body = json.dumps({"model": model, "voice": name, "input": text[:4000], "response_format": "wav",
                           "speed": round(max(0.5, min(2.0, speed)), 2)}).encode()
        req = urllib.request.Request(base + "/v1/audio/speech", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                audio = r.read()
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read())["error"]["message"]
            except Exception:  # noqa: BLE001
                detail = str(e.code)
            raise ReelError(f"Soundbox couldn't make the voice: {detail}")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ReelError("Soundbox isn't open, so the computer voice was used. Open the Soundbox app and try again.")
        if not audio.startswith(b"RIFF") or len(audio) < 1000:
            raise ReelError("Soundbox sent back no sound")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(audio)
        db.log_usage("reel_studio_voice", "soundbox:" + model, None, None, None)
        self.age_shift(out, voice.get("age"), voice.get("gender") or ("male" if name[1:2] == "m" else "female"))
        return out

    def real_voice(self, text: str, voice: dict[str, Any], name: str, speed: float = 1.0) -> Path:
        """A "real person" clip from the conversation voice model. It is checked against the script (it can add or drop
        a word now and then); if it still doesn't match after a second try, the studio voice reads the line instead."""
        import base64
        import db
        base, _, gender, who = REAL_VOICES[name]
        how = " ".join(x for x in (f"You sound like {who}.", VOICE_LANGS.get(voice.get("lang"), ("", ""))[1],
                                   VOICE_AGES.get(voice.get("age"), ("", ""))[1], VOICE_TONES.get(voice.get("tone"), ("", ""))[1],
                                   str(voice.get("style") or "").strip(), REAL_SPEECH) if x)
        model = self.ctx.config.get("real_voice_model") or "gpt-audio-1.5"
        out = VIDEO_DIR / "cache" / f"v-{_sha(model, name, how, round(speed, 2), text)}.wav"
        if out.exists() and out.stat().st_size > 1000:
            return out
        out.parent.mkdir(parents=True, exist_ok=True)
        best, best_score = b"", -1.0
        for _ in range(2):
            raw = self._openai("/chat/completions", {
                "model": model, "modalities": ["text", "audio"], "audio": {"voice": base, "format": "wav"},
                "messages": [{"role": "system", "content": "You are a voice actor. " + how},
                             {"role": "user", "content": "Script to read aloud:\n" + text[:2000]}]}, timeout=180)
            db.log_usage("reel_studio_voice", model, None, None, None)
            try:
                audio = base64.b64decode(json.loads(raw)["choices"][0]["message"]["audio"]["data"])
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            score = self._words_match(audio, text)
            if score > best_score:
                best, best_score = audio, score
            if score >= 0.85:
                break
        if not best or best_score < 0.7:
            self.ctx.log.info("real voice didn't match the script (%.2f), using the studio voice", best_score)
            return self.ai_voice(text, {**voice, "voice": base}, speed)
        out.write_bytes(best)
        if abs(speed - 1) > 0.02:
            self._tempo(out, speed)
        self.age_shift(out, voice.get("age"), voice.get("gender") or gender)
        return out

    def _words_match(self, audio: bytes, text: str) -> float:
        """How closely a clip says the script, 0..1, by writing down what it hears. 1 if the check itself fails."""
        import difflib
        heard = self._transcribe(audio)
        if heard is None:
            return 1.0
        norm = lambda t: re.sub(r"[\W_]+", "", t.lower())  # noqa: E731
        return difflib.SequenceMatcher(None, norm(heard), norm(text)).ratio()

    def _transcribe(self, audio: bytes) -> Optional[str]:
        """What is said in a WAV clip (OpenAI), or None if it can't be done."""
        import uuid
        import api_keys
        keys = api_keys.keys_for("openai")
        if not keys:
            return None
        b = uuid.uuid4().hex
        body = (f'--{b}\r\nContent-Disposition: form-data; name="model"\r\n\r\n'
                f'{self.ctx.config.get("transcribe_model") or "gpt-4o-mini-transcribe"}\r\n'
                f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'
                ).encode() + audio + f"\r\n--{b}--\r\n".encode()
        try:
            req = urllib.request.Request(OPENAI_URL + "/audio/transcriptions", data=body, method="POST",
                                         headers={"Authorization": f"Bearer {keys[0][1]}",
                                                  "Content-Type": f"multipart/form-data; boundary={b}"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return str(json.loads(r.read()).get("text") or "")
        except Exception:  # noqa: BLE001
            return None

    def _reel_words(self, video_url: str, seconds: int = 30) -> str:
        """What is said in the first seconds of someone's reel (its hook), from the video link Apify gives."""
        if not video_url.startswith("https://"):
            return ""
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            try:
                r = subprocess.run([self.ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-t", str(seconds), "-i", video_url,
                                    "-vn", "-ac", "1", "-ar", "16000", str(wav)], capture_output=True, timeout=90)
            except (subprocess.TimeoutExpired, OSError):
                return ""
            if r.returncode != 0 or not wav.exists() or wav.stat().st_size < 4000:
                return ""
            return (self._transcribe(wav.read_bytes()) or "").strip()[:600]

    def _tempo(self, wav: Path, speed: float) -> None:
        import subprocess
        tmp = wav.with_name(wav.stem + "-tempo.wav")
        r = subprocess.run([self.ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af",
                            f"atempo={max(0.5, min(2.0, speed)):.3f}", str(tmp)], capture_output=True, timeout=120)
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
            tmp.replace(wav)
        else:
            tmp.unlink(missing_ok=True)

    def age_shift(self, wav: Path, age: Any, gender: str) -> None:
        """Move the voice's pitch towards the chosen age. On any trouble the clip is simply left as it is."""
        if age not in AGE_PITCH:
            return
        target, formants, extra = AGE_PITCH[age]
        goal = target.get(gender if gender in ("female", "male") else "female")
        try:
            if goal < 5:
                ratio = goal
            else:
                now = _median_pitch(wav)
                if not now:
                    return
                ratio = max(0.8, min(1.9, goal / now))
            if abs(ratio - 1) < 0.03 and not extra:
                return
            flt = f"rubberband=pitch={ratio:.3f}:formant={'shifted' if formants else 'preserved'}" + ("," + extra if extra else "")
            tmp = wav.with_name(wav.stem + "-age.wav")
            import subprocess
            r = subprocess.run([self.ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", flt, str(tmp)],
                               capture_output=True, timeout=120)
            if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
                tmp.replace(wav)
            else:
                tmp.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001 - the plain voice is still fine
            self.ctx.log.warning("age voice shift failed: %s", e)

    def voice_fn(self) -> Callable[..., Optional[Path]]:
        def speak(text: str, char: Optional[dict[str, Any]], out: Path, speed: float = 1.0) -> Optional[Path]:
            voice = (char or {}).get("voice") or {}
            if voice.get("engine") in ("openai", "soundbox"):
                try:
                    if voice.get("engine") == "soundbox":
                        return self.soundbox_voice(text, voice, speed)
                    return self.ai_voice(text, voice, speed)
                except ReelError as e:
                    if e and str(e) not in self._warnings:
                        self._warnings.append(str(e))
            return render.default_voice_fn(text, char, out, speed)
        return speak

    def paint(self, prompt: str, out: Path, size: str, transparent: bool, ref: Any = None) -> Path:
        """Paint a picture. With `ref`, the AI looks at that picture and draws from it."""
        import db
        model = self.ctx.config.get("image_model") or "gpt-image-2.5-flare"
        body: dict[str, Any] = {"model": model, "prompt": prompt[:3800], "size": size, "n": 1,
                                "quality": self.ctx.config.get("image_quality") or "medium", "output_format": "png"}
        if transparent:
            body["background"] = "transparent"
        if ref:
            refs = ref if isinstance(ref, (list, tuple)) else [ref]   # one picture or several
            body["images"] = [{"image_url": ("data:image/png;base64," if r.suffix.lower() == ".png" else "data:image/jpeg;base64,")
                               + base64.b64encode(r.read_bytes()).decode()} for r in refs[:8]]
        data = json.loads(self._openai("/images/edits" if ref else "/images/generations", body, timeout=300).decode("utf-8"))
        b64 = ((data.get("data") or [{}])[0]).get("b64_json")
        if not b64:
            raise ReelError("The picture service sent back no picture - try again")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(b64))
        db.log_usage("reel_studio_image", model, None, None, None)
        return out

    # ----------------------------------------------------------------- characters

    def cast(self) -> list[dict[str, Any]]:
        cast = self._list("cast")
        if cast or self.ctx.get_state("cast_seeded"):
            return cast
        ai = self.openai_ready()
        starter = [
            {"name": "Bloop", "species": "blob", "color": "#FF9F43", "accessory": "none", "personality": "curious and a bit clumsy, always asks the questions",
             "voice": {"engine": "openai", "voice": "cedar", "style": "playful and curious"} if ai else {"engine": "mac", "voice": "Daniel"}},
            {"name": "Mia", "species": "cat", "color": "#FF8FB1", "accessory": "bow", "personality": "smart, kind, explains things simply",
             "voice": {"engine": "openai", "voice": "marin", "style": "warm, confident and friendly"} if ai else {"engine": "mac", "voice": "Samantha"}},
            {"name": "Bolt", "species": "robot", "color": "#6FD3FF", "accessory": "none", "personality": "logical, loves numbers, dry humour",
             "voice": {"engine": "openai", "voice": "ash", "style": "calm and slightly robotic, but very clear"} if ai else {"engine": "mac", "voice": "Rishi"}},
            {"name": "Coco", "species": "bear", "color": "#C68B59", "accessory": "glasses", "personality": "a wise, gentle teacher",
             "voice": {"engine": "openai", "voice": "fable", "style": "gentle storyteller"} if ai else {"engine": "mac", "voice": "Karen"}},
        ]
        out = []
        for i, c in enumerate(starter):
            out.append({**c, "id": pysecrets.token_hex(5), "kind": "drawn", "default": i < 2, "status": "ready", "created": _now()})
        with self._state_lock:
            self.ctx.set_state("cast", out)
            self.ctx.set_state("cast_seeded", True)
        return out

    def cast_preview(self, data: dict[str, Any]) -> dict[str, Any]:
        c = render.clean_char(data)
        return {"url": self._char_view({**c, "kind": "drawn", "id": "preview"})["preview_url"]}

    def _char_view(self, c: dict[str, Any]) -> dict[str, Any]:
        url = ""
        if c.get("kind") == "ai" and c.get("image"):
            url = VIDEO_URL + c["image"]
        elif c.get("kind") != "ai":
            name = f"chars/p-{_sha(c.get('species'), c.get('color'), c.get('accessory'))}.png"
            if not (VIDEO_DIR / name).exists():
                try:
                    (VIDEO_DIR / "chars").mkdir(parents=True, exist_ok=True)
                    render.preview_png(c, VIDEO_DIR / name)
                except Exception:
                    self.ctx.log.exception("Character preview failed")
            url = VIDEO_URL + name
        status = "drawing" if c["id"] in self._drawing else c.get("status") or "ready"
        expr = {m: {"url": VIDEO_URL + e["image"]} for m, e in (c.get("expressions") or {}).items() if isinstance(e, dict) and e.get("image")}
        return {**c, "preview_url": url, "status": status, "expr_urls": expr, "expr_making": sorted(self._expr_making.get(c["id"], set()))}

    def default_cast(self) -> list[dict[str, Any]]:
        cast = [c for c in self.cast() if c.get("status", "ready") == "ready" and (c.get("kind") != "ai" or c.get("image"))]
        chosen = [c for c in cast if c.get("default")][:2]
        return chosen or cast[:2]

    def _clean_char_input(self, data: dict[str, Any], old: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        c = dict(old or {})
        for k, n in (("name", 24), ("personality", 800), ("description", 800)):
            if k in data:
                c[k] = str(data.get(k) or "").strip()[:n]
        if data.get("kind") in ("drawn", "ai"):
            c["kind"] = data["kind"]
        if data.get("species") in render.SPECIES:
            c["species"] = data["species"]
        if data.get("accessory") in render.ACCESSORIES:
            c["accessory"] = data["accessory"]
        if "color" in data:
            c["color"] = "#%02X%02X%02X" % render.hex_rgb(data.get("color"), (255, 181, 71))
        if "default" in data:
            c["default"] = bool(data["default"])
        if "refs" in data or "ref" in data:   # reference photos (up to 6)
            raw = data.get("refs") if isinstance(data.get("refs"), list) else [data.get("ref")]
            refs = []
            for r in raw:
                r = str(r or "")
                if re.fullmatch(r"refs/[0-9a-f]{16}\.jpg", r) and (VIDEO_DIR / r).is_file() and r not in refs:
                    refs.append(r)
            c["refs"] = refs[:MAX_REFS]
            c.pop("ref", None)
        if isinstance(data.get("voice"), dict):
            v = data["voice"]
            engine = v.get("engine") if v.get("engine") in ("openai", "soundbox", "mac", "windows") else "openai"
            c["voice"] = {"engine": engine, "voice": str(v.get("voice") or "")[:60], "style": str(v.get("style") or "").strip()[:300],
                          "gender": v.get("gender") if v.get("gender") in ("female", "male", "neutral") else VOICE_GENDER.get(v.get("voice"), ""),
                          "tone": v.get("tone") if v.get("tone") in VOICE_TONES else "natural",
                          "lang": v.get("lang") if v.get("lang") in VOICE_LANGS else "auto",
                          "age": v.get("age") if v.get("age") in VOICE_AGES else "auto"}
        if not c.get("name"):
            raise ReelError("Give the character a name")
        c.setdefault("kind", "drawn")
        c.setdefault("species", "blob")
        c.setdefault("accessory", "none")
        c.setdefault("color", "#FFB547")
        c.setdefault("voice", {"engine": "openai" if self.openai_ready() else "mac", "voice": "marin", "style": ""})
        return c

    def cast_save(self, data: dict[str, Any]) -> dict[str, Any]:
        cid = str(data.get("id") or "")
        with self._state_lock:
            cast = self.cast()
            if cid:
                old = next((c for c in cast if c["id"] == cid), None)
                if not old:
                    raise ReelError("That character isn't there any more")
                new = self._clean_char_input(data, old)
                cast = [new if c["id"] == cid else c for c in cast]
            else:
                new = self._clean_char_input(data)
                new.update(id=pysecrets.token_hex(5), created=_now(), status="ready" if new["kind"] == "drawn" else "needs_picture")
                cast.append(new)
            if new.get("default") and sum(1 for c in cast if c.get("default")) > 2:
                for c in cast:   # at most two default characters: the oldest other one gives way
                    if c.get("default") and c["id"] != new["id"]:
                        c["default"] = False
                        break
            self.ctx.set_state("cast", cast)
        return {**self.status({}), "saved_id": new["id"]}

    def cast_delete(self, data: dict[str, Any]) -> dict[str, Any]:
        cid = str(data.get("id"))
        with self._state_lock:
            cast = self.cast()
            if not any(c["id"] == cid for c in cast):
                raise ReelError("That character isn't there any more")
            self.ctx.set_state("cast", [c for c in cast if c["id"] != cid])
        return self.status({})

    # ----------------------------------------------------------------- trending hashtags

    def find_hashtags(self, data: dict[str, Any]) -> dict[str, Any]:
        """Start looking for trending hashtags in the background; the result shows in status()["hashtags"]."""
        cur = self.ctx.get_state("hashtags") or {}
        if cur.get("running") and time.time() - float(cur.get("started") or 0) < 900:
            raise ReelError("Already looking for hashtags. It takes about a minute.")
        if not self.apify_token():
            raise ReelError("Add your Apify key in Settings first: it reads Instagram for us")
        s = self.settings()
        extra = str(data.get("words") or "").strip()[:200]
        if not (s.get("topic") or extra):
            raise ReelError("Write what your reels are about in Settings, or type a few words to search for")
        self.ctx.set_state("hashtags", {**cur, "running": True, "started": time.time(), "step": "Choosing hashtags to check",
                                        "error": "", "words": extra})
        threading.Thread(target=self._find_hashtags, args=(extra,), daemon=True, name="den-reel-hashtags").start()
        return self.status({})

    def _tag_step(self, text: str) -> None:
        self.ctx.set_state("hashtags", {**(self.ctx.get_state("hashtags") or {}), "step": text})

    def _find_hashtags(self, extra: str) -> None:
        from concurrent.futures import ThreadPoolExecutor
        try:
            s, token = self.settings(), self.apify_token()
            topic = s.get("topic") or extra
            seeds = [clean_tag(w) for w in re.split(r"[\s,]+", extra) if clean_tag(w)] if extra.startswith("#") else []
            if len(seeds) < 3:
                out = self.ask("Reply with JSON only.", TAG_SEED_PROMPT.format(topic=topic, audience=s.get("audience") or "general",
                                                                              language=s.get("language") or "English",
                                                                              extra=extra or "-"), timeout=180)
                seeds += [clean_tag(t) for t in (out.get("hashtags") or []) if clean_tag(t)]
            seeds = list(dict.fromkeys(seeds))[:8]
            if not seeds:
                raise ReelError("Couldn't think of hashtags to start from. Type a few words and try again.")
            # 1. The current top posts on each starting hashtag (one search each, a few at a time).
            self._tag_step(f"Reading top posts on {len(seeds)} hashtags")

            def grab(tag: str) -> tuple[str, list[dict[str, Any]]]:
                try:
                    return tag, clean_posts(apify_items(token, APIFY_ACTOR, {"hashtags": [tag], "resultsType": "reels",
                                                                             "resultsLimit": 12}))
                except ReelError as e:
                    self.ctx.log.info("hashtag %s: %s", tag, e)
                    if "credit" in str(e) or "key" in str(e):
                        raise
                    return tag, []
            with ThreadPoolExecutor(3) as pool:
                found = dict(pool.map(grab, seeds))
            if not any(found.values()):
                raise ReelError("Instagram gave back no posts for these hashtags. Try other words.")
            self._tag_step("Working out which hashtags are hot")
            rows = []
            for tag in seeds:
                ps = found.get(tag) or []
                likes = sorted(x["likes"] for x in ps)
                views = sorted(x["views"] for x in ps if x["views"])
                rows.append({"tag": tag, "checked": True, "found": len(ps), "reels": sum(1 for x in ps if x["video"]),
                             "median_likes": likes[len(likes) // 2] if likes else 0, "top_likes": likes[-1] if likes else 0,
                             "median_views": views[len(views) // 2] if views else 0, "top_views": views[-1] if views else 0,
                             "newest": max((x["posted"] for x in ps if x["posted"]), default=""),
                             "examples": sorted(ps, key=lambda x: -(x["views"] or x["likes"] * 20))[:3]})
            rows.sort(key=lambda r: (r["median_likes"], r["found"]), reverse=True)
            # 2. Other hashtags those top posts use: the more top posts (and likes) they ride on, the hotter.
            seen: dict[str, dict[str, Any]] = {}
            urls: set[str] = set()
            for ps in found.values():
                for x in ps:
                    if x["url"] in urls:
                        continue
                    urls.add(x["url"])
                    for t in x["tags"]:
                        if t in found:
                            continue
                        e = seen.setdefault(t, {"tag": t, "count": 0, "likes": 0})
                        e["count"] += 1
                        e["likes"] += x["likes"]
            more = sorted((e for e in seen.values() if e["count"] >= 2), key=lambda e: (e["count"], e["likes"]), reverse=True)[:40]
            for e in more:
                e["checked"] = False
            self.ctx.set_state("hashtags", {"running": False, "step": "", "error": "", "at": _now(), "topic": topic,
                                            "words": extra, "seeds": seeds, "items": rows, "more": more})
        except Exception as e:  # noqa: BLE001 - shown on the page
            self.ctx.log.warning("hashtag search failed: %s", e)
            self.ctx.set_state("hashtags", {**(self.ctx.get_state("hashtags") or {}), "running": False, "step": "",
                                            "error": str(e) if isinstance(e, ReelError) else "Something went wrong: " + str(e)[:200]})

    def translate(self, data: dict[str, Any]) -> dict[str, Any]:
        """English (or any) text into natural, everyday spoken Hindi in Devanagari, for trying a voice."""
        text = str(data.get("text") or "").strip()[:600]
        if not text:
            raise ReelError("Type some English first, then press Hindi")
        out = self.ask("Reply with JSON only.", TRANSLATE_PROMPT.format(text=text), timeout=120)
        hindi = str(out.get("hindi") or "").strip()[:900]
        if not hindi:
            raise ReelError("Couldn't translate that. Try again.")
        return {"text": hindi}

    def cast_persona(self, data: dict[str, Any]) -> dict[str, Any]:
        """Look up a well-known person or character and write their personality for the cast editor."""
        who = str(data.get("who") or "").strip()[:200]
        if not who:
            raise ReelError("Type who it is first, for example: Lord Ram")
        extra = ("Extra notes from the owner: " + str(data.get("notes"))[:400]) if data.get("notes") else ""
        out = self.ask("Reply with JSON only.", PERSONA_PROMPT.format(who=who, extra=extra, tones=", ".join(VOICE_TONES),
                                                                ages=", ".join(VOICE_AGES)), timeout=180)
        text = str(out.get("personality") or "").strip()[:800]
        if not text:
            raise ReelError("The AI couldn't describe that one. Try a fuller name.")
        return {"personality": text, "gender": out.get("gender") if out.get("gender") in ("female", "male") else "",
                "tone": out.get("tone") if out.get("tone") in VOICE_TONES else "",
                "age": out.get("age") if out.get("age") in VOICE_AGES and out.get("age") != "auto" else ""}

    def cast_design(self, data: dict[str, Any]) -> dict[str, Any]:
        desc = str(data.get("description") or "").strip()
        if not desc:
            raise ReelError("Describe the character first, for example: a shy green frog who loves saving money")
        voices = ", ".join(f"{v} ({VOICE_GENDER.get(v)})" for v, _ in OPENAI_VOICES)
        out = self.ask("Reply with JSON only.", DESIGN_PROMPT.format(desc=desc[:800], voices=voices, tones=", ".join(VOICE_TONES)),
                       timeout=180)
        c = render.clean_char(out)
        voice = out.get("voice") if out.get("voice") in dict(OPENAI_VOICES) else "marin"
        return {"design": {"name": c["name"] if out.get("name") else "", "species": c["species"], "accessory": c["accessory"],
                           "color": c["color"], "personality": str(out.get("personality") or "")[:300],
                           "voice": {"engine": "openai" if self.openai_ready() else "mac", "voice": voice,
                                     "style": str(out.get("voice_style") or "")[:300], "gender": VOICE_GENDER.get(voice, ""),
                                     "tone": out.get("tone") if out.get("tone") in VOICE_TONES else "natural", "lang": "auto"}}}

    def locate_face(self, rel: str) -> Optional[dict[str, Any]]:
        """Ask a vision model where the mouth and eyes are on a character picture, so the video can make it talk."""
        from PIL import Image
        img = Image.open(VIDEO_DIR / rel).convert("RGBA")
        box = img.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()   # same trim as render.load_sprite
        if box:
            img = img.crop(box)
        flat = Image.new("RGB", img.size, (255, 255, 255))
        flat.paste(img, mask=img.getchannel("A"))
        buf = io.BytesIO()
        flat.save(buf, "PNG")
        body = {"model": self.ctx.config.get("vision_model") or "gpt-6.2-sol", "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": FACE_PROMPT},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
                                                        "detail": "high"}}]}]}
        out = json.loads(self._openai("/chat/completions", body, timeout=180).decode("utf-8"))
        return render.clean_face(parse_json(out["choices"][0]["message"]["content"]))

    def face_for(self, c: dict[str, Any]) -> Optional[dict[str, Any]]:
        """The face of an AI character, found once per picture and remembered (None if it has no clear face)."""
        if c.get("kind") != "ai" or not c.get("image"):
            return None
        stored = next((x for x in self.cast() if x["id"] == c.get("id")), None)
        if stored and stored.get("image") == c["image"] and stored.get("face_for") == c["image"]:
            return stored.get("face")
        try:
            face = self.locate_face(c["image"])
        except Exception as e:
            self.ctx.log.warning("Couldn't find the face of %s: %s", c.get("name"), e)
            return None
        if stored and stored.get("image") == c["image"]:
            self._update("cast", stored["id"], face=face, face_for=c["image"])
        return face

    def cast_talk(self, data: dict[str, Any]) -> dict[str, Any]:
        """Give an existing AI character its painted open mouth (in the background)."""
        c = self._get("cast", data.get("id"))
        if c.get("kind") != "ai" or not c.get("image"):
            raise ReelError("This is for AI-picture characters")
        if not self.openai_ready():
            raise ReelError("This needs an OpenAI key in the Den (AI providers page)")
        busy = self._expr_making.setdefault(c["id"], set())
        if "talk" in busy:
            raise ReelError("Already painting it - give it a minute")
        busy.add("talk")

        def work():
            try:
                rel = c["image"]
                talk = self._make_talk(c, rel, self.face_for(c))
                cur = next((x for x in self.cast() if x["id"] == c["id"]), None)
                if cur and cur.get("image") == rel:
                    self._update("cast", c["id"], talk=talk, error="" if talk else
                                 "Couldn't paint a matching open mouth this time - the drawn mouth is used. Try again.")
            finally:
                busy.discard("talk")
        threading.Thread(target=work, daemon=True, name="den-reel-talk").start()
        return self.status({})

    def cast_expressions(self, data: dict[str, Any]) -> dict[str, Any]:
        """Have the AI redraw a picture character with other faces (surprised, sad...), in the background."""
        c = self._get("cast", data.get("id"))
        if c.get("kind") != "ai" or not c.get("image"):
            raise ReelError("Expressions are for AI-picture characters - drawn characters already change their face")
        if not self.openai_ready():
            raise ReelError("Expressions need an OpenAI key in the Den (AI providers page)")
        want = [m for m in (data.get("moods") or list(EXPRESSIONS)) if m in EXPRESSIONS]
        busy = self._expr_making.setdefault(c["id"], set())
        want = [m for m in want if m not in busy]
        if not want:
            raise ReelError("Those faces are already being drawn - give it a minute")
        busy.update(want)
        base = c["image"]

        def one(mood: str) -> None:
            try:
                rel = f"chars/{c['id']}-{mood}-{pysecrets.token_hex(3)}.png"
                self.paint(EXPR_PROMPT.format(how=EXPRESSIONS[mood]), VIDEO_DIR / rel, "1024x1536", transparent=True,
                           ref=VIDEO_DIR / base)
                render.load_sprite(VIDEO_DIR / rel)
                try:
                    face = self.locate_face(rel)
                except Exception:
                    face = None
                with self._state_lock:
                    cur = next((x for x in self.cast() if x["id"] == c["id"]), None)
                    if cur and cur.get("image") == base:   # still the same character picture
                        self._update("cast", c["id"], expressions={**(cur.get("expressions") or {}), mood: {"image": rel, "face": face}})
            except Exception as e:
                if not isinstance(e, ReelError):
                    self.ctx.log.exception("Expression drawing failed")
                self._update("cast", c["id"], error=f"Couldn't draw the {mood} face: {str(e)[:200]}")
            finally:
                busy.discard(mood)

        def work():
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=3) as pool:   # three faces at a time
                list(pool.map(one, want))
        threading.Thread(target=work, daemon=True, name="den-reel-expr").start()
        return self.status({})

    def live_char(self, c: dict[str, Any]) -> dict[str, Any]:
        """A character as it is now in Characters (face and expressions included), for making a video."""
        if c.get("kind") != "ai":
            return c
        stored = next((x for x in self.cast() if x["id"] == c.get("id")), None)
        same = bool(stored and stored.get("image") == c.get("image"))
        expr = (stored.get("expressions") or {}) if same else {}
        return {**c, "face": self.face_for(c), "expressions": expr, "talk": (stored.get("talk") or "") if same else ""}

    def cast_photo(self, data: dict[str, Any]) -> dict[str, Any]:
        """Keep an uploaded reference picture (sent as a data URL), shrunk to a small JPEG."""
        from PIL import Image, ImageOps
        raw = str(data.get("image") or "")
        if "," in raw[:100]:
            raw = raw.split(",", 1)[1]
        try:
            img = Image.open(io.BytesIO(base64.b64decode(raw, validate=False)))
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                bg = Image.new("RGB", img.size, (255, 255, 255))
                bg.paste(img, mask=img.split()[-1])
                img = bg
            img = img.convert("RGB")
            img.thumbnail((1024, 1024))
        except Exception:
            raise ReelError("That file isn't a picture the Den can open. Try a JPG or PNG.")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=88)
        rel = f"refs/{hashlib.sha256(buf.getvalue()).hexdigest()[:16]}.jpg"
        (VIDEO_DIR / "refs").mkdir(parents=True, exist_ok=True)
        (VIDEO_DIR / rel).write_bytes(buf.getvalue())
        return {"ref": rel, "url": VIDEO_URL + rel}

    def _auto_cast(self) -> list[dict[str, Any]]:
        """Characters the AI designed itself, ready to reuse (newest first)."""
        return [c for c in self.cast() if c.get("auto") and c.get("image") and c.get("status", "ready") == "ready"][::-1]

    def _voice_for(self, gender: str, age: str, tone: str) -> dict[str, Any]:
        gender = gender if gender in ("female", "male") else "female"
        lively = tone in ("cheerful", "energetic", "funny", "friendly")
        calm = tone in ("calm", "storyteller", "serious")
        pick = {("female", True): "real-ananya", ("female", False): "real-meera" if calm else "real-priya",
                ("male", True): "real-kabir", ("male", False): "real-vikram" if calm else "real-rahul"}[(gender, lively)]
        if age == "elder":
            pick = "real-meera" if gender == "female" else "real-vikram"
        lang = {"Hindi": "hindi", "Hinglish": "hinglish"}.get(self.settings().get("language") or "", "auto")
        return {"engine": "openai", "voice": pick, "style": "", "gender": gender,
                "tone": tone if tone in VOICE_TONES else "friendly", "lang": lang, "age": age if age in VOICE_AGES else "auto"}

    def _draw_now(self, c: dict[str, Any], desc: str, style: str) -> str:
        """Draw a character picture and find its face, right now (used while making a reel)."""
        rel = f"chars/{c['id']}-{pysecrets.token_hex(4)}.png"
        self.paint(CHAR_IMAGE_PROMPT.format(desc=desc[:800], style=style), VIDEO_DIR / rel, "1024x1536", transparent=True)
        render.load_sprite(VIDEO_DIR / rel)
        try:   # remembered on the character, so its mouth moves in every video
            c["face"], c["face_for"] = self.locate_face(rel), rel
        except Exception as e:  # noqa: BLE001
            self.ctx.log.warning("Couldn't find the face of %s: %s", c.get("name"), e)
        c["talk"] = self._make_talk(c, rel, c.get("face"))
        return rel

    def _make_talk(self, c: dict[str, Any], rel: str, face: Optional[dict[str, Any]]) -> str:
        """Paint the character with its mouth open and keep just the mouth area (see render.merge_talk). '' if it fails."""
        if not face:
            return ""
        raw = VIDEO_DIR / f"chars/{c['id']}-open-raw-{pysecrets.token_hex(3)}.png"
        out = f"chars/{c['id']}-talk-{pysecrets.token_hex(4)}.png"
        try:
            self.paint(TALK_PROMPT, raw, "1024x1536", transparent=True, ref=VIDEO_DIR / rel)
            if render.merge_talk(VIDEO_DIR / rel, raw, face, VIDEO_DIR / out):
                return out
            self.ctx.log.info("open-mouth picture of %s didn't line up; using the drawn mouth", c.get("name"))
        except Exception as e:  # noqa: BLE001
            self.ctx.log.warning("open-mouth picture of %s failed: %s", c.get("name"), e)
        finally:
            raw.unlink(missing_ok=True)
        return ""

    def _cast_for(self, raw: dict[str, Any], look: dict[str, Any]) -> list[dict[str, Any]]:
        """The characters the AI asked for: reuse ones it made before, draw the new ones (in parallel) and save them in
        Characters so they can come back in later reels."""
        from concurrent.futures import ThreadPoolExecutor
        wanted = [w for w in (raw.get("characters") or []) if isinstance(w, dict)][:3]
        if not wanted:
            return self.default_cast()
        have = {c["id"]: c for c in self.cast()}
        out: list[Optional[dict[str, Any]]] = []
        todo = []
        for w in wanted:
            old = have.get(str(w.get("reuse") or ""))
            if old and old.get("image"):
                out.append(old)
                continue
            look_text = str(w.get("look") or w.get("name") or "a cute cartoon animal").strip()[:600]
            c = {"id": pysecrets.token_hex(5), "name": str(w.get("name") or "Friend").strip()[:24], "kind": "ai", "auto": True,
                 "description": look_text, "personality": str(w.get("personality") or "").strip()[:300], "status": "ready",
                 "created": _now(), "default": False,
                 "voice": self._voice_for(str(w.get("gender") or ""), str(w.get("age") or ""), str(w.get("tone") or ""))}
            out.append(c)
            todo.append(c)
        if todo:
            self._set_job(message="Designing " + ", ".join(c["name"] for c in todo) + "…")

            def draw(c: dict[str, Any]) -> None:
                try:
                    c["image"] = self._draw_now(c, c["description"], look["art_style"])
                except Exception as e:  # noqa: BLE001
                    self.ctx.log.warning("designing %s failed: %s", c["name"], e)
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(draw, todo))
            made = [c for c in todo if c.get("image")]
            if made:
                with self._state_lock:
                    self.ctx.set_state("cast", self._list("cast") + made)
        chars = [c for c in out if c and (c.get("image") or c.get("kind") != "ai")]
        if len(chars) < len(wanted):
            raise ReelError("Couldn't draw the characters for this reel - try again")
        return [self.live_char(c) for c in chars]

    def cast_draw(self, data: dict[str, Any]) -> dict[str, Any]:
        """Draw an AI character picture in the background; the character shows "drawing" until it's done."""
        c = self._get("cast", data.get("id"))
        desc = str(data.get("description") or c.get("description") or "").strip()
        refs = [VIDEO_DIR / r for r in (c.get("refs") or ([c["ref"]] if c.get("ref") else [])) if (VIDEO_DIR / r).is_file()]
        ref = refs or None
        if not desc and not ref:
            raise ReelError("Describe what the character looks like, or add a photo, first")
        if c["id"] in self._drawing:
            raise ReelError("It's already being drawn - give it a minute")
        style = str(data.get("style") or self.settings()["look"]["art_style"])
        self._update("cast", c["id"], description=desc[:800], kind="ai", error="")
        self._drawing.add(c["id"])

        def work():
            try:
                rel = f"chars/{c['id']}-{pysecrets.token_hex(4)}.png"
                if ref:
                    prompt = CHAR_REF_PROMPT.format(desc=("Details from the owner: " + desc[:800] + ". ") if desc else "", style=style)
                else:
                    prompt = CHAR_IMAGE_PROMPT.format(desc=desc[:800], style=style)
                self.paint(prompt, VIDEO_DIR / rel, "1024x1536", transparent=True, ref=ref)
                render.load_sprite(VIDEO_DIR / rel)   # make sure it opens
                self._update("cast", c["id"], image=rel, kind="ai", status="ready", error="", expressions={}, talk="")
                face = self.face_for({**c, "image": rel, "kind": "ai"})   # so its mouth can move in videos
                talk = self._make_talk(c, rel, face)
                cur = next((x for x in self.cast() if x["id"] == c["id"]), None)
                if talk and cur and cur.get("image") == rel:
                    self._update("cast", c["id"], talk=talk)
            except Exception as e:
                if not isinstance(e, ReelError):
                    self.ctx.log.exception("Character drawing failed")
                self._update("cast", c["id"], status="failed" if not c.get("image") else "ready", error=str(e)[:300])
            finally:
                self._drawing.discard(c["id"])
        threading.Thread(target=work, daemon=True, name="den-reel-draw").start()
        return self.status({})

    def voice_preview(self, data: dict[str, Any]) -> dict[str, Any]:
        voice = data.get("voice") if isinstance(data.get("voice"), dict) else {}
        text = str(data.get("text") or "").strip()[:600]
        if not text:
            lang = voice.get("lang") if voice.get("lang") in ("hindi", "hinglish") else "english"
            text = VOICE_SAMPLES[lang][TONE_SAMPLE.get(voice.get("tone"), "fun")]
        speed = float(data.get("speed") or 1.0)
        if voice.get("engine") == "openai":
            path = self.ai_voice(text, voice, speed)
            return {"url": VIDEO_URL + "cache/" + path.name}
        if voice.get("engine") == "soundbox":
            path = self.soundbox_voice(text, voice, speed)
            return {"url": VIDEO_URL + "cache/" + path.name}
        out = VIDEO_DIR / "cache" / f"m-{_sha(voice, text, speed)}"
        out.parent.mkdir(parents=True, exist_ok=True)
        raw = render.system_voice(text, str(voice.get("voice") or ""), out, speed)
        if not raw:
            raise ReelError("This computer has no voice of its own to play")
        mp3 = out.with_suffix(".m4a")
        import subprocess
        subprocess.run([self.ffmpeg() or "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), str(mp3)], capture_output=True, timeout=60)
        Path(raw).unlink(missing_ok=True)
        return {"url": VIDEO_URL + "cache/" + mp3.name}

    # ----------------------------------------------------------------- status and settings

    def status(self, data: dict[str, Any]) -> dict[str, Any]:
        s = self.settings()
        token = s.get("apify_token") or ""
        return {"settings": {**s, "apify_token": "", "apify_saved": bool(token),
                             "apify_hint": ("…" + token[-4:]) if len(token) > 8 else ""},
                "ready": self.readiness(), "job": dict(self._job), "warnings": list(self._warnings[-3:]),
                "research": self.ctx.get_state("research") or {"items": [], "at": "", "source": ""},
                "insights": self.ctx.get_state("insights") or {},
                "hashtags": self.ctx.get_state("hashtags") or {},
                "cast": [self._char_view(c) for c in self.cast()],
                "drafts": [self._draft_view(d) for d in self._list("drafts")],
                "voices": {"openai": [{"id": v, "label": l, "gender": VOICE_GENDER.get(v, "")} for v, l in OPENAI_VOICES],
                           "tones": [{"id": k, "label": l} for k, (l, _) in VOICE_TONES.items()],
                           "ages": [{"id": k, "label": l} for k, (l, _) in VOICE_AGES.items()],
                           "langs": [{"id": k, "label": l} for k, (l, _) in VOICE_LANGS.items()],
                           "script_langs": [{"id": k, "label": l} for k, l in SCRIPT_LANGS.items()],
                           "mac": [{"id": v, "label": v} for v in (render.mac_voices() if render.voice_engine() == "mac" else [])],
                           "soundbox": self.soundbox_voices()},
                "art_styles": [{"id": k, "label": l, "style": st} for k, (l, st) in ART_STYLES.items()],
                "options": {"species": list(render.SPECIES), "accessories": list(render.ACCESSORIES), "moods": list(render.MOODS),
                            "captions": list(render.CAPTIONS), "lengths": list(LENGTHS), "tones": list(TONES)},
                "reels": [{**r, "video_url": VIDEO_URL + r["video"] if r.get("video") else "",
                           "poster_url": VIDEO_URL + r["poster"] if r.get("poster") else ""} for r in self.reels()]}

    def save_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        s = self.settings()
        for k in ("topic", "audience", "hashtags", "likes", "language"):
            if k in data:
                s[k] = str(data[k] or "").strip()[:1000]
        if data.get("explore") in ("mine", "explore", "both"):
            s["explore"] = data["explore"]
        if data.get("characters") in ("mine", "design"):
            s["characters"] = data["characters"]
        if "my_account" in data:
            s["my_account"] = (usernames_of(data["my_account"]) or [""])[0]
        if "competitors" in data:
            s["competitors"] = " ".join(usernames_of(data["competitors"]))
        if "count" in data:
            try:
                s["count"] = max(1, min(10, int(data["count"])))
            except (TypeError, ValueError):
                raise ReelError("How many reels? Give a number from 1 to 10")
        if "auto_daily" in data:
            s["auto_daily"] = bool(data["auto_daily"])
        if "look" in data:
            s["look"] = clean_look(data["look"], s["look"])
        if data.get("apify_token") is not None and str(data.get("apify_token")).strip():
            s["apify_token"] = str(data["apify_token"]).strip()[:200]
        if data.get("clear_apify"):
            s["apify_token"] = ""
        self.ctx.set_state("settings", s)
        return self.status({})

    # ----------------------------------------------------------------- jobs

    def _begin(self, kind: str, message: str, fn: Callable[[], None], needs_video: bool = False) -> None:
        if not self._lock.acquire(blocking=False):
            raise ReelError("Reel Studio is busy with something else - wait for it to finish or stop it")
        ready = self.readiness()
        if needs_video and (not ready["ffmpeg"] or not ready["pillow"]):
            self._lock.release()
            raise ReelError("The video maker isn't set up on this computer (FFmpeg or Pillow is missing)")
        self._cancel.clear()
        self._warnings = []
        self._set_job(running=True, kind=kind, step="starting", message=message, progress=0.0, error="", started=_now())

        def work():
            try:
                fn()
                self._set_job(running=False, step="done", message="Done", progress=1.0, finished=_now())
            except Exception as e:
                if not isinstance(e, (ReelError, render.RenderError)):
                    self.ctx.log.exception("Reel Studio job failed")
                self._set_job(running=False, step="error", message="", error=str(e), finished=_now())
            finally:
                self._tidy_after_job()
                self._lock.release()
        self._worker = threading.Thread(target=work, daemon=True, name="den-reel-studio-job")
        self._worker.start()

    def _tidy_after_job(self) -> None:
        """Anything left half-way is marked so it doesn't look stuck."""
        with self._state_lock:
            for key, busy, to in (("reels", ("writing", "making"), "failed"), ("drafts", ("writing", "painting", "making"), "editing")):
                items = self._list(key)
                changed = False
                for it in items:
                    if it.get("status") in busy:
                        it["status"] = to
                        if key == "reels":
                            it["error"] = it.get("error") or "Stopped before it was finished"
                        changed = True
                if changed:
                    self.ctx.set_state(key, items)

    def _check(self) -> None:
        if self._cancel.is_set():
            raise ReelError("Stopped")

    def cancel(self, data: dict[str, Any]) -> dict[str, Any]:
        if self._job["running"]:
            self._cancel.set()
            self._set_job(message="Stopping…")
        return self.status({})

    # ----------------------------------------------------------------- automatic runs

    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        steps = data.get("steps") or "all"
        if steps not in ("all", "research", "write"):
            raise ReelError("Unknown step")
        if not self.settings().get("topic"):
            raise ReelError("First tell Reel Studio what your reels are about (the topic)")
        once = hashtags_of(data.get("hashtags")) if data.get("hashtags") else None  # this run only, not saved
        self._begin("run", "Starting…", lambda: self._pipeline(steps, data.get("count"), once), needs_video=steps != "research")
        return self.status({})

    def _pipeline(self, steps: str, count: Any, tags: Optional[list[str]] = None) -> None:
        if steps in ("all", "research"):
            self._research(tags)
            self._check()
            self._analyse()
        if steps in ("all", "write"):
            self._check()
            self._write_and_make(count)

    def _topic(self) -> str:
        s = self.settings()
        mode, own = s.get("explore") or "mine", s.get("topic") or ""
        if mode == "explore" or (mode == "both" and not own):
            return EXPLORE_TOPIC
        if mode == "both":
            return EXPLORE_TOPIC + " One pillar (about 30%) stays on the owner's own topic: " + own
        return own or "general"

    def _discovery_tags(self) -> list[str]:
        """When exploring, the AI picks hashtags where different kinds of cartoon reels are trending."""
        s = self.settings()
        try:
            out = self.ask("Reply with JSON only.", TAG_SEED_PROMPT.format(
                topic="trending cartoon and animated reels of every kind: stories with a lesson, rhymes, funny animal skits, "
                      "kids' learning, facts, festivals, motivation", audience=s.get("audience") or "general",
                language=s.get("language") or "English", extra="cover different niches, one or two hashtags each"), timeout=180)
            return [clean_tag(t) for t in (out.get("hashtags") or []) if clean_tag(t)][:6]
        except Exception:  # noqa: BLE001
            return ["cartoonreels", "moralstories", "3danimation", "kidsstories", "funnyanimals", "animation"]

    def _research(self, only_tags: Optional[list[str]] = None) -> None:
        """Social listening, like a brand team: the top reels on our hashtags, the latest reels of the accounts we
        benchmark against, and our own reels. Each reel gets outlier / engagement numbers, and the best ones are
        listened to so the AI can study their actual hooks."""
        from concurrent.futures import ThreadPoolExecutor
        s = self.settings()
        tags, comps, mine = only_tags or hashtags_of(s.get("hashtags")), usernames_of(s.get("competitors")), s.get("my_account") or ""
        token = self.apify_token()
        if token and not only_tags and s.get("explore") in ("explore", "both"):
            self._set_job(step="research", message="Choosing where to explore…", progress=0.03)
            keep = tags[:4] if s.get("explore") == "both" else []
            tags = list(dict.fromkeys(keep + self._discovery_tags()))[:8]
        if not token or not (tags or comps or mine):
            self.ctx.set_state("research", {"items": [], "at": _now(), "source": "ai",
                                            "note": "No live research: " + ("add an Apify key" if not token else
                                                    "pick hashtags (Research tab) or add accounts to learn from (Settings)")
                                            + " to study real top reels. The AI used its own knowledge instead."})
            return
        today = _now()[:10]
        self._set_job(step="research", message="Reading top reels on your hashtags and accounts…", progress=0.05)

        def by_tag(tag: str) -> list[dict[str, Any]]:
            try:
                return score_posts(clean_posts(apify_items(token, APIFY_ACTOR, {"hashtags": [tag], "resultsType": "reels",
                                                                                "resultsLimit": 15})), "#" + tag, today)
            except ReelError as e:
                if "credit" in str(e) or "key" in str(e):
                    raise
                self.ctx.log.info("research #%s: %s", tag, e)
                return []

        def by_accounts(names: list[str], limit: int) -> list[dict[str, Any]]:
            if not names:
                return []
            try:
                posts = clean_posts(apify_items(token, APIFY_REELS, {"username": names, "resultsLimit": limit,
                                                                     "skipPinnedPosts": True}))
            except ReelError as e:
                if "credit" in str(e) or "key" in str(e):
                    raise
                self.ctx.log.info("research accounts: %s", e)
                return []
            for p in posts:
                p["video"] = True
            rows = []
            for n in names:
                rows += score_posts([p for p in posts if p["owner"].lower() == n], "@" + n, today)
            return rows
        with ThreadPoolExecutor(4) as pool:
            tag_jobs = [pool.submit(by_tag, t) for t in tags]
            comp_job = pool.submit(by_accounts, comps, 12)
            own_job = pool.submit(by_accounts, [mine] if mine else [], 15)
            tag_rows = [r for j in tag_jobs for r in j.result()]
            comp_rows, own_rows = comp_job.result(), own_job.result()
        self._check()
        seen, market = set(), []
        for r in sorted(tag_rows + comp_rows, key=lambda r: (-r["outlier"], -r["views"])):
            if r["url"] not in seen:
                seen.add(r["url"])
                market.append(r)
        top = market[:24]
        # Listen to the hooks of the stand-out reels.
        listen = [r for r in top if r.get("video_url")][:10]
        self._set_job(step="research", message=f"Listening to the hooks of the {len(listen)} stand-out reels…", progress=0.12)
        with ThreadPoolExecutor(4) as pool:
            for r, words in zip(listen, pool.map(lambda r: self._reel_words(r["video_url"]), listen)):
                r["spoken"] = words
        own_bench = benchmarks_of(own_rows)
        keep = ("url", "owner", "caption", "views", "likes", "comments", "seconds", "posted", "group", "outlier", "er", "cpk",
                "per_day", "spoken")
        slim = lambda r: {k: r.get(k, "") for k in keep}  # noqa: E731
        self.ctx.set_state("research", {
            "items": [slim(r) for r in top], "at": _now(), "source": "apify", "tags": tags, "comps": comps,
            "benchmarks": benchmarks_of(market), "by_group": {g: benchmarks_of([r for r in market if r["group"] == g])
                                                              for g in dict.fromkeys(r["group"] for r in market)},
            "own": {"account": mine, "bench": own_bench,
                    "reels": [slim(r) for r in sorted(own_rows, key=lambda r: -r["views"])[:15]]} if mine else {},
            "note": f"{len(market)} reels studied from {len(tags)} hashtags and {len(comps)} accounts"
                    + (f", plus {len(own_rows)} of your own" if mine else "") + ". Stand-out reels first."})

    def _analyse(self) -> None:
        s = self.settings()
        self._set_job(step="analyse", message="Building your content strategy, like a brand social team…", progress=0.2)
        res = self.ctx.get_state("research") or {}
        items = res.get("items") or []
        fmt = lambda n: f"{n:,}"  # noqa: E731
        parts = []
        b = res.get("benchmarks") or {}
        if b:
            parts.append(f"NICHE BENCHMARKS ({b['reels']} reels): typical views {fmt(b['typical_views'])}, top 10% {fmt(b['top10_views'])}, "
                         f"typical engagement {b['typical_er']}% ((likes+comments)/views), {b['typical_cpk']} comments per 1,000 views, "
                         f"{b['winners']} reels at 2x+ their group, winners are typically {b['winner_seconds']}s long.")
            parts.append("BY HASHTAG / ACCOUNT:\n" + "\n".join(
                f"- {g}: typical {fmt(x['typical_views'])} views, top 10% {fmt(x['top10_views'])}, engagement {x['typical_er']}%"
                for g, x in (res.get("by_group") or {}).items() if x))
        if items:
            rows = []
            for r in items[:20]:
                line = (f"- {r['outlier']}x outlier in {r['group']} | {fmt(r['views'])} views | engagement {r['er']}% | "
                        f"{r['cpk']} comments/1k | {r['seconds']}s | {fmt(r['per_day'])} views/day | @{r['owner']} | posted {r['posted']}\n"
                        f"  Caption: {r['caption'][:250]!r}")
                if r.get("spoken"):
                    line += f"\n  Spoken in the first 30s: {r['spoken'][:400]!r}"
                rows.append(line)
            parts.append("STAND-OUT REELS (biggest outliers first):\n" + "\n".join(rows))
        own = res.get("own") or {}
        if own.get("reels"):
            ob = own.get("bench") or {}
            parts.append(f"OUR OWN ACCOUNT @{own['account']}: typical {fmt(ob.get('typical_views', 0))} views, engagement "
                         f"{ob.get('typical_er', 0)}%.\n" + "\n".join(
                             f"- {fmt(r['views'])} views, {r['er']}% engagement, {r['seconds']}s, {r['posted']}: {r['caption'][:160]!r}"
                             for r in own["reels"][:12]))
        made = [r for r in self.reels()[:20] if r.get("status") == "posted"]
        if made:
            parts.append("REELS WE POSTED RECENTLY (titles): " + "; ".join(r.get("title", "") for r in made))
        if s.get("likes"):
            parts.append("THE OWNER LIKES REELS LIKE: " + s["likes"])
        if not items:
            parts.append("No live reel data this time: use what you know about Instagram Reels in this niche right now.")
        if s.get("characters") == "design":
            cast = ("new cartoon characters are designed for each reel (cute, with voices that fit them); recurring ones for series"
                    + ("; already made: " + "; ".join(c["name"] + " (" + (c.get("description") or "")[:60] + ")" for c in self._auto_cast()[:8])
                       if self._auto_cast() else ""))
        else:
            cast = "; ".join(f"{c['name']} ({c.get('personality') or 'friendly'})" for c in self.default_cast()) or "none yet"
        prompt = STRATEGY_PROMPT.format(topic=self._topic(), audience=s.get("audience") or "general Instagram users",
                                        language=s.get("language") or "English", cast=cast, data="\n\n".join(parts))
        strategy = clean_strategy(self.ask("Reply with JSON only.", prompt, timeout=600))
        if not strategy["calendar"] and not strategy["summary"]:
            raise ReelError("The AI didn't send back a usable strategy - try again")
        strategy["at"] = _now()
        strategy["from_data"] = bool(items)
        strategy["benchmarks"] = b
        self.ctx.set_state("insights", strategy)

    def _insights_text(self) -> str:
        ins = self.ctx.get_state("insights") or {}
        if not ins:
            return "(no research yet - use what you know works on Instagram Reels)"
        parts = [ins.get("summary", "")]
        aud = ins.get("audience") or {}
        if aud.get("persona"):
            parts.append("Audience: " + aud["persona"] + (" Pains: " + "; ".join(aud.get("pains") or []) if aud.get("pains") else "")
                         + (" How they talk: " + aud["language"] if aud.get("language") else ""))
        if ins.get("hook_patterns"):
            parts.append("Hooks that work:\n" + "\n".join(f"- {h['pattern']} (e.g. {h.get('ours') or h.get('example')})"
                                                          for h in ins["hook_patterns"]))
        elif ins.get("hooks"):
            parts.append("Hooks:\n" + "\n".join("- " + x for x in ins["hooks"]))
        if ins.get("formats") and isinstance(ins["formats"][0], dict):
            parts.append("Formats:\n" + "\n".join(f"- {f['name']}: {f['how']}" for f in ins["formats"]))
        elif ins.get("formats"):
            parts.append("Formats:\n" + "\n".join("- " + x for x in ins["formats"]))
        if (ins.get("posting") or {}).get("length"):
            parts.append("Length: " + ins["posting"]["length"])
        for k, label in (("dos", "Do"), ("donts", "Don't")):
            if ins.get(k):
                parts.append(label + ":\n" + "\n".join("- " + x for x in ins[k]))
        if not ins.get("hook_patterns") and ins.get("tips"):
            parts.append("Tips:\n" + "\n".join("- " + x for x in ins["tips"]))
        return "\n\n".join(p for p in parts if p)

    def _next_slots(self, n: int) -> list[dict[str, Any]]:
        return [c for c in ((self.ctx.get_state("insights") or {}).get("calendar") or []) if not c.get("used")][:n]

    def _mark_slot(self, day: int, reel_id: str) -> None:
        ins = self.ctx.get_state("insights") or {}
        for c in ins.get("calendar") or []:
            if c.get("day") == day:
                c["used"] = reel_id or "draft"
        self.ctx.set_state("insights", ins)

    @staticmethod
    def _slot_brief(c: dict[str, Any]) -> str:
        return (f"{c['idea']} Content pillar: {c['pillar']}. Format: {c['format']}. Goal of this reel: {c['goal']}. "
                f"Open with this hook (or a sharper version of it): {c['hook']}"
                + (f" Characters: {c['characters']}." if c.get("characters") else ""))

    def plan_use(self, data: dict[str, Any]) -> dict[str, Any]:
        """Turn one day of the content calendar into a reel: made automatically, or opened as a step-by-step draft."""
        try:
            day = int(data.get("day"))
        except (TypeError, ValueError):
            raise ReelError("Which day of the plan?")
        slot = next((c for c in ((self.ctx.get_state("insights") or {}).get("calendar") or []) if c.get("day") == day), None)
        if not slot:
            raise ReelError("That day isn't in the plan any more - refresh the page")
        if data.get("mode") == "draft":
            out = self.draft_new({"idea": self._slot_brief(slot)})
            self._mark_slot(day, "draft")
            return {**self.status({}), "draft_id": out["draft_id"]}
        self._begin("run", "Writing the reel for day " + str(day) + "…", lambda: self._write_and_make(1, [slot]), needs_video=True)
        return self.status({})

    def _write(self, cast: list[dict[str, Any]], count: int, about: str = "", tone: str = "funny", length: str = "medium",
               extra: str = "", language: str = "") -> list[dict[str, Any]]:
        s = self.settings()
        if not language:
            langs = [SCRIPT_LANG_FOR_VOICE.get(((c.get("voice") or {}).get("lang")) or "") for c in cast]
            language = next((x for x in langs if x), "")
        if language == "Hinglish":
            language = "Hinglish: everyday mix of Hindi and English, written in English (Roman) letters"
        elif language == "Hindi":
            language = "Hindi, written in Devanagari script"
        recent = [r.get("title", "") for r in self.reels()[:30] if r.get("title")]
        avoid = ("- Don't repeat these earlier reels: " + "; ".join(recent)) if recent and not extra else ""
        cast_text = "\n".join(f"{i}: {c['name']} - {c.get('personality') or 'friendly'}" for i, c in enumerate(cast))
        if not cast:   # the AI designs the characters itself
            have = self._auto_cast()[:15]
            reuse = ("Characters you designed before (reuse by id): " + "; ".join(
                f"{c['id']} = {c['name']}: {(c.get('description') or '')[:120]}" for c in have)) if have else ""
            cast_text = "(none fixed - see CHARACTERS below)"
            extra = DESIGN_CAST_RULES.format(reuse=reuse, tones=", ".join(VOICE_TONES)) + extra
        topic = self._topic() if s.get("explore") in ("explore", "both") else s["topic"]
        n, secs, words = LENGTHS.get(length, LENGTHS["medium"])
        prompt = WRITE_PROMPT.format(topic=topic or "whatever the idea below is about", audience=s.get("audience") or "general Instagram users",
                                     language=language or s.get("language") or "English", insights=self._insights_text(), cast=cast_text,
                                     count=count, about=("The reel is about: " + about) if about else "", tone=TONES.get(tone, TONES["funny"]),
                                     scenes=n, seconds=secs, words=words, avoid=avoid) + extra
        return [r for r in (self.ask("Reply with JSON only.", prompt, timeout=420).get("reels") or []) if isinstance(r, dict)]

    def _write_and_make(self, count: Any, slots: Optional[list[dict[str, Any]]] = None) -> None:
        try:
            count = max(1, min(10, int(count or self.settings().get("count") or 3)))
        except (TypeError, ValueError):
            count = 3
        slots = slots if slots is not None else self._next_slots(count)
        design = self.settings().get("characters") == "design" and self.openai_ready()
        cast = [] if design else self.default_cast()
        if not cast and not design:
            raise ReelError("There are no ready characters - add one in Characters")
        look = self.settings()["look"]

        def build(raw: dict[str, Any]) -> Optional[dict[str, Any]]:
            chars = self._cast_for(raw, look) if design else cast
            scenes = clean_scenes(raw.get("scenes"), len(chars)) if chars else []
            return self._new_reel(raw, chars, scenes, look) if scenes else None
        self._set_job(step="write", message=f"Writing {count} new reel{'s' if count > 1 else ''}…", progress=0.3)
        drafts = []
        if slots:
            # One reel per day of the content plan, each with its own pillar, format, hook and goal.
            for i, slot in enumerate(slots[:count]):
                self._check()
                self._set_job(message=f"Writing reel {i + 1} of {min(count, len(slots))} from your plan (day {slot['day']})…")
                for raw in self._write(cast, 1, about=self._slot_brief(slot))[:1]:
                    d = build(raw)
                    if d:
                        d["plan"] = {"day": slot["day"], "pillar": slot["pillar"], "goal": slot["goal"]}
                        drafts.append(d)
                        self._mark_slot(slot["day"], d["id"])
        else:
            for raw in self._write(cast, count)[:count]:
                d = build(raw)
                if d:
                    drafts.append(d)
        if not drafts:
            raise ReelError("The AI didn't write any usable reels - try again")
        self._add_reels(drafts)
        for i, d in enumerate(drafts):
            self._check()
            if look["background"] == "ai":
                self._set_job(step="paint", message=f"Painting backgrounds for “{d['title']}”…")
                d["scenes"] = self._paint_scenes(d["scenes"], look)
                self._update("reels", d["id"], scenes=d["scenes"])
            self._make(d, i, len(drafts))

    def _new_reel(self, raw: dict[str, Any], cast: list[dict[str, Any]], scenes: list[dict[str, Any]], look: dict[str, Any]) -> dict[str, Any]:
        tags = [str(t).strip().lstrip("#") for t in (raw.get("hashtags") or []) if str(t).strip()][:12]
        return {"id": pysecrets.token_hex(6), "title": str(raw.get("title") or "Untitled reel")[:120],
                "caption": str(raw.get("caption") or "")[:2000], "hashtags": tags,
                "cast": [render.clean_char(c, i) for i, c in enumerate(cast)], "scenes": scenes, "look": look, "status": "writing",
                "created": _now(), "video": "", "poster": "", "seconds": 0, "error": ""}

    def _paint_scenes(self, scenes: list[dict[str, Any]], look: dict[str, Any], only: Optional[int] = None) -> list[dict[str, Any]]:
        """Give every scene an AI-painted background. Scenes in the same setting share one picture, and a picture
        for the same setting and style is reused from earlier reels (no second cost)."""
        painted: dict[str, str] = {}
        scenes = [dict(s) for s in scenes]
        todo = [i for i, s in enumerate(scenes) if (only is None and not s.get("bg_image")) or only == i]
        for n, i in enumerate(todo):
            self._check()
            sc = scenes[i]
            setting = (sc.get("setting") or "a bright simple room").strip()
            key = setting.lower()
            if key in painted and only is None:
                sc["bg_image"] = painted[key]
                continue
            salt = pysecrets.token_hex(3) if only is not None else ""
            rel = f"bg/{_sha(setting, look['art_style'], salt)}.png"
            if not (VIDEO_DIR / rel).exists():
                self._set_job(message=f"Painting background {n + 1} of {len(todo)}: {setting}")
                self.paint(BG_IMAGE_PROMPT.format(setting=setting, style=look["art_style"]), VIDEO_DIR / rel, "1024x1536", transparent=False)
            sc["bg_image"] = painted[key] = rel
            if only is not None:   # scenes set to share this picture get the new one too
                for other in scenes:
                    if (other.get("setting") or "").strip().lower() == key:
                        other["bg_image"] = rel
        return scenes

    def _make(self, reel: dict[str, Any], i: int, n: int) -> None:
        base = 0.35 + 0.65 * i / n
        self._update("reels", reel["id"], status="making")
        self._set_job(step="make", message=f"Making video {i + 1} of {n}: {reel['title']}", progress=base)
        VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        reel = {**reel, "cast": [self.live_char(c) for c in reel.get("cast") or []]}
        stem = f"{reel['id']}-{pysecrets.token_urlsafe(9)}"
        mp4, jpg = VIDEO_DIR / f"{stem}.mp4", VIDEO_DIR / f"{stem}.jpg"
        try:
            secs = render.render(reel, mp4, self.ffmpeg() or "ffmpeg", jpg,
                                 progress=lambda p: self._set_job(progress=round(base + 0.65 / n * p, 3)),
                                 cancelled=self._cancel.is_set, voice_fn=self.voice_fn(), asset_dir=VIDEO_DIR)
        except Exception as e:
            mp4.unlink(missing_ok=True)
            jpg.unlink(missing_ok=True)
            self._update("reels", reel["id"], status="failed", error=str(e)[:400])
            if str(e) == "Stopped":
                raise ReelError("Stopped")
            if not isinstance(e, render.RenderError):
                self.ctx.log.exception("Reel render failed")
            return
        self._update("reels", reel["id"], status="ready", video=mp4.name, poster=jpg.name if jpg.exists() else "",
                     seconds=round(secs, 1), error="", notes=list(self._warnings))

    # ----------------------------------------------------------------- reels

    def set_status(self, data: dict[str, Any]) -> dict[str, Any]:
        st = data.get("status")
        if st not in ("approved", "rejected", "posted", "ready"):
            raise ReelError("Unknown status")
        if not self._update("reels", str(data.get("id")), status=st, reviewed_at=_now()):
            raise ReelError("That reel isn't there any more")
        return self.status({})

    def delete(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = str(data.get("id"))
        with self._state_lock:
            reels = self.reels()
            gone = [r for r in reels if r["id"] == rid]
            if not gone:
                raise ReelError("That reel isn't there any more")
            if gone[0].get("status") in ("writing", "making"):
                raise ReelError("Wait until this reel is finished, then delete it")
            self._remove_files(gone[0])
            self.ctx.set_state("reels", [r for r in reels if r["id"] != rid])
        return self.status({})

    def rerender(self, data: dict[str, Any]) -> dict[str, Any]:
        old = self._get("reels", data.get("id"))
        if old.get("status") in ("writing", "making"):
            raise ReelError("It's still being made")

        def work():
            files = [old.get("video"), old.get("poster")]
            self._make(old, 0, 1)
            new = next((r for r in self.reels() if r["id"] == old["id"]), {})
            if new.get("status") == "ready" and new.get("video") != old.get("video"):
                for f in files:
                    if f:
                        (VIDEO_DIR / f).unlink(missing_ok=True)
        self._begin("make", f"Making “{old['title']}” again…", work, needs_video=True)
        return self.status({})

    def remake(self, data: dict[str, Any]) -> dict[str, Any]:
        old = self._get("reels", data.get("id"))
        note = str(data.get("note") or "Make it better").strip()[:600]

        def work():
            cast = old.get("cast") or old.get("characters") or self.default_cast()
            look = clean_look(old.get("look"))
            self._set_job(step="write", message=f"Rewriting “{old['title']}”…", progress=0.2)
            brief = {k: old.get(k) for k in ("title", "caption", "scenes")}
            extra = REMAKE_NOTE.format(note=note, old=json.dumps(brief)[:6000])
            written = self._write(cast, 1, extra=extra)
            scenes = clean_scenes(written[0].get("scenes"), len(cast)) if written else []
            if not scenes:
                raise ReelError("The AI didn't write a usable reel - try again")
            new = self._new_reel(written[0], cast, scenes, look)
            new["remade_from"] = old["id"]
            if look["background"] == "ai":
                new["scenes"] = self._paint_scenes(new["scenes"], look)
            self._add_reels([new])
            self._update("reels", old["id"], status="rejected", reviewed_at=_now())
            self._make(new, 0, 1)
        self._begin("remake", "Remaking…", work, needs_video=True)
        return self.status({})

    # ----------------------------------------------------------------- step by step (drafts)

    def _draft_view(self, d: dict[str, Any]) -> dict[str, Any]:
        return {**d, "scenes": [{**s, "bg_url": VIDEO_URL + s["bg_image"] if s.get("bg_image") else ""} for s in d.get("scenes") or []]}

    def _draft_cast(self, d: dict[str, Any]) -> list[dict[str, Any]]:
        by_id = {c["id"]: c for c in self.cast()}
        cast = [by_id[i] for i in d.get("cast") or [] if i in by_id][:2]
        if not cast:
            raise ReelError("Pick at least one character for this reel (step 2)")
        for c in cast:
            if c.get("kind") == "ai" and not c.get("image"):
                raise ReelError(f"{c['name']} has no picture yet - draw it in Characters, or pick another character")
        return cast

    def draft_new(self, data: dict[str, Any]) -> dict[str, Any]:
        d = {"id": pysecrets.token_hex(6), "created": _now(), "status": "editing", "step": "idea",
             "idea": str(data.get("idea") or "").strip()[:1000], "tone": data.get("tone") if data.get("tone") in TONES else "funny",
             "length": data.get("length") if data.get("length") in LENGTHS else "medium",
             "cast": [c["id"] for c in self.default_cast()], "look": self.settings()["look"],
             "title": "", "caption": "", "hashtags": [], "scenes": [], "reel_id": ""}
        with self._state_lock:
            self.ctx.set_state("drafts", ([d] + self._list("drafts"))[:30])
        return {**self.status({}), "draft_id": d["id"]}

    def draft_save(self, data: dict[str, Any]) -> dict[str, Any]:
        d = self._get("drafts", data.get("id"))
        if d.get("status") in ("writing", "painting", "making"):
            raise ReelError("Wait until it's finished, then change it")
        ch: dict[str, Any] = {}
        if "idea" in data:
            ch["idea"] = str(data.get("idea") or "").strip()[:1000]
        if "brief" in data:
            ch["brief"] = str(data.get("brief") or "").strip()[:3000]
        if data.get("tone") in TONES:
            ch["tone"] = data["tone"]
        if data.get("length") in LENGTHS:
            ch["length"] = data["length"]
        if data.get("language") in SCRIPT_LANGS:
            ch["language"] = data["language"]
        if data.get("step") in ("idea", "cast", "script", "look", "make"):
            ch["step"] = data["step"]
        if isinstance(data.get("cast"), list):
            known = {c["id"] for c in self.cast()}
            ch["cast"] = [str(i) for i in data["cast"] if str(i) in known][:2]
        if "look" in data:
            ch["look"] = clean_look(data["look"], d.get("look"))
        for k, n in (("title", 120), ("caption", 2000)):
            if k in data:
                ch[k] = str(data.get(k) or "")[:n]
        if "hashtags" in data:
            raw = data["hashtags"] if isinstance(data["hashtags"], list) else str(data["hashtags"] or "").replace(",", " ").split()
            ch["hashtags"] = [str(t).strip().lstrip("#") for t in raw if str(t).strip()][:15]
        if "scenes" in data and isinstance(data["scenes"], list):
            n_cast = len(ch.get("cast", d.get("cast")) or [1])
            kept = []
            for s in data["scenes"][:16]:
                if isinstance(s, dict):
                    clean = clean_scenes([s], n_cast)
                    if clean:
                        kept.append(clean[0])
                    elif str(s.get("line") or "").strip() == "":
                        kept.append({**clean_scenes([{**s, "line": "…"}], n_cast)[0], "line": ""})   # a new empty line being typed
            painted = {(x.get("setting") or "").strip().lower(): x["bg_image"] for x in d.get("scenes") or []
                       if x.get("bg_image") and (x.get("setting") or "").strip()}
            for sc in kept:   # only pictures the Den painted itself
                bg = sc.get("bg_image") or ""
                if bg and not (re.fullmatch(r"bg/[0-9a-f]{16}\.png", bg) and (VIDEO_DIR / bg).is_file()):
                    sc["bg_image"] = bg = ""
                if not bg:   # a picture already painted for this text is kept; only new text needs a new picture
                    sc["bg_image"] = painted.get((sc.get("setting") or "").strip().lower(), "")
            ch["scenes"] = kept
        self._update("drafts", d["id"], **ch)
        return self.status({})

    def draft_delete(self, data: dict[str, Any]) -> dict[str, Any]:
        d = self._get("drafts", data.get("id"))
        if d.get("status") in ("writing", "painting", "making"):
            raise ReelError("Wait until it's finished, then delete it")
        with self._state_lock:
            self.ctx.set_state("drafts", [x for x in self._list("drafts") if x["id"] != d["id"]])
        return self.status({})

    def draft_write(self, data: dict[str, Any]) -> dict[str, Any]:
        d = self._get("drafts", data.get("id"))
        cast = self._draft_cast(d)
        note = str(data.get("note") or "").strip()[:600]
        brief = str(data.get("brief") or "").strip()[:3000]
        if not d.get("idea") and not brief and not self.settings().get("topic"):
            raise ReelError("Say what the reel is about first (step 1), or type the content you want")
        if brief:
            self._update("drafts", d["id"], brief=brief)

        def work():
            self._update("drafts", d["id"], status="writing")
            self._set_job(step="write", message="Writing the script…", progress=0.3)
            extra = ""
            if brief:   # a fresh script from what the owner typed
                extra = ("\nThe owner has said exactly what this reel's script should contain. Follow it closely: keep their "
                         "points, facts, order and any lines they wrote, and only shape it into the scenes.\nOwner's content:\n" + brief)
            elif note and d.get("scenes"):
                extra = REMAKE_NOTE.format(note=note, old=json.dumps({k: d.get(k) for k in ("title", "caption", "scenes")})[:6000])
            elif note:
                extra = f"\nThe owner adds: {note}"
            written = self._write(cast, 1, about=d.get("idea") or "", tone=d.get("tone") or "funny", length=d.get("length") or "medium", extra=extra,
                                  language="" if d.get("language", "settings") == "settings" else d["language"])
            scenes = clean_scenes(written[0].get("scenes"), len(cast)) if written else []
            if not scenes:
                raise ReelError("The AI didn't write a usable script - try again")
            r = written[0]
            self._update("drafts", d["id"], status="editing", step="script", scenes=scenes, title=str(r.get("title") or "")[:120],
                         caption=str(r.get("caption") or "")[:2000],
                         hashtags=[str(t).strip().lstrip("#") for t in (r.get("hashtags") or []) if str(t).strip()][:15])
        self._begin("draft", "Writing the script…", work)
        return self.status({})

    def draft_still(self, data: dict[str, Any]) -> dict[str, Any]:
        """A preview picture of one line, drawn exactly like the video, using the page's unsaved changes if sent."""
        d = self._get("drafts", data.get("id"))
        cast = [self.live_char(c) for c in self._draft_cast(d)]
        scenes = [dict(x) for x in d.get("scenes") or []]
        try:
            i = int(data.get("scene"))
        except (TypeError, ValueError):
            raise ReelError("Which line?")
        if isinstance(data.get("scene_data"), dict) and 0 <= i < len(scenes):
            scenes[i] = {**scenes[i], **{k: v for k, v in data["scene_data"].items() if k in ("speaker", "line", "mood", "shot", "frame", "move")}}
        if not 0 <= i < len(scenes):
            raise ReelError("That line doesn't exist yet")
        if not str(scenes[i].get("line") or "").strip():
            scenes[i]["line"] = "…"
        look = clean_look(d.get("look"))
        reel = {"cast": cast, "scenes": scenes, "look": look}
        name = f"still-{d['id']}-{_sha(reel, i)}.jpg"
        out = VIDEO_DIR / "cache" / name
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            for old in out.parent.glob(f"still-{d['id']}-*.jpg"):   # keep only the newest few
                if old.stat().st_mtime < time.time() - 600:
                    old.unlink(missing_ok=True)
            try:
                render.still(reel, i, out, VIDEO_DIR)
            except render.RenderError as e:
                raise ReelError(str(e))
        return {"url": VIDEO_URL + "cache/" + name}

    def draft_paint(self, data: dict[str, Any]) -> dict[str, Any]:
        d = self._get("drafts", data.get("id"))
        if not d.get("scenes"):
            raise ReelError("Write the script first (step 3)")
        only = data.get("scene")
        only = int(only) if isinstance(only, int) or (isinstance(only, str) and only.isdigit()) else None
        if not self.openai_ready():
            raise ReelError("AI backgrounds need an OpenAI key in the Den (AI providers page)")

        def work():
            self._update("drafts", d["id"], status="painting")
            self._set_job(step="paint", message="Painting backgrounds…", progress=0.2)
            look = clean_look(d.get("look"))
            scenes = self._paint_scenes(d["scenes"], look, only)
            self._update("drafts", d["id"], status="editing", scenes=scenes)
        self._begin("draft", "Painting backgrounds…", work)
        return self.status({})

    def draft_make(self, data: dict[str, Any]) -> dict[str, Any]:
        d = self._get("drafts", data.get("id"))
        cast = self._draft_cast(d)
        scenes = [s for s in d.get("scenes") or [] if s.get("line")]
        if not scenes:
            raise ReelError("The script is empty - write it first (step 3)")

        def work():
            self._update("drafts", d["id"], status="making")
            look = clean_look(d.get("look"))
            sc = scenes
            if look["background"] == "ai":
                self._set_job(step="paint", message="Painting backgrounds…", progress=0.1)
                sc = self._paint_scenes(sc, look)
                self._update("drafts", d["id"], scenes=sc)
            reel = self._new_reel({"title": d.get("title") or (d.get("idea") or "New reel")[:60], "caption": d.get("caption"),
                                   "hashtags": d.get("hashtags")}, cast, sc, look)
            reel["draft_id"] = d["id"]
            self._add_reels([reel])
            self._update("drafts", d["id"], reel_id=reel["id"])
            self._make(reel, 0, 1)
            made = self._get("reels", reel["id"])
            self._update("drafts", d["id"], status="editing", step="make")
            if made.get("status") == "failed":
                raise ReelError(made.get("error") or "The video couldn't be made")
        self._begin("draft", "Making the video…", work, needs_video=True)
        return self.status({})
