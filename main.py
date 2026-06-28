import os
import subprocess

from pathlib import Path
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputSticker, InputFile

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

load_dotenv()

ALLOWED_USERS = {
    7690569036, #Wolf
    1243777112, #Shark
}
def is_allowed(user_id):
    return user_id in ALLOWED_USERS

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BOT_USERNAME = os.getenv("BOT_USERNAME")

BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
OUTPUTS_DIR = BASE_DIR / "outputs"
MAX_STICKER_SIZE = 256 * 1024
MAX_RECEIVED_VIDEOS = 120
MAX_PUBLISH_STICKERS = 120

DOWNLOADS_DIR.mkdir(exist_ok=True)
OUTPUTS_DIR.mkdir(exist_ok=True)


if not BOT_TOKEN:
    raise RuntimeError("Missing TELEGRAM_BOT_TOKEN in .env")
if not BOT_USERNAME:
    raise RuntimeError("Missing BOT_USERNAME in .env")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not is_allowed(user_id):
        await update.message.reply_text("Access denied")
        return

    keyboard = [
        [InlineKeyboardButton("Create new pack", callback_data="create_pack")],
        [InlineKeyboardButton("Use existing pack", callback_data="use_existing_pack")],
    ]

    await update.message.reply_text(
        "Hi! I can turn your videos into Telegram video stickers.\n\n"
        "Choose what you want to do:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not is_allowed(user_id):
        await update.message.reply_text("Access denied")
        return

    query = update.callback_query
    await query.answer()

    if query.data == "create_pack":
        context.user_data["step"] = "waiting_for_new_pack_name"

        await query.edit_message_text(
            "Okay. Send me the name for your new sticker pack."
        )

    elif query.data == "use_existing_pack":
        context.user_data["step"] = "waiting_for_existing_pack_name"

        await query.edit_message_text(
            "Send me the name of your existing sticker pack."
        )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not is_allowed(user_id):
        await update.message.reply_text("Access denied")
        return

    step = context.user_data.get("step")
    text = update.message.text.strip()

    if step == "waiting_for_new_pack_name":
        context.user_data["pack_name"] = text
        context.user_data["step"] = "waiting_for_emoji"

        await update.message.reply_text(
            f"Saved new pack: {text}\n\n"
            "Now send me one emoji to use for all stickers in this pack."
        )

    elif step == "waiting_for_existing_pack_name":
        context.user_data["pack_name"] = text
        context.user_data["step"] = "waiting_for_emoji"

        await update.message.reply_text(
            f"Using existing pack: {text}\n\n"
            "Now send me one emoji to use for all stickers in this pack."
        )



    elif step == "waiting_for_emoji":

        context.user_data["emoji"] = text

        context.user_data["step"] = "waiting_for_video"

        context.user_data["converted_videos"] = []

        context.user_data["received_count"] = 0

        context.user_data["processed_count"] = 0

        keyboard = [

            [InlineKeyboardButton("Done - Publish pack", callback_data="publish_batch")],

            [InlineKeyboardButton("Cancel", callback_data="cancel")],

        ]

        await update.message.reply_text(

            f"Emoji saved: {text}\n\n"

            f"Now send me your videos.\n"

            f"You can send up to {MAX_RECEIVED_VIDEOS} videos.\n"

            f"I will publish up to {MAX_PUBLISH_STICKERS} stickers in one batch.\n\n"

            "When you are finished, press Done.",

            reply_markup=InlineKeyboardMarkup(keyboard),

        )

    else:
        await update.message.reply_text(
            "Send /start first, then choose a sticker pack option."
        )

def convert_to_video_sticker(input_path: Path, output_path: Path):

    presets = [
        {"name": "high", "bitrate": "300K", "fps": "30"},
        {"name": "medium", "bitrate": "220K", "fps": "24"},
        {"name": "low", "bitrate": "150K", "fps": "20"},
        {"name": "very_low", "bitrate": "100K", "fps": "15"},
    ]

    last_error = None

    for preset in presets:
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-t",
            "3",
            "-vf",
            f"scale=512:512:force_original_aspect_ratio=decrease,fps={preset['fps']}",
            "-an",
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            preset["bitrate"],
            str(output_path),
        ]

        try:
            subprocess.run(command, check=True)

            if output_path.exists() and output_path.stat().st_size <= MAX_STICKER_SIZE:
                return preset["name"]

        except subprocess.CalledProcessError as error:
            last_error = error

    if last_error:
        raise last_error

    raise RuntimeError("Converted video is still larger than Telegram sticker size limit.")

async def video_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if not is_allowed(user_id):
        await update.message.reply_text("Access denied")
        return

    step = context.user_data.get("step")

    if step != "waiting_for_video":
        await update.message.reply_text(
            "Send /start first and choose a sticker pack before uploading videos."
        )
        return

    pack_name = context.user_data.get("pack_name", "your pack")
    emoji = context.user_data.get("emoji", "😀")

    received_count = context.user_data.get("received_count", 0)
    processed_count = context.user_data.get("processed_count", 0)
    converted_videos = context.user_data.get("converted_videos", [])

    if received_count >= MAX_RECEIVED_VIDEOS:
        await update.message.reply_text(
            f"You reached the max send limit: {MAX_RECEIVED_VIDEOS} videos.\n"
            "Press Done to publish the batch."
        )
        return

    if len(converted_videos) >= MAX_PUBLISH_STICKERS:
        await update.message.reply_text(
            f"You already have {MAX_PUBLISH_STICKERS} converted stickers ready.\n"
            "Press Done to publish the batch."
        )
        return

    video = update.message.video
    document = update.message.document

    if video:
        telegram_file_id = video.file_id
        original_file_name = "telegram_video.mp4"
    elif document:
        telegram_file_id = document.file_id
        original_file_name = document.file_name or "telegram_video.mp4"
    else:
        await update.message.reply_text("Please send a video file.")
        return

    received_count += 1
    processed_count += 1

    context.user_data["received_count"] = received_count

    input_path = DOWNLOADS_DIR / f"video_{processed_count}_{original_file_name}"
    output_path = OUTPUTS_DIR / f"video_{processed_count}.webm"

    await update.message.reply_text(
        f"Queued video {received_count}.\n"
        "Downloading and converting..."
    )

    telegram_file = await context.bot.get_file(telegram_file_id)
    await telegram_file.download_to_drive(custom_path=str(input_path))

    try:
        quality_used = convert_to_video_sticker(input_path, output_path)
    except subprocess.CalledProcessError:
        await update.message.reply_text(
            f"Video {received_count} failed during conversion. Send another video or press Done."
        )
        return
    except RuntimeError:
        await update.message.reply_text(
            f"Video {received_count} is still too large after compression. Send another video or press Done."
        )
        return

    context.user_data["processed_count"] = processed_count

    converted_videos.append(str(output_path))
    context.user_data["converted_videos"] = converted_videos

    file_size_kb = output_path.stat().st_size / 1024

    keyboard = [
        [InlineKeyboardButton("Done - Publish pack", callback_data="publish_batch")],
        [InlineKeyboardButton("Cancel", callback_data="cancel")],
    ]

    await update.message.reply_text(
        f"Video {received_count} converted.\n\n"
        f"Pack: {pack_name}\n"
        f"Emoji: {emoji}\n"
        f"Quality: {quality_used}\n"
        f"File size: {file_size_kb:.1f} KB\n"
        f"Ready stickers: {len(converted_videos)}/{MAX_PUBLISH_STICKERS}\n\n"
        "Send another video or press Done.",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )

def make_pack_short_name(pack_name: str, user_id: int) -> str:

    safe_name = pack_name.lower()
    safe_name = "".join(char if char.isalnum() else "_" for char in safe_name)
    safe_name = safe_name.strip("_")

    if not safe_name:
        safe_name = "video_pack"

    safe_name = safe_name[:30]

    return f"{safe_name}_{user_id}_by_{BOT_USERNAME}"
async def publish_video_sticker(
    context: ContextTypes.DEFAULT_TYPE,
    user_id: int,
) -> tuple[str, int]:

    pack_name = context.user_data.get("pack_name", "Video Stickers")
    emoji = context.user_data.get("emoji", "😀")
    converted_videos = context.user_data.get("converted_videos", [])

    if not converted_videos:
        raise RuntimeError("No converted videos found.")

    videos_to_publish = converted_videos[:MAX_PUBLISH_STICKERS]

    pack_short_name = make_pack_short_name(pack_name, user_id)
    pack_title = pack_name

    published_count = 0

    for index, video_path in enumerate(videos_to_publish):
        output_path = Path(video_path)

        if not output_path.exists():
            raise RuntimeError(f"Converted file not found: {output_path.name}")

        with open(output_path, "rb") as sticker_file:
            sticker_data = sticker_file.read()

        sticker = InputSticker(
            sticker=sticker_data,
            emoji_list=[emoji],
            format="video",
        )

        if index == 0:
            try:
                await context.bot.add_sticker_to_set(
                    user_id=user_id,
                    name=pack_short_name,
                    sticker=sticker,
                )
            except Exception:
                await context.bot.create_new_sticker_set(
                    user_id=user_id,
                    name=pack_short_name,
                    title=pack_title,
                    stickers=[sticker],
                )
        else:
            await context.bot.add_sticker_to_set(
                user_id=user_id,
                name=pack_short_name,
                sticker=sticker,
            )

        published_count += 1

    context.user_data["converted_videos"] = []

    return pack_short_name, published_count

async def publish_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if query.data == "publish_batch":
        converted_count = len(context.user_data.get("converted_videos", []))

        if converted_count == 0:
            await query.edit_message_text(
                "No converted videos yet. Send videos first, then press Done."
            )
            return

        await query.edit_message_text(
            f"Publishing {converted_count} sticker(s) to Telegram..."
        )

        try:
            pack_short_name, published_count = await publish_video_sticker(
                context,
                user_id,
            )
        except RuntimeError as error:
            await query.edit_message_text(str(error))
            return
        except Exception as error:
            await query.edit_message_text(
                f"Telegram rejected the batch upload.\n\n"
                f"Error: {error}"
            )
            return

        context.user_data.clear()

        await query.edit_message_text(
            f"Published {published_count} sticker(s) successfully.\n\n"
            f"Pack link:\n"
            f"https://t.me/addstickers/{pack_short_name}"
        )

    elif query.data == "cancel":
        context.user_data.clear()

        await query.edit_message_text(
            "Cancelled. Send /start whenever you want to begin again."
        )

def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .pool_timeout(30)
        .build()
    )

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        CallbackQueryHandler(
            button_handler,
            pattern="^(create_pack|use_existing_pack)$",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            publish_handler,
            pattern="^(publish_batch|cancel)$",
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.VIDEO | filters.Document.VIDEO,
            video_handler,
        )
    )

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()