"""ARCO Soatchi AI — Egasi uchun xavfsiz profil soat worker.
Faqat O'ZINGIZNING serveringizda ishga tushiring!
O'rnatish: pip install telethon tzdata
Ishga tushirish:
  export API_ID="123456"
  export API_HASH="your_api_hash_from_my_telegram_org"
  export BASE_LAST_NAME="(Л7)"
  export BIO_TEXT="ARCO AI"
  python soat_worker.py
"""
import asyncio
import datetime
import json
import os
from zoneinfo import ZoneInfo
from telethon import TelegramClient, functions

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
SESSION_NAME = os.environ.get("SESSION_NAME", "arco_clock")
BASE_LAST_NAME = os.environ.get("BASE_LAST_NAME", "")
BIO_TEXT = os.environ.get("BIO_TEXT", "")
CONFIG_FILE = "soat_users.json"
OWNER_ID = os.environ.get("OWNER_ID", "")

FONTS = {
    "standard": ("0123456789", ":", "", ""),
    "serif_bold": ("𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗", ":", "", ""),
    "sans_regular": ("𝟢𝟣𝟤𝟥𝟦𝟧𝟨𝟩𝟪𝟫", ":", "", ""),
    "thin_classic": ("0123456789", "∶", "", ""),
    "dot_time": ("0123456789", "·", "", ""),
    "sans_bold": ("𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵", ":", "", ""),
    "double_struck": ("𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡", ":", "", ""),
    "monospace": ("𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿", ":", "", ""),
    "fullwidth": ("０１２３４５６７８９", "：", "", ""),
    "superscript": ("⁰¹²³⁴⁵⁶⁷⁸⁹", "˸", "", ""),
    "subscript": ("₀₁₂₃₄₅₆₇₈₉", ":", "", ""),
    "circled": ("⓪①②③④⑤⑥⑦⑧⑨", ":", "", ""),
    "circled_dark": ("⓿❶❷❸❹❺❻❼❽❾", ":", "", ""),
    "roman_bars": ("𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗", ":", "|", "|"),
    "italic_bold": ("𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗", ":", "『", "』"),
    "angle_brackets": ("𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵", ":", "《", "》"),
    "brace_watch": ("𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡", ":", "【", "】"),
    "corner_ticks": ("𝟶𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿", ":", "｢", "｣"),
    "star_dial": ("𝟎𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗", ":", "✦ ", " ✦"),
    "crown_gold": ("⓿❶❷❸❹❺❻❼❽❾", ":", "♛ ", ""),
}


def stylize_time(hhmm: str, font_id: str) -> str:
    digits, colon, prefix, suffix = FONTS.get(font_id, FONTS["standard"])
    out = []
    for ch in hhmm:
        if "0" <= ch <= "9":
            out.append(digits[int(ch)])
        elif ch == ":":
            out.append(colon)
        else:
            out.append(ch)
    return f"{prefix}{''.join(out)}{suffix}"


def read_owner_cfg():
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data.get(str(OWNER_ID), {}).get("config", {})
    except Exception:
        return {}


async def main():
    client = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await client.start()
    print("✅ Soatchi AI worker ishga tushdi!")
    last_minute = ""
    while True:
        cfg = read_owner_cfg()
        tz_name = cfg.get("timezone", "Asia/Tashkent")
        font_id = cfg.get("fontId", "standard")
        nick_clock = cfg.get("nickClock", True)
        bio_clock = cfg.get("bioClock", False)
        fmt = "%H:%M" if cfg.get("format24h", True) else "%I:%M %p"

        now = datetime.datetime.now(ZoneInfo(tz_name))
        stamp = now.strftime(fmt)
        if stamp != last_minute:
            last_minute = stamp
            pretty = stylize_time(stamp, font_id)
            try:
                kwargs = {}
                if nick_clock:
                    kwargs["last_name"] = f"{BASE_LAST_NAME} {pretty}".strip()
                if bio_clock:
                    kwargs["about"] = f"{BIO_TEXT} · {pretty}".strip(" ·")
                if kwargs:
                    await client(functions.account.UpdateProfileRequest(**kwargs))
            except Exception as e:
                print("Yangilashda xato:", type(e).__name__, e)
        await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
