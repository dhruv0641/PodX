"""Conservative text preparation for the local Hindi Kokoro voices.

The source script and subtitles remain unchanged. This module only prepares
spoken input; unfamiliar Roman tokens stay in Latin script for English G2P.
"""
import re
from dataclasses import dataclass


NORMALIZATION_VERSION = "hinglish-2026-12-05-v1"

# Deliberately curated words. Generic transliteration can silently turn English
# names, brands and technical terms into incorrect Hindi pronunciations.
HINDI_WORDS = {
    "aaj": "आज", "hum": "हम", "baat": "बात", "karne": "करने",
    "karte": "करते", "karta": "करता", "karna": "करना", "kar": "कर",
    "karo": "करो", "wale": "वाले", "hain": "हैं", "hai": "है",
    "ek": "एक", "aise": "ऐसे", "baare": "बारे", "mein": "में",
    "jo": "जो", "dheere": "धीरे", "sabki": "सबकी", "ban": "बन",
    "raha": "रहा", "achha": "अच्छा", "jab": "जब", "tum": "तुम",
    "par": "पर", "ya": "या", "tab": "तब", "kaam": "काम",
    "rahe": "रहे", "hote": "होते", "ho": "हो", "matlab": "मतलब",
    "sirf": "सिर्फ", "tak": "तक", "nahi": "नहीं", "bilkul": "बिल्कुल",
    "kuch": "कुछ", "abhi": "अभी", "bhi": "भी", "chahiye": "चाहिए",
    "ki": "कि", "ke": "के", "ka": "का", "ko": "को", "se": "से",
    "saath": "साथ", "agar": "अगर", "haan": "हाँ", "din": "दिन",
    "toh": "तो", "darne": "डरने", "bajaye": "बजाय", "humein": "हमें",
    "mujhe": "मुझे", "seekhna": "सीखना", "shuru": "शुरू",
    "dena": "देना", "sab": "सब", "seekhne": "सीखने",
    "koshish": "कोशिश", "mat": "मत", "chalo": "चलो", "lete": "लेते",
    "tumhare": "तुम्हारे", "paas": "पास", "tumhe": "तुम्हें",
    "har": "हर", "dhyaan": "ध्यान", "rakhna": "रखना",
    "utna": "उतना", "zaroori": "ज़रूरी", "jaise": "जैसे",
    "bahut": "बहुत", "woh": "वह", "dosto": "दोस्तो",
    "humne": "हमने", "seekha": "सीखा", "uska": "उसका",
    "hamari": "हमारी", "milte": "मिलते", "naye": "नए",
    "aur": "और", "lekin": "लेकिन", "sakta": "सकता",
    "sakti": "सकती", "sakte": "सकते", "hi": "ही",
}

HINDI_NUMBERS = {20: "बीस", 500: "पाँच सौ", 1499: "एक हज़ार चार सौ निन्यानवे"}
ENGLISH_NUMBERS = {20: "twenty", 500: "five hundred", 1499: "one thousand four hundred ninety-nine"}
WORD = re.compile(r"(?<![A-Za-z])[A-Za-z]+(?![A-Za-z])")
NUMBER = re.compile(r"(?<!\w)(₹\s*)?(\d[\d,]*)(?!\w)")
ACRONYMS = {"AI", "GPU", "CPU", "API", "LLM", "NLP", "TTS", "ASR", "WER",
            "RAM", "VRAM", "SQL", "HTTP", "HTTPS", "UI", "UX"}


@dataclass(frozen=True)
class PreparedSpeech:
    text: str
    converted_words: tuple[str, ...]
    unresolved_numbers: tuple[str, ...]


def prepare_speech(text: str, language: str = "hi-IN", emotion: str = "neutral") -> PreparedSpeech:
    """Prepare one short segment for synthesis without changing its caption."""
    if not language.lower().startswith("hi"):
        return PreparedSpeech(text, (), ())

    roman_tokens = [match.group().lower() for match in WORD.finditer(text)]
    hindi_count = sum(token in HINDI_WORDS for token in roman_tokens)
    hindi_context = bool(re.search(r"[\u0900-\u097f]", text)) or hindi_count >= 2
    converted = []
    unresolved = []

    def number_replacement(match: re.Match) -> str:
        digits = match.group(2).replace(",", "")
        if len(digits) > 8:
            unresolved.append(match.group())
            return match.group()
        value = int(digits)
        words = (HINDI_NUMBERS if hindi_context else ENGLISH_NUMBERS).get(value)
        if words is None:
            unresolved.append(match.group())
            return match.group()
        if match.group(1):
            return f"{words} रुपये" if hindi_context else f"{words} rupees"
        return words

    prepared = NUMBER.sub(number_replacement, text)

    def word_replacement(match: re.Match) -> str:
        token = match.group()
        if token in ACRONYMS:
            return ".".join(token) + "."
        if token.lower() in {"hi", "to"} and not hindi_context:
            return token
        if token.lower() == "ki" and re.search(r"\bseekhne\s+$", prepared[:match.start()], re.I):
            converted.append(token)
            return "की"
        replacement = HINDI_WORDS.get(token.lower())
        if replacement:
            converted.append(token)
            return replacement
        return token

    prepared = WORD.sub(word_replacement, prepared)
    prepared = re.sub(r"\s+", " ", prepared).strip()
    if emotion in {"thoughtful", "serious"} and prepared.endswith("!"):
        prepared = prepared[:-1] + "."
    return PreparedSpeech(prepared, tuple(converted), tuple(unresolved))
