# وضعیت واقعی الگوریتم‌ها در این تحویل

**روش‌های فعال بدون وزن: Non-local Means، Wiener و Richardson-Lucy.**
**NAFNet: کد بک‌اند نوشته شده، ولی وزن آموزش‌دیده همراه نیست و اینجا استنتاج عصبی تست نشده است.**
بقیه مدل‌ها بررسی منبع شده‌اند، نه پیاده‌سازی یا بنچمارک محصول.
این تمایز عمدی است: نام مقاله در منو، پشتیبانی واقعی ایجاد نمی‌کند.

## دو اصلاح علمی

- [arXiv:2107.10833](https://arxiv.org/abs/2107.10833) مربوط به Real-ESRGAN است.
  مقاله [Restormer:2111.09881](https://arxiv.org/abs/2111.09881) است.
- SUPIR و DiffBIR ذاتاً API ابری نمی‌خواهند؛ اجرای محلی با وزن و سخت‌افزار مناسب ممکن است.
  [ODTSR رسمی](https://github.com/RedMediaTech/ODTSR) در README فعلی حداقل ۴۰ گیگابایت
  حافظه GPU و نبود CPU offload را ذکر می‌کند. «یک مرحله» الزاماً «سبک» نیست.
  DPIR هم یک روش plug-and-play با denoiser عصبی است، نه مترادف یک مدل flow-matching.

## اجراشده یا کدنویسی‌شده

- **Non-local Means**: کاهش نویز کلاسیک OpenCV؛ تست کیفیت مصنوعی و تست فایل اجرا شده.
- **Wiener / Richardson-Lucy**: رفع تاری با PSF معلوم/تخمینی؛ تست مصنوعی با PSF منطبق اجرا شده.
- **[NAFNet](https://github.com/megvii-research/NAFNet)**: معماری پایه اقتباسی و لودر
  وزن با پروفایل رسمی SIDD width64 و GoPro width32 نوشته شده. ورود وزن رسمی، PyTorch،
  تست parity و آزمایش عکس واقعی باقی است. NAFNetLocal pooling پیاده نشده.

## بررسی‌شده اما هنوز ادغام‌نشده

- **[SwinIR](https://github.com/JingyunLiang/SwinIR)**:
  گزینه مناسب محلی برای SR/denoise با وزن وظیفه مشخص؛ کد Apache-2.0. بک‌اند این نسخه نیست.
- **[Restormer](https://github.com/swz30/Restormer)**:
  کد MIT و وزن‌های وظیفه‌محور؛ port محیط قدیمی و اعتبارسنجی لازم است.
- **[KBNet](https://github.com/zhangyi-3/KBNet)**:
  کد MIT؛ وزن وظیفه، منبع دریافت و تطبیق دقیق معماری باید بررسی شوند.
- **[CodeFormer](https://github.com/sczhou/CodeFormer)**:
  ویژه چهره؛ وزن/مدل تشخیص جانبی لازم است. مجوز NTU S-Lab محدودیت غیرتجاری دارد.
- **[OSEDiff](https://github.com/cswry/OSEDiff)**:
  استنتاج تک‌مرحله‌ای محلی ممکن است؛ مدل پایه، RAM/DAPE و tokenizerهای محلی هم لازم‌اند.
- **[DiffBIR](https://github.com/XPixelGroup/DiffBIR)**:
  کد Apache-2.0؛ مدل پایه و stage-1/کنترل نیز باید حاضر باشند؛ tiled sampling مصرف را کاهش می‌دهد،
  ولی نیاز سخت‌افزاری را حذف نمی‌کند.
- **[SUPIR](https://github.com/Fanghua-Yu/SUPIR)**:
  SDXL و دارایی‌های جانبی، حافظه زیاد و محدودیت مجوز غیرتجاری؛ سرویس ابری الزامی نیست.
- **[DDNM](https://github.com/wyhuai/DDNM)**:
  کد MIT؛ checkpoint diffusion و تعریف عملگر خرابی لازم دارد.
- **[MAXIM](https://github.com/google-research/maxim)**:
  اجرای محلی ممکن است؛ مخزن archived و محیط JAX/Flax/TensorFlow قدیمی است.
  اتصال ابری MAXIM نسخه قبلی عمداً به این نسخه منتقل نشده است.
- **[PromptRestorer](https://github.com/supersupercong/PromptRestorer)**:
  کد CC BY-NC-SA؛ checkpoint رسمیِ آماده و مسیر استنتاج قابل‌توزیع در بررسی حاضر تأیید نشد.
- **[LucidFlux](https://github.com/W2GenAI-Lab/LucidFlux)**:
  FLUX و چند مدل جانبی، دارایی gated و شرایط غیرتجاری FLUX.1-dev؛ سبک‌سازی آن پروژه مستقلی است.
- **[ODTSR](https://github.com/RedMediaTech/ODTSR)**:
  20B مبتنی بر Qwen-Image؛ کد Apache-2.0، نیاز سخت‌افزاری سنگین طبق مستند رسمی.
- **[DiT4SR](https://github.com/Adam-duan/DiT4SR)**:
  مدل‌های SD3.5/CLIP و اجزای جانبی، مجوز Pi-Lab؛ ارزیابی حقوقی و port Windows لازم است.
- **[HYPIR](https://github.com/XPixelGroup/HYPIR)**:
  استنتاج محلی با SD2.1 و وزن HYPIR، مجوز محدود غیرتجاری.
- **[DPIR](https://github.com/cszn/DPIR)**:
  کد MIT و denoiserهای DRUNet/IRCNN؛ تنظیم operator، وزن و حلقه حل لازم است.

## مقاله موجود، انتشار قابل‌ادغام تأیید نشد

- **[IDaS-SR](https://arxiv.org/abs/2604.24136)**:
  هویت مقاله تأیید شد، اما کد/وزن رسمی author-linked قابل‌ادغام در بررسی حاضر پیدا نشد.
- **[SANA-SR](https://arxiv.org/abs/2605.23451)**:
  مقاله مدل فشرده تک‌مرحله‌ای را توصیف می‌کند؛ وجود کد و checkpoint رسمی در بررسی حاضر تأیید نشد.
  زمان گزارش‌شده در مقاله، سرعت این برنامه روی کامپیوتر کاربر نیست.

برای همه وزن‌ها، مجوز کد با مجوز checkpoint و مدل پایه لزوماً یکی نیست.
گزارش تفصیلی منبع‌به‌منبع در `RESEARCH-SOURCES.md` قرار دارد.
