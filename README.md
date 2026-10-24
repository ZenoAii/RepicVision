# Repic Vision 0.9 Preview

**نسخه سورسِ بازطراحی‌شده با پردازش آفلاین واقعی، نه EXE آماده یا محصول تأییدشده برای انتشار عمومی.**

این نسخه عکس را به سرویس ابری ارسال نمی‌کند، مدل دانلود نمی‌کند و توکن API ندارد.
سه روش کلاسیک واقعاً پیاده‌سازی و روی داده مصنوعی دارای مرجع آزمایش شده‌اند.
بک‌اند عصبی NAFNet نوشته شده، اما وزن آموزش‌دیده در این بسته نیست و اجرای آن در محیط سازنده آزمایش نشده است.
همه مدل‌های فهرست درخواست در این نسخه ادغام نشده‌اند؛ `MODEL-STATUS.md` وضعیت دقیق را توضیح می‌دهد.

## روش‌های موجود

- **Non-local Means**: کاهش نویز، بدون مدل آموزش‌دیده.
- **Wiener**: رفع تاری با PSF Gaussian یا حرکت افقی و پارامتر تنظیم‌پذیر.
- **Richardson-Lucy**: رفع تاری تکراری با PSF انتخابی.
- **NAFNet SIDD width64**: مسیر استنتاج محلی کاهش نویز، نیازمند PyTorch و وزن رسمی.
- **NAFNet GoPro width32**: مسیر استنتاج محلی رفع تاری، نیازمند PyTorch و وزن رسمی.

NAFNet اقتباس استنتاجی از معماری رسمی تحت MIT است؛ BasicSR و torchvision وارد برنامه نشده‌اند.
پردازش قطعه‌ای با هم‌پوشانی و blending اجرا می‌شود. تبدیل pooling اختصاصی
NAFNetLocal پیاده نشده؛ نتیجه به‌ویژه برای GoPro نباید هم‌ارز بنچمارک رسمی فرض شود.
مقیاس ۲ تا ۴ فقط Lanczos پس از ترمیم است، **نه super-resolution عصبی**.

## اجرای سورس روی Windows 10/11 x64

Python 3.11 نسخه ۶۴ بیتی نصب باشد:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

نصب وابستگی‌ها اینترنت می‌خواهد؛ پس از نصب، پردازش کاملاً محلی است.
برای دستگاه بدون اینترنت، روی یک ویندوز هم‌معماری و Python 3.11 وابستگی‌ها را تهیه کنید:

```powershell
py -3.11 -m pip download -r requirements.txt -r requirements-build.txt -d wheelhouse
# روی دستگاه مقصد:
.\.venv\Scripts\python.exe -m pip install --no-index --find-links wheelhouse -r requirements.txt
```

برای AI، `requirements-ai.txt` را هم به دانلود/نصب اضافه کنید. wheelهای Windows
را نمی‌توان با دانلود پیش‌فرض روی Linux جایگزین کرد. wheelhouse باید همه وابستگی‌های انتقالی را داشته باشد.
خود نصب‌کننده ساخته‌شده وابستگی‌ها را دربر دارد و هنگام نصب `pip` اجرا نمی‌کند.

## فعال‌سازی NAFNet واقعی

1. PyTorch به‌روز و متناسب با CPU یا CUDA مقصد را نصب کنید:
   `.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt`
2. وزن دقیق را از [مخزن رسمی NAFNet](https://github.com/megvii-research/NAFNet#results-and-pre-trained-models) بگیرید:
   `NAFNet-SIDD-width64.pth` یا `NAFNet-GoPro-width32.pth`.
3. منبع و مجوز وزن را ثبت کنید و هش فایل دریافتی را با `Get-FileHash -Algorithm SHA256` بگیرید.
   اگر ناشر هش معتبر ارائه کرده، با آن مقایسه کنید؛ هشِ محاسبه‌شده توسط خودتان به‌تنهایی اصالت فایل را ثابت نمی‌کند.
4. در تب «الگوریتم‌ها»، مدل مطابق وزن را انتخاب و «افزودن وزن رسمی از فایل محلی» را بزنید.
   یا در خط فرمان:

```powershell
.\.venv\Scripts\python.exe install_model.py --id nafnet-sidd --file C:\Models\NAFNet-SIDD-width64.pth --sha256 YOUR_TRUSTED_64_CHARACTER_HASH
```

وزن در `%LOCALAPPDATA%\RepicVision\models` ثبت می‌شود.
نام/کلید/شکل پارامترها، SHA-256 و اعداد finite هنگام اجرای مدل بررسی می‌شوند.
`torch.load` فقط با `weights_only=True` فراخوانی می‌شود؛ هیچ fallback به pickle آزاد وجود ندارد.
ناهماهنگی یا نبود وزن **خطا می‌دهد، نه خروجی فیلتر ساده به اسم AI**.
فایل وزن نامطمئن نصب نکنید؛ این کنترل‌ها جای sandbox امنیتی یا ممیزی PyTorch را نمی‌گیرند.

## کار با عکس

۱. عکس‌ها را اضافه کنید؛ حداکثر ۲۰۰ فایل در یک صف.
۲. در تب «الگوریتم‌ها» روش را خودتان انتخاب کنید.
۳. با مقیاس 1x شروع کنید. برای Gaussian، شعاع تخمینی تاری را تنظیم کنید.
۴. پردازش را اجرا و قبل/بعد را مقایسه کنید. دکمه توقف، فرایند پردازش را متوقف می‌کند.
۵. نتیجه کامل و گزارش JSON در پوشه خروجی همان اجرا قرار دارد:
   `%LOCALAPPDATA%\RepicVision\output\<run>\<image>\restored.png`.

تصویر ورودی دست‌نخورده باقی می‌ماند. PNG بدون افت کیفیت است؛ EXIF/GPS کپی نمی‌شود،
جهت EXIF اصلاح و کانال شفافیت حفظ می‌شود. مدیریت رنگ حرفه‌ای ICC و حفظ عمق ۱۶ بیت
در این نسخه وجود ندارد: پردازش RGB هشت‌بیتی است.

خروجی بدون تغییر هشدار دارد. مقدار تغییر پیکسل **معیار کیفیت نیست**.
تشخیص no-op پیش از بزرگ‌نمایی انجام می‌شود، تا resize به‌تنهایی ترمیم موفق نام نگیرد.
بدون تصویر مرجع، برنامه نمی‌تواند افزایش واقعی PSNR یا بازیابی قطعی جزئیات را ثابت کند.
PSF اشتباه و تکرار زیاد می‌تواند هاله یا نویز بسازد.

## تست و نمونه قابل‌تکرار

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmark.py
```

`validation/benchmark.json` معیارهای داده مصنوعی با seed ثابت را دارد؛
تصاویر reference/input/output نیز ذخیره می‌شوند.
این آزمایش جای تست روی عکس‌های واقعی، وزن واقعی مدل یا ویندوز را نمی‌گیرد.

اجرای بدون رابط:

```powershell
.\.venv\Scripts\python.exe cli.py noisy.png restored.png --algorithm nlm --strength 9
.\.venv\Scripts\python.exe cli.py blurred.png deblurred.png --algorithm wiener --radius 1.5 --balance 0.003
```

## ساخت نصب‌کننده روی ویندوز

Inno Setup 6 و Python 3.11 x64 لازم‌اند:

```powershell
.\build_windows.ps1
# یا ساخت بدون اینترنت با wheelhouse کامل:
.\build_windows.ps1 -Wheelhouse C:\wheelhouse
```

خروجی مورد انتظار: `installer-output\RepicVision-Setup-0.9.0-Preview.exe`.
این اسکریپت در محیط سازنده این بسته اجرا نشده است؛ فایل EXE همراه بسته نیست.
ساخت پایه فقط روش‌های کلاسیک دارد و PyTorch را وارد EXE نمی‌کند.

برای ساخت AI واقعی، دو وزن ثبت‌شده و manifestهایشان را از پوشه مدل کاربر
به یک پوشه محلی اختصاصی منتقل کنید؛ هردو profile لازم است:

```powershell
.\build_windows.ps1 -AI -ModelDirectory C:\VerifiedModels
```

ساخت AI بدون وزن fail می‌شود. فقط وزن‌هایی را بسته‌بندی کنید که حق توزیعشان را دارید.
workflow ویندوز در `.github/workflows/build-windows.yml` تست، smoke test رابط و EXE،
audit وابستگی‌ها و ساخت نصب‌کننده را اجرا می‌کند. اجرا یا انتشار آن در حساب GitHub شما
در این تحویل انجام نشده است.
گزینه AI در workflow نیازمند یک artifact مورد اعتماد در همان مخزن با نام
`RepicVision-Verified-Models` است که دو manifest و دو وزن ثبت‌شده را در ریشه دارد.
شناسه اجرای حاوی آن را در `model_artifact_run_id` وارد کنید. این بسته چنین artifactی
ایجاد یا بارگذاری نکرده؛ بدون تأمین وزن، ساخت AI عمداً متوقف می‌شود.

## پیش از انتشار عمومی

فهرست `RELEASE-CHECKLIST.md` باید روی ویندوز واقعی تکمیل شود.
نسخه فعلی preview است، امضای دیجیتال ندارد و تضمین «غیرهک‌پذیر» یا «بدون هنگ روی هر سیستم» نمی‌دهد.
محدوده وابستگی‌ها lockfile نیست؛ build نسخه‌های نصب‌شده را ثبت می‌کند.
برای انتشار قابل‌بازتولید، wheelhouse، هش‌ها و نسخه‌های دقیق auditشده را نگه دارید.
