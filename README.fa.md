[English](README.md) | **[فارسی](README.fa.md)** | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!NOTE]
> این مخزن یک **جعبه‌ابزار clean-room و تنها با کتابخانه استاندارد** است که هسته کارآمد نُه پروژه متن‌باز دور‌زدن قفل منطقه‌ای Antigravity را در یک بسته پایتونی قابل‌ممیزی (`agu`، حدود ۱٬۱۰۰ خط کد) بازتولید می‌کند. فقط **فایل‌های نصب محلی** روی دستگاه خودتان را تغییر می‌دهد؛ خودش به هیچ نقطه پایانی گوگل متصل نمی‌شود، هیچ گواهی‌ای نصب نمی‌کند و هر تغییر دقیقاً بایت‌به‌بایت قابل بازگشت است.

# آنلاک منطقه‌ای Antigravity (`agu`)

![مرکز کنترل آنلاک منطقه‌ای Antigravity](assets/dashboard.png)

`agu` دو دروازه مستقل را که باعث می‌شوند کلاینت دسکتاپ Antigravity بیرون از منطقه مجاز کار نکند حذف می‌کند، به‌همراه یک لایه ترجمه رابط کاربری که اختیاری است. هر لایه **قابل خاموش‌کردن و قابل بازگشت** است.

| لایه | علامتی که رفع می‌کند | روش |
|---|---|---|
| **L1 - دروازه احراز واجدشرایط بودن به‌صورت محلی** | `Unable to verify account eligibility` / `Eligibility check failed` | تغییر نام رشته با طول یکسان داخل `language_server` نوشته‌شده با Go (`ineligible` → `inexigible`) |
| **L2 - دروازه منطقه سرور** | `User location is not supported for the API use` (HTTP 400 بر اساس IP مبدأ) | هدایت فقط همان سه هاست دروازه از مسیر خروجی منطقه مجاز (pin در hosts / پراکسی HTTP / NRPT ویندوز) |
| **UI - بومی‌سازی** | رابط کاربری فقط انگلیسی | مترجم DOM محافظت‌شده که در رندرر الکترون تزریق می‌شود |

هیچ‌چیز اینجا نتیجه ساختگی نمی‌سازد: `agu verify` برای حکم واقعی، **لاگ خود کلاینت** را می‌خواند.

---

## چرا دو دروازه از هم جدا هستند (و چرا L2 وصله نیست)

**L1 یک باگ سمت کلاینت است که می‌توانیم محلی رفعش کنیم.** باینری Go نشست را روی یک رشته فیلد protobuf به نام `ineligible` قفل می‌کند. تغییر نام آن فیلد، همراه با تگ `json:` مربوطه در Go، به واژه‌ای بی‌معنی با طول برابر باعث می‌شود JSON رسیده به کلاینت دیگر فیلدی را که برای قفل‌گذاری می‌شناسد حمل نکند. چون جایگزین **دقیقاً هم‌طول** است، همه‌ی آفست‌ها، جابه‌جایی‌ها (relocations) و چیدمان بخش‌های Mach-O / PE / ELF دست‌نخورده می‌مانند، بنابراین:

- باینری همچنان بارگذاری و اجرا می‌شود،
- `agu restore` به نسخه اصل **عیناً بایت‌به‌بایت** برمی‌گردد،
- و در مک‌اواس، باینری و بسته `.app` به‌صورت ad-hoc دوباره امضا می‌شوند و قرنطینه (quarantine) به‌طور خودکار برداشته می‌شود.

**L2 یک واقعیت شبکه است، نه باگ کلاینت.** گوگل برای IP مبدأ مسدودشده روی `cloudcode-pa.googleapis.com`، `daily-cloudcode-pa.googleapis.com` و `aicode.googleapis.com` پاسخ `HTTP 400 User location is not supported` می‌دهد. هیچ وصله بایتی محلی نمی‌تواند تصمیم سمت سرور بر اساس IP را تغییر دهد. پس L2 **تنها همان سه هاست** را از یک خروجی منطقه مجاز عبور می‌دهد، به یکی از این روش‌ها:

1. pin صریح در `/etc/hosts` به یک آدرس منطقه مجاز (`agu hosts --apply`),
2. یک پراکسی HTTP که `language_server` با متغیر محیطی ۱۱ کاراکتری تغییرنام‌یافته `AG_LS_PROXY` به آن اشاره می‌کند (`agu proxy http://host:port`),
3. قاعده NRPT در ویندوز (بدون root و بدون ویرایش hosts).

یک پروب ساده TCP **نمی‌تواند** این دروازه را ببیند (هر خروجی 401/400 می‌دهد). فقط لاگ خود کلاینت آن را اثبات می‌کند و همان چیزی است که `agu verify` می‌خواند.

---

## نصب

هیچ وابستگی‌ای لازم نیست. پایتون ۳.۹ به بالا.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # فهرست نصب‌ها، هدف‌های وصله و وضعیت فعلی (فقط خواندن)
```

یا `./agu.sh status`.

## دستورها

```bash
agu status                    # فهرست هدف‌ها + وضعیت وصله (فقط خواندن)
agu patch                     # L1: وصله رشته هم‌طول روی باینری‌های Go
agu patch --proxy             # L1 + نصب پشتیبانی مسیر AG_LS_PROXY
agu restore                   # بازگشت L1 (عیناً بایت‌به‌بایت)
agu doctor                    # L2: resolve و پروب هاست‌های دروازه (نقشه فقط خواندن)
agu hosts --apply             # L2: pin هاست‌های دروازه به IP منطقه مجاز (نیازمند sudo)
agu hosts --remove            # L2: حذف pinها
agu proxy http://host:port    # L2: اشاره language_server به پراکسی (بدون root)
agu localize --lang fa        # UI: تزریق مترجم فارسی به app.asar
agu unlocalize                # UI: بازگرداندن app.asar از فایل .orig‌
agu verify                    # خواندن لاگ خود کلاینت برای حکم واقعی
agu update --apply            # نصب آپدیت staged، سپس اجرای دوباره `agu patch`
```

## خروجی واقعی `agu status` (مک‌اواس، Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## نقشه منابع - چه چیزهایی ادغام شد

| مخزن بالادست | روش قرض‌گرفته‌شده | لایه اینجا |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | وصله بایتی دروازه روی `language_server` / `agy` / `main.js` | L1 |
| QNIX `eligibility-antigravity-patcher` | همان دروازه‌ها، اسکن بخش اجرایی + verify/rollback | L1 (مدل ایمنی) |
| confeden `Antigravity` (AI Unlocker) | تغییر نام `ineligible→inexigible` + `AG_LS_PROXY` + مسیریابی DNS | **هسته L1 + L2** |
| vezlin1 `antigravity-bypass-russia` | رله SmartDNS + وصله منطقه محلی | L2 |
| kakajan `antigravity-patch` | ربایش پراکسی با `version.dll` در ویندوز | L2 (مسیر NRPT ویندوز) |
| MIMICTE `Antigravity-zh-CN` | باز کردن `app.asar` + مترجم DOM | UI |
| justhil `agy-tool` | وصله پرسش / پنجره زمینه در باینری | لحاظ نشده (موضوع جدا) |

## قیدهای طراحی

- **فقط کتابخانه استاندارد.** نه `pip install`، نه باینری همراه، نه فراخوانی شبکه از خودش.
- **بازگشت‌پذیری عیناً بایت‌به‌بایت.** هر نوشتن یک `.orig` نگه می‌دارد؛ `restore`، `unhosts` و `unlocalize` به وضعیت دست‌نخورده برمی‌گردند.
- **غیرمخرب.** `patch` تا وقتی برنامه باز است اجرا نمی‌شود مگر با `--force`.
- **بدون رهگیری TLS، بدون نصب گواهی، بدون تله‌متری.**
- **حقیقت به‌جای پروب.** `verify` به لاگ کلاینت اعتماد می‌کند، چون پروب TCP روی هر خروجی 401/400 برمی‌گرداند و مسیر کارآمد را از مسیر مسدود تشخیص نمی‌دهد.

## نکته مهم آپدیت خودکار

وصله‌کردن `app.asar` یا باینری Go امضای گوگل را باطل می‌کند. آن‌گاه در مک‌اواس Squirrel.Mac از آپدیت خودکار با این خطا سر باز می‌زند:

```
Code signature did not pass validation
```

این رفتار موردانتظار است، نه باگ. آپدیت را دستی نصب کنید و بعد دوباره وصله بزنید:

```bash
agu update --apply      # ditto -xk روی zip مرحله‌بندی‌شده، سپس یادآوری برای وصله دوباره
agu patch
```

- **ویندوز:** `Expand-Archive` روی zip مرحله‌بندی‌شده، سپس `agu patch`.
- **لینوکس:** `sudo dpkg -i antigravity*.deb`، سپس `agu patch`.

## راستی‌آزمایی و تست‌ها

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

این مجموعه assert‌محور و فقط با کتابخانه استاندارد است و چهار ناوردا (invariant) مهم را پوشش می‌دهد: تغییر نام طول را حفظ می‌کند و بایت‌به‌بایت رفت‌وبرگشت می‌شود؛ ادغام hosts خودتوان (idempotent) است؛ هدر `app.asar` فایل وصله‌شده را رفت‌وبرگشت می‌دهد؛ و محتوای مترجم هرگز کد منبع اصلی انتهای فایل را خراب نمی‌کند.

## سلب مسئولیت

این یک ابزار شخص‌ثالث برای دور‌زدن **محدودیت منطقه‌ای روی کلاینتی است که از قبل مالک و لایسنس آن هستید**. قابلیت‌های پرداختی را باز نمی‌کند، دسترسی به داده‌ای که مجاز به آن نبودید نمی‌دهد و احراز هویت را دور نمی‌زند؛ تنها یک بررسی مکان را حذف می‌کند و بومی‌سازی رابط کاربری ارائه می‌دهد. فقط جایی استفاده کنید که پیامدهای آن را تحت شرایط سرویس ارائه‌دهنده می‌پذیرید. **همان‌گونه که هست** ارائه می‌شود، بدون ضمانت؛ مسئولیت نصب شما بر عهده خودتان است.