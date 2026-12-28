"""Log channels, batch rename and MKV metadata."""
import asyncio

from pyrogram import Client, filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from helper.database import digital_botz

MAX_BATCH = 50
batches = {}  # user_id -> {"files", "start", "step", "name", "cancel"}


async def set_field(user_id, key, value):
    await digital_botz.col.update_one({"_id": user_id}, {"$set": {key: value}}, upsert=True)


# ---------- user log channel ----------
@Client.on_message(filters.private & filters.command("setlog"))
async def set_log(client, message):
    if len(message.command) != 2 or not message.command[1].startswith("-100"):
        return await message.reply_text("Add me as admin in your channel, then send:\n`/setlog -1001234567890`")
    try:
        chat_id = int(message.command[1])
        member = await client.get_chat_member(chat_id, message.from_user.id)
        if member.status not in (ChatMemberStatus.OWNER, ChatMemberStatus.ADMINISTRATOR):
            return await message.reply_text("You must be an admin of that channel.")
        await client.send_message(chat_id, "✅ Log channel connected.")
    except Exception as e:
        return await message.reply_text(f"Failed. Make sure I am admin in that channel.\n`{e}`")
    await set_field(message.from_user.id, "log_channel", chat_id)
    await message.reply_text("✅ Your renamed files will also be sent to that channel.")


@Client.on_message(filters.private & filters.command("dellog"))
async def del_log(client, message):
    await set_field(message.from_user.id, "log_channel", None)
    await message.reply_text("Log channel removed.")


# ---------- MKV metadata ----------
@Client.on_message(filters.private & filters.command("metadata"))
async def set_metadata(client, message):
    parts = message.text.split(None, 1)
    if len(parts) == 1:
        data = await digital_botz.get_user_data(message.from_user.id) or {}
        return await message.reply_text(
            f"Current: `{data.get('metadata') or 'off'}`\n\n"
            "Set: `/metadata @AskBotz`\nTurn off: `/metadata off`")
    value = None if parts[1].strip().lower() == "off" else parts[1].strip()
    await set_field(message.from_user.id, "metadata", value)
    await message.reply_text(f"✅ MKV metadata: `{value or 'off'}`")


# ---------- batch rename ----------
@Client.on_message(filters.private & filters.command("batch"))
async def batch_start(client, message):
    user_id = message.from_user.id
    if batches.get(user_id, {}).get("step") == "running":
        return await message.reply_text("A batch is already running. Send /cancel to stop it.")
    try:
        start = int(message.command[1]) if len(message.command) > 1 else 1
    except ValueError:
        return await message.reply_text("Usage: `/batch` or `/batch 5` to start numbering at 5")
    batches[user_id] = {"files": {}, "start": start, "step": "collect", "name": None, "cancel": False}
    await message.reply_text("Send the files in episode order, then send /done.\n/cancel to stop.")


@Client.on_message(filters.private & filters.command("done"))
async def batch_done(client, message):
    batch = batches.get(message.from_user.id)
    if not batch or batch["step"] not in ("collect", "name") or not batch["files"]:
        return await message.reply_text("No files. Send /batch first, then the files.")
    batch["step"] = "name"
    await message.reply_text(
        f"**{len(batch['files'])} files.** Send the new name. `{{n}}` is the episode number.\n\n"
        "Example: `Show Name S01E{n} 720p`")


@Client.on_message(filters.private & filters.command("cancel"))
async def batch_cancel(client, message):
    batch = batches.get(message.from_user.id)
    if not batch:
        return await message.reply_text("Nothing to cancel.")
    if batch["step"] == "running":
        batch["cancel"] = True
        return await message.reply_text("Stopping after the current file.")
    batches.pop(message.from_user.id, None)
    await message.reply_text("Batch cancelled.")


async def _wants_name(_, __, message):
    return bool(message.from_user) and batches.get(message.from_user.id, {}).get("step") == "name"


@Client.on_message(filters.private & filters.text & ~filters.regex(r"^/") & filters.create(_wants_name))
async def batch_name(client, message):
    batch = batches[message.from_user.id]
    name = message.text.strip().replace("/", "-")
    if "{n}" not in name:
        name += " E{n}"
    batch["name"] = name
    buttons = [[InlineKeyboardButton("📁 Document", callback_data="batch#document")],
               [InlineKeyboardButton("🎥 Video", callback_data="batch#video")]]
    await message.reply_text(
        f"First file: `{name.replace('{n}', str(batch['start']).zfill(2))}`\nSelect the output type.",
        reply_markup=InlineKeyboardMarkup(buttons))


@Client.on_callback_query(filters.regex(r"^batch#"))
async def batch_run(client, query):
    from plugins.file_rename import process_file, add_extension

    user_id = query.from_user.id
    batch = batches.get(user_id)
    if not batch or batch["step"] != "name" or not batch["name"]:
        return await query.answer("This batch has expired. Send /batch again.", show_alert=True)
    batch["step"] = "running"
    await query.answer()

    files = [batch["files"][i] for i in sorted(batch["files"])]
    await query.message.edit_text(f"Processing {len(files)} files...")
    done, failed = 0, []
    try:
        for number, file in enumerate(files, batch["start"]):
            if batch["cancel"]:
                break
            new_name = batch["name"].replace("{n}", str(number).zfill(2))
            status = await client.send_message(user_id, f"`{new_name}`: waiting...")
            try:
                media = getattr(file, file.media.value)
                new_name = add_extension(new_name, media.file_name)
                upload_type = query.data.split("#")[1]
                if file.media.value == "audio":
                    upload_type = "audio" if upload_type == "video" else upload_type
                ok = await process_file(client, user_id, file, new_name, upload_type, status)
            except Exception as e:
                ok = False
                await status.edit_text(f"`{new_name}` failed: {e}")
            if ok:
                done += 1
            else:
                failed.append(number)
            await asyncio.sleep(2)
    finally:
        batches.pop(user_id, None)

    text = f"Batch finished: {done}/{len(files)} uploaded."
    if failed:
        text += f"\nFailed episodes: {', '.join(map(str, failed))}"
    await client.send_message(user_id, text)
    
