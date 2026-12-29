# رادار فرصت

## راه‌اندازی
1. در GitHub یک مخزن **Public** بسازید و همهٔ فایل‌ها را با همین پوشه‌بندی آپلود کنید. اگر پوشهٔ `.github` آپلود نشد: Add file، سپس Create new file، نام `.github/workflows/auto_hunt.yml`.
2. در تلگرام با `@BotFather` ربات بسازید، به آن پیام دهید، و chat id را از `https://api.telegram.org/bot<TOKEN>/getUpdates` بردارید.
3. Settings، سپس Secrets and variables، سپس Actions: `TELEGRAM_BOT_TOKEN` و `TELEGRAM_CHAT_ID`.
4. اختیاری (هوش مصنوعی): `LLM_BASE_URL`، `LLM_API_KEY`، `LLM_MODEL` از سرویسی سازگار با OpenAI که شرایطش افغانستان را می‌پذیرد.
5. Settings، سپس Pages: Deploy from a branch، شاخهٔ `main` و پوشهٔ `/docs`.
6. Actions، سپس auto-hunt، سپس Run workflow.
7. آدرس Pages را در موبایل باز کنید و Add to Home Screen را بزنید.

## نکته‌ها
- مخزن و داشبورد عمومی‌اند؛ پیشنهادنامه‌ها و کدها را همه می‌بینند. کلیدها را هرگز در فایل ننویسید.
- زمان‌بندی GitHub دقیق نیست و ممکن است دیر اجرا شود. Reddit ممکن است درخواست‌های GitHub را رد کند.
- بدون هوش مصنوعی فقط فیلتر و پیشنهادنامهٔ قالبی دارید و کدی ساخته نمی‌شود.
- کد ساخته‌شده پیش‌نویس است. پیش از اجرا بخوانید.
