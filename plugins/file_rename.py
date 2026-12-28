# (c) @RknDeveloperr
# Rkn Developer 
# Don't Remove Credit 😔
# Telegram Channel @RknDeveloper & @Rkn_Botz
# Developer @RknDeveloperr
# Special Thanks To @ReshamOwner
# Update Channel @Digital_Botz & @DigitalBotz_Support
"""
Apache License 2.0
Copyright (c) 2025 @Digital_Botz

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

Telegram Link : https://t.me/Digital_Botz 
Repo Link : https://github.com/DigitalBotz/Digital-Auto-Rename-Bot
License Link : https://github.com/DigitalBotz/Digital-Auto-Rename-Bot/blob/main/LICENSE
"""

# pyrogram imports
from pyrogram import Client, filters
from pyrogram.enums import MessageMediaType
from pyrogram.errors import FloodWait
from pyrogram.file_id import FileId
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ForceReply

# hachoir imports
from hachoir.metadata import extractMetadata
from hachoir.parser import createParser
from PIL import Image

# bots imports
from helper.utils import progress_for_pyrogram, convert, humanbytes, add_prefix_suffix, remove_path
from helper.database import digital_botz
from config import Config
from plugins.extras import batches, MAX_BATCH

# extra imports
from asyncio import sleep
import os, time, asyncio, shutil


UPLOAD_TEXT = """Uploading Started...."""
DOWNLOAD_TEXT = """Download Started..."""

app = Client("4gb_FileRenameBot", api_id=Config.API_ID, api_hash=Config.API_HASH, session_string=Config.STRING_SESSION)


@Client.on_message(filters.private & (filters.audio | filters.document | filters.video))
async def rename_start(client, message):
    user_id  = message.from_user.id
    rkn_file = getattr(message, message.media.value)
    if not Config.STRING_SESSION:
        if rkn_file.file_size > 2000 * 1024 * 1024:
             return await message.reply_text("Sᴏʀʀy Bʀᴏ Tʜɪꜱ Bᴏᴛ Iꜱ Dᴏᴇꜱɴ'ᴛ Sᴜᴩᴩᴏʀᴛ Uᴩʟᴏᴀᴅɪɴɢ Fɪʟᴇꜱ Bɪɢɢᴇʀ Tʜᴀɴ 2Gʙ+")
   
    batch = batches.get(user_id)
    if batch and batch["step"] == "collect":
        if len(batch["files"]) >= MAX_BATCH:
            return await message.reply_text(f"Limit is {MAX_BATCH} files. Send /done.")
        batch["files"][message.id] = message
        return await message.reply_text(f"Added {len(batch['files'])}. Send more or /done.", quote=True)

    filename = rkn_file.file_name or "file"
    if not "." in filename:
        if "." in filename:
            extn = filename.rsplit('.', 1)[-1]
        else:
            extn = "mkv"
        filename = filename + "." + extn
        
    filesize = humanbytes(rkn_file.file_size)
    mime_type = rkn_file.mime_type
    dcid = FileId.decode(rkn_file.file_id).dc_id
    extension_type = mime_type.split('/')[0]
    
    await message.reply_text(
        text=f"**Send the new file name**\n\n**Old name:** `{filename}`\n**Size:** `{filesize}`\n\n__Renamed files are also saved to the admin's log channel.__",
        reply_to_message_id=message.id,
        reply_markup=ForceReply(True)
    )


@Client.on_message(filters.private & filters.reply & filters.text & ~filters.regex(r"^/"))
async def rename_name(client, message):
    prompt = message.reply_to_message
    if not prompt or not isinstance(prompt.reply_markup, ForceReply):
        return message.continue_propagation()

    # fetch again so the original file message is attached to the prompt
    prompt = await client.get_messages(message.chat.id, prompt.id)
    file = prompt.reply_to_message
    if not file or file.media not in [MessageMediaType.VIDEO, MessageMediaType.DOCUMENT, MessageMediaType.AUDIO]:
        return message.continue_propagation()

    new_name = message.text.strip().replace("/", "-")
    old_name = getattr(file, file.media.value).file_name or ""
    new_name = add_extension(new_name, old_name)

    button = [[InlineKeyboardButton("📁 Dᴏᴄᴜᴍᴇɴᴛ", callback_data="upload#document")]]
    if file.media == MessageMediaType.AUDIO:
        button.append([InlineKeyboardButton("🎵 Aᴜᴅɪᴏ", callback_data="upload#audio")])
    else:
        button.append([InlineKeyboardButton("🎥 Vɪᴅᴇᴏ", callback_data="upload#video")])

    await message.reply_text(
        text=f"**Select the output file type**\n\n**File name:** `{new_name}`",
        reply_to_message_id=file.id,
        reply_markup=InlineKeyboardMarkup(button)
    )
    await prompt.delete()


async def upload_files(bot, sender_id, upload_type, file_path, ph_path, caption, duration, rkn_processing):
    """
    Unified function to upload files based on type
    - Supports both 2GB and 4GB files
    - Uses same function for all file sizes
    - Handles document, video, and audio files
    """
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            return None, f"File not found: {file_path}"
            
        # Upload document files (2GB & 4GB)
        if upload_type == "document":
            filw = await bot.send_document(
                sender_id,
                document=file_path,
                thumb=ph_path,
                caption=caption,
                progress=progress_for_pyrogram,
                progress_args=(UPLOAD_TEXT, rkn_processing, time.time()))
        
        # Upload video files (2GB & 4GB)  
        elif upload_type == "video":
            filw = await bot.send_video(
                sender_id,
                video=file_path,
                caption=caption,
                thumb=ph_path,
                duration=duration,
                progress=progress_for_pyrogram,
                progress_args=(UPLOAD_TEXT, rkn_processing, time.time()))
        
        # Upload audio files (2GB & 4GB)
        elif upload_type == "audio":
            filw = await bot.send_audio(
                sender_id,
                audio=file_path,
                caption=caption,
                thumb=ph_path,
                duration=duration,
                progress=progress_for_pyrogram,
                progress_args=(UPLOAD_TEXT, rkn_processing, time.time()))
        else:
            return None, f"Unknown upload type: {upload_type}"
        
        # Return uploaded file object
        return filw, None
        
    except Exception as e:
        # Return error if upload fails
        return None, str(e)

user_locks = {}


def add_extension(new_name, old_name):
    old_ext = os.path.splitext(old_name or "")[1] or ".mkv"
    if not new_name.lower().endswith((old_ext.lower(), ".mkv", ".mp4", ".avi", ".mp3", ".zip", ".rar", ".pdf", ".apk")):
        new_name += old_ext
    return new_name


async def add_metadata(source, value):
    """Set MKV titles without re-encoding. Returns (path, error)."""
    output = os.path.join(os.path.dirname(source), "meta.tmp.mkv")
    cmd = ["ffmpeg", "-y", "-i", source, "-map", "0", "-c", "copy",
           "-metadata", f"title={value}", "-metadata", f"author={value}"]
    for stream in ("v", "a", "s"):
        cmd += [f"-metadata:s:{stream}", f"title={value}"]
    try:
        process = await asyncio.create_subprocess_exec(
            *cmd, output, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, stderr = await process.communicate()
    except FileNotFoundError:
        return source, "ffmpeg is not installed"
    if process.returncode != 0:
        await remove_path(output)
        return source, stderr.decode(errors="ignore")[-300:]
    os.replace(output, source)
    return source, None


async def send_to_logs(bot, user_id, sent, user_channel, admin_has_copy):
    targets = []
    if Config.LOG_CHANNEL and not admin_has_copy:
        targets.append((Config.LOG_CHANNEL, f"{sent.caption or ''}\n\nUser ID: `{user_id}`"))
    if user_channel and user_channel != Config.LOG_CHANNEL:
        targets.append((user_channel, None))
    for chat_id, caption in targets:
        try:
            await bot.copy_message(chat_id, sent.chat.id, sent.id, caption=caption)
        except Exception as e:
            print(f"Log copy to {chat_id} failed: {e}")

async def upload_doc(bot, update):
    new_filename = update.message.text.split("File name:", 1)[1].strip()
    rkn_processing = await update.message.edit("`Processing...`")
    await process_file(bot, int(update.message.chat.id), update.message.reply_to_message,
                       new_filename, update.data.split("#")[1], rkn_processing)


async def process_file(bot, user_id, file, new_filename, upload_type, rkn_processing):
    """Rename and upload one file. One job at a time per user. Returns True on success."""
    async with user_locks.setdefault(user_id, asyncio.Lock()):
        work_dir = f"Renames/{user_id}/{file.id}"
        try:
            return await _process_file(bot, user_id, file, new_filename, upload_type, rkn_processing, work_dir)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)


async def _process_file(bot, user_id, file, new_filename, upload_type, rkn_processing, work_dir):
    media = getattr(file, file.media.value)
    user_data = await digital_botz.get_user_data(user_id) or {}

    # File paths for download
    file_path = f"{work_dir}/{new_filename}"
    
    await rkn_processing.edit("`Try To Download....`")    
    try:            
        dl_path = await bot.download_media(message=file, file_name=file_path, progress=progress_for_pyrogram, progress_args=(DOWNLOAD_TEXT, rkn_processing, time.time()))                    
    except Exception as e:        
        await rkn_processing.edit(f"Download Error: {e}")
        return False
    
    if not dl_path:
        await rkn_processing.edit("Download failed.")
        return False

    note = ""
    value = user_data.get("metadata")
    if value and new_filename.lower().endswith(".mkv"):
        await rkn_processing.edit("`Adding metadata....`")
        _, error = await add_metadata(dl_path, value)
        if error:
            note = f"\nMetadata skipped: {error}"

    await rkn_processing.edit("`Try To Uploading....`")        
    duration = 0
    try:
        parser = createParser(file_path)
        metadata = extractMetadata(parser)
        if metadata and metadata.has("duration"):
            duration = metadata.get('duration').seconds
        if parser:
            parser.close()
    except Exception as e:
        print(f"Error extracting metadata: {e}")
        pass
        
    ph_path = None
    c_caption = user_data.get('caption', None)
    c_thumb = user_data.get('file_id', None)

    if c_caption:
         try:
             # adding custom caption 
             caption = c_caption.format(filename=new_filename, filesize=humanbytes(media.file_size), duration=convert(duration))
         except Exception as e:             
             await rkn_processing.edit(text=f"Yᴏᴜʀ Cᴀᴩᴛɪᴏɴ Eʀʀᴏʀ Exᴄᴇᴩᴛ Kᴇyᴡᴏʀᴅ Aʀɢᴜᴍᴇɴᴛ ●> ({e})")             
             return False
    else:
         caption = f"**{new_filename}**"
 
    if (media.thumbs or c_thumb):
         # downloading thumbnail path
         try:
             if c_thumb:
                 ph_path = await bot.download_media(c_thumb) 
             else:
                 ph_path = await bot.download_media(media.thumbs[0].file_id)
             
             if ph_path and os.path.exists(ph_path):
                 Image.open(ph_path).convert("RGB").save(ph_path)
                 img = Image.open(ph_path)
                 img.resize((320, 320))
                 img.save(ph_path, "JPEG")
         except Exception as e:
             print(f"Error processing thumbnail: {e}")
             ph_path = None

    
    # Use the correct file path based on metadata mode
    final_file_path = file_path    
    admin_has_copy = False
    if media.file_size > 2000 * 1024 * 1024:
        # Upload file using unified function for large files
        filw, error = await upload_files(
            app, Config.LOG_CHANNEL, upload_type, final_file_path, 
            ph_path, caption, duration, rkn_processing
        )

        if error:            
            await remove_path(ph_path)
            await rkn_processing.edit(f"Upload Error: {error}")
            return False
        
        from_chat = filw.chat.id
        mg_id = filw.id
        await asyncio.sleep(2)
        filw = await bot.copy_message(user_id, from_chat, mg_id)
        admin_has_copy = True
    else:
        # Upload file using unified function for regular files
        filw, error = await upload_files(
            bot, user_id, upload_type, final_file_path, 
            ph_path, caption, duration, rkn_processing
        )
                   
        if error:            
            await remove_path(ph_path)
            await rkn_processing.edit(f"Upload Error: {error}")
            return False        

    await send_to_logs(bot, user_id, filw, user_data.get("log_channel"), admin_has_copy)
    await remove_path(ph_path)
    await rkn_processing.edit("Uploaded Successfully...." + note)
    return True



# @RknDeveloper
# ✅ Team-RknDeveloper
# Rkn Developer 
# Don't Remove Credit 😔
# Telegram Channel @RknDeveloper & @Rkn_Botz
# Developer @RknDeveloperr
# Special Thanks To @ReshamOwner
# Update Channel @Digital_Botz & @DigitalBotz_Support
