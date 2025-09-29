import os
import logging
from datetime import datetime, timedelta, time
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, ChatMemberHandler
import sqlite3
import asyncio

# تنظیمات لاگ
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# توکن ربات - اینجا باید توکن خود را قرار دهید
BOT_TOKEN = "8212817634:AAGaoUZJ2pGAyBI-M0BtIszT4tt8jL19KJA"

# اتصال به دیتابیس
def init_db():
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    # ایجاد جدول برای ذخیره اطلاعات گروه‌ها
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS groups (
            chat_id INTEGER PRIMARY KEY,
            join_date TEXT NOT NULL,
            last_message_date TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

# افزودن گروه به دیتابیس
def add_group(chat_id):
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    join_date = datetime.now().isoformat()
    
    cursor.execute('''
        INSERT OR REPLACE INTO groups (chat_id, join_date, last_message_date)
        VALUES (?, ?, ?)
    ''', (chat_id, join_date, join_date))
    
    conn.commit()
    conn.close()

# محاسبه روزهای حضور
def calculate_days(join_date_str):
    join_date = datetime.fromisoformat(join_date_str)
    current_date = datetime.now()
    days = (current_date - join_date).days + 1  # +1 چون روز اول هم محاسبه شود
    return days

# ارسال پیام روزانه
async def send_daily_message(context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT chat_id, join_date FROM groups')
    groups = cursor.fetchall()
    
    for group in groups:
        chat_id, join_date = group
        days = calculate_days(join_date)
        
        if days == 1:
            message = "🎉 امروز اولین روز حضورم در این گروه است! 🤖"
        else:
            message = f"📅 امروز {days}مین روز حضورم در این گروه است! 🤖"
        
        try:
            await context.bot.send_message(chat_id=chat_id, text=message)
            
            # به‌روزرسانی تاریخ آخرین پیام
            cursor.execute('''
                UPDATE groups SET last_message_date = ?
                WHERE chat_id = ?
            ''', (datetime.now().isoformat(), chat_id))
            
            logging.info(f"پیام روزانه برای گروه {chat_id} ارسال شد (روز {days})")
            
        except Exception as e:
            logging.error(f"خطا در ارسال پیام به گروه {chat_id}: {e}")
    
    conn.commit()
    conn.close()

# ارسال پیام خوش‌آمدگویی در لحظه ورود
async def send_welcome_message(chat_id, context):
    # افزودن گروه به دیتابیس
    add_group(chat_id)
    
    # محاسبه روز حضور (همیشه روز اول در لحظه ورود)
    days = 1
    
    welcome_message = (
        "🎉 سلام! من ربات محاسبه روزهای حضور هستم.\n\n"
        "✅ امروز اولین روز حضورم در این گروه است!\n\n"
        "📅 از این پس هر روز ساعت ۹ صبح، تعداد روزهای حضورم را اعلام خواهم کرد.\n"
        "🤖 برای اطلاعات بیشتر از دستور /help استفاده کنید."
    )
    
    try:
        await context.bot.send_message(chat_id=chat_id, text=welcome_message)
        logging.info(f"پیام خوش‌آمد برای گروه {chat_id} ارسال شد")
    except Exception as e:
        logging.error(f"خطا در ارسال پیام خوش‌آمد به گروه {chat_id}: {e}")

# دستور برای نمایش وضعیت فعلی
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    chat_id = update.effective_chat.id
    
    cursor.execute('SELECT join_date FROM groups WHERE chat_id = ?', (chat_id,))
    result = cursor.fetchone()
    
    if result:
        join_date = result[0]
        days = calculate_days(join_date)
        
        if days == 1:
            message = "📊 وضعیت فعلی:\n🎉 امروز اولین روز حضورم در این گروه است!"
        else:
            message = f"📊 وضعیت فعلی:\n📅 امروز {days}مین روز حضورم در این گروه است!"
    else:
        message = "❌ این گروه در سیستم ثبت نشده است. لطفاً من را دوباره به گروه اضافه کنید."
    
    await update.message.reply_text(message)
    conn.close()

# دستور help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "🤖 راهنمای ربات محاسبه روزهای حضور:\n\n"
        "✅ وقتی به گروه اضافه می‌شوم:\n"
        "   - پیام خوش‌آمد ارسال می‌کنم\n"
        "   - روز اول حضور را اعلام می‌کنم\n\n"
        "📅 هر روز ساعت ۹ صبح:\n"
        "   - تعداد روزهای حضورم را اعلام می‌کنم\n\n"
        "🔧 دستورهای موجود:\n"
        "   /start - راه‌اندازی ربات\n"
        "   /status - نمایش وضعیت فعلی\n"
        "   /help - نمایش این راهنما"
    )
    
    await update.message.reply_text(help_text)

# هندلر برای وقتی که ربات به گروه اضافه می‌شود
async def track_chat_member_updates(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # بررسی می‌کنیم که آیا ربات به گروه اضافه شده است
    if update.my_chat_member:
        chat_member = update.my_chat_member
        chat_id = chat_member.chat.id
        
        # اگر ربات به گروه اضافه شده
        if (chat_member.old_chat_member.status == 'left' and 
            chat_member.new_chat_member.status in ['member', 'administrator']):
            
            logging.info(f"ربات به گروه {chat_id} اضافه شد")
            
            # ارسال پیام خوش‌آمدگویی
            await send_welcome_message(chat_id, context)

# هندلر برای دستور start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        await update.message.reply_text(
            "🤖 سلام! من ربات محاسبه روزهای حضور هستم.\n\n"
            "📌 مرا به یک گروه اضافه کنید تا:\n"
            "   • در لحظه ورود، روز اول حضور را اعلام کنم\n"
            "   • هر روز ساعت ۹ صبح، روزهای حضورم را گزارش دهم\n\n"
            "🔧 برای اطلاعات بیشتر از /help استفاده کنید."
        )
    else:
        # اگر در گروه فراخوانی شده، وضعیت را نشان بده
        await status_command(update, context)

# تابع اصلی
def main():
    # مقداردهی اولیه دیتابیس
    init_db()
    
    # ساخت اپلیکیشن
    application = Application.builder().token(BOT_TOKEN).build()
    
    # اضافه کردن هندلرها
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(ChatMemberHandler(track_chat_member_updates, ChatMemberHandler.MY_CHAT_MEMBER))
    
    # تنظیم job برای ارسال پیام روزانه
    job_queue = application.job_queue
    
    # زمان‌بندی برای ارسال روزانه ساعت ۹ صبح
    job_queue.run_daily(send_daily_message, time=time(hour=9, minute=0, second=0))
    
    # شروع ربات
    application.run_polling()
    logging.info("ربات شروع به کار کرد...")

if __name__ == '__main__':
    main()