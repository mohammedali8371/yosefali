import os
import logging
import tempfile
import requests
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackContext
import yt_dlp
from flask import Flask
from threading import Thread

# استيراد الإعدادات
from config import TOKEN, CHANNEL_USERNAME, DEVELOPER_USERNAME, DOWNLOAD_FOLDER

# إعداد Flask لإبقاء البوت نشط
app = Flask('')

@app.route('/')
def home():
    return "✅ البوت شغال! - " + CHANNEL_USERNAME

def run_flask():
    app.run(host='0.0.0.0', port=8080)

# تشغيل Flask في خيط منفصل
Thread(target=run_flask).start()

# إعداد التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)
logger = logging.getLogger(__name__)

# إنشاء مجلد التحميلات
if not os.path.exists(DOWNLOAD_FOLDER):
    os.makedirs(DOWNLOAD_FOLDER)

async def start(update: Update, context: CallbackContext) -> None:
    user = update.effective_user
    welcome_text = f"""🎉 مرحباً {user.first_name}!

🤖 أنا بوت التحميل المتعدد
يمكنني مساعدتك في تحميل:

🎵 الصوت من اليوتيوب وغيرها
🎬 الفيديو من مختلف المنصات  
🖼️ الصور من الروابط المباشرة
📄 ملفات PDF والوثائق

📋 كيفية الاستخدام:
ما عليك سوى إرسال الرابط الذي تريد تحميله!

🔗 قناتنا: {CHANNEL_USERNAME}
👨‍💻 المطور: {DEVELOPER_USERNAME}"""
    
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: CallbackContext) -> None:
    help_text = f"""🆘 كيفية الاستخدام:

1. أرسل رابط فيديو (يوتيوب، فيميو، إلخ)
2. أرسل رابط صورة مباشر 
3. أرسل رابط ملف PDF

📺 المواقع المدعومة:
- YouTube, Facebook, Instagram, TikTok
- Vimeo, Dailymotion, SoundCloud

🔗 قناتنا: {CHANNEL_USERNAME}
👨‍💻 المطور: {DEVELOPER_USERNAME}"""
    
    await update.message.reply_text(help_text)

async def about_command(update: Update, context: CallbackContext) -> None:
    about_text = f"""ℹ️ معلومات البوت:

🤖 بوت التحميل المتعدد
- تحميل الصوت والفيديو من مختلف المنصات
- تحميل الصور وملفات PDF

📢 قناتنا: {CHANNEL_USERNAME}
👨‍💻 المطور: {DEVELOPER_USERNAME}

🚀 شكراً لاستخدامك البوت!"""
    
    await update.message.reply_text(about_text)

def is_video_url(url: str) -> bool:
    video_domains = [
        'youtube.com', 'youtu.be', 'vimeo.com', 
        'dailymotion.com', 'tiktok.com', 'soundcloud.com'
    ]
    return any(domain in url.lower() for domain in video_domains)

async def download_direct_file(url: str, update: Update) -> bool:
    try:
        signature = f"\n\n🔗 {CHANNEL_USERNAME} | 👨‍💻 {DEVELOPER_USERNAME}"
        
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        content_type = response.headers.get('content-type', '').lower()
        
        if 'image' in content_type:
            file_extension = '.jpg'
            file_type = "صورة"
        elif 'pdf' in content_type:
            file_extension = '.pdf'
            file_type = "PDF"
        else:
            file_extension = '.bin'
            file_type = "ملف"
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as tmp_file:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    tmp_file.write(chunk)
            file_path = tmp_file.name
        
        caption = f"✅ تم تحميل {file_type}{signature}"
        
        if 'image' in content_type:
            with open(file_path, 'rb') as file:
                await update.message.reply_photo(photo=file, caption=caption)
        else:
            with open(file_path, 'rb') as file:
                await update.message.reply_document(document=file, caption=caption)
        
        os.unlink(file_path)
        return True
        
    except Exception as e:
        logger.error(f"Download error: {e}")
        signature = f"\n\n🔗 {CHANNEL_USERNAME} | 👨‍💻 {DEVELOPER_USERNAME}"
        await update.message.reply_text(f"❌ تعذر تحميل الملف{signature}")
        return False

async def download_media(update: Update, context: CallbackContext) -> None:
    url = update.message.text
    signature = f"\n\n🔗 {CHANNEL_USERNAME} | 👨‍💻 {DEVELOPER_USERNAME}"
    
    try:
        if not url.startswith(('http://', 'https://')):
            await update.message.reply_text(f"يرجى إرسال رابط صحيح{signature}")
            return
        
        await update.message.reply_text("🔍 جاري تحليل الرابط..." + signature)
        
        if is_video_url(url):
            keyboard = [['🎵 تحميل كصوت', '🎬 تحميل كفيديو']]
            reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=True)
            context.user_data['current_url'] = url
            await update.message.reply_text(
                "اختر نوع التحميل:" + signature,
                reply_markup=reply_markup
            )
        else:
            await download_direct_file(url, update)
            
    except Exception as e:
        logger.error(f"Error: {e}")
        await update.message.reply_text(f"❌ حدث خطأ: {str(e)}{signature}")

async def handle_choice(update: Update, context: CallbackContext) -> None:
    choice = update.message.text
    url = context.user_data.get('current_url')
    signature = f"\n\n🔗 {CHANNEL_USERNAME} | 👨‍💻 {DEVELOPER_USERNAME}"
    
    if not url:
        await update.message.reply_text(f"❌ لم أجد رابطاً{signature}")
        return
    
    try:
        await update.message.reply_text("⏳ جاري التحميل..." + signature)
        
        if "صوت" in choice:
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': os.path.join(DOWNLOAD_FOLDER, '%(title)s.%(ext)s'),
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            }
        else:
            ydl_opts = {
                'format': 'best[height<=720]',
                'outtmpl': os.path.join(DOWNLOAD_FOLDER, '%(title)s.%(ext)s'),
            }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            file_path = ydl.prepare_filename(info)
            
            if "صوت" in choice:
                file_path = file_path.rsplit('.', 1)[0] + '.mp3'
                with open(file_path, 'rb') as file:
                    await update.message.reply_audio(audio=file, caption=f"🎵 {info.get('title', 'audio')}{signature}")
            else:
                with open(file_path, 'rb') as file:
                    await update.message.reply_video(video=file, caption=f"🎬 {info.get('title', 'video')}{signature}")
            
            if os.path.exists(file_path):
                os.remove(file_path)
        
    except Exception as e:
        logger.error(f"Choice error: {e}")
        await update.message.reply_text(f"❌ حدث خطأ: {str(e)}{signature}")

def main():
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about_command))
    
    application.add_handler(MessageHandler(filters.Regex(r'^(🎵 تحميل كصوت|🎬 تحميل كفيديو)$'), handle_choice))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download_media))
    
    print("🚀 البوت يبدأ التشغيل...")
    print(f"📢 القناة: {CHANNEL_USERNAME}")
    print(f"👨‍💻 المطور: {DEVELOPER_USERNAME}")
    application.run_polling()

if __name__ == '__main__':
    main()
