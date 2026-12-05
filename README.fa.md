[English](README.md) | **[فارسی](README.fa.md)** | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!IMPORTANT]
> **تست‌شده و سازگار با Antigravity نسخه `2.38.0`** (مک‌اواس، ویندوز، لینوکس) — وصله‌های باینری/IDE (L1)، مسیریابی پراکسی (L2)، فارسی‌سازی رابط کاربری، ورود با گوگل و پایش زنده میزان مصرف اکانت‌ها روی **Antigravity 2.38.0** آزمایش شده و بدون مشکل کار می‌کنند.

> [!NOTE]
> این مخزن یک **جعبه‌ابزار clean-room و تنها با کتابخانه استاندارد پایتون (`agu`)** بدون هیچ وابستگی خارجی (`pip install` لازم نیست) است. فقط **فایل‌های نصب محلی** روی دستگاه خودتان را تغییر می‌دهد، هیچ گواهی ریشه‌ای نصب نمی‌کند و هر تغییر دقیقاً قابل بازگشت است.

# آنلاک منطقه‌ای Antigravity (`agu`)

![مرکز کنترل آنلاک منطقه‌ای Antigravity](assets/dashboard.png)

`agu` محدودیت‌های منطقه‌ای کلاینت دسکتاپ، IDE و افزونه VS Code آنتی‌گرویتی را برمی‌دارد و یک **مرکز کنترل کامل (داشبورد وب + منوی ترمینال TUI + خط فرمان CLI)** شامل **ورود چنداکانته با گوگل، سوییچ یک‌کلیکه، نوارهای زنده مصرف ۵ ساعته و هفتگی، رله SmartDNS، دیده‌بان آپدیت و رابط ۹ زبانه** ارائه می‌دهد.

| لایه / قابلیت | مشکلی که حل می‌کند | روش اجرا |
|---|---|---|
| **L1 — دروازه احراز محلی** | `Unable to verify account eligibility` / `Eligibility check failed` | تغییر نام رشته هم‌طول در باینری Go (`ineligible` → `inexigible`) + وصله IDE (`agu ide`) و افزونه VS Code (`agu vscode`) |
| **L2 — دروازه منطقه سرور** | `User location is not supported for the API use` (HTTP 400 بر اساس IP) | هدایت فقط ۳ هاست دروازه از طریق `hosts` (`agu hosts`)، `AG_LS_PROXY` (`agu proxy`)، رله داخلی SmartDNS (`agu serve-proxy`) یا NRPT ویندوز |
| **مدیریت چنداکانته و مصرف** | جابه‌جایی بین اکانت‌ها و مشاهده محدودیت ۵ ساعته/هفتگی | ورود مستقیم OAuth2 گوگل (`agu login`)، سوییچ پروفایل (`agu accounts`) و پایش زنده مصرف (`agu quota`) |
| **داشبورد وب و منوی تعاملی** | کنترل گرافیکی بدون نیاز به حفظ دستورات | داشبورد وب محلی محافظت‌شده با CSRF (`agu ui`) همراه با نوار مصرف + منوی تعاملی ترمینال (`agu`) |
| **بومی‌سازی رابط کاربری** | رابط کاربری فقط انگلیسی | تزریق مترجم DOM فارسی در `app.asar` (`agu localize`) + پشتیبانی از ۹ زبان در ابزار (`en, fa, ru, be, ar, ko, es, zh, ps`) |
| **آپدیت امن و دیده‌بان خودکار** | از بین رفتن وصله پس از آپدیت | نصب آپدیت دستی (`agu update --apply`) + دیده‌بان LaunchAgent در مک برای وصله خودکار (`--watch-install`) |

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

## دستورها و تمامی آپشن‌ها

### آپشن‌های عمومی (قابل استفاده با همه دستورات)
- `--lang <code>` — زبان رابط (`en`, `fa`, `ru`, `be`, `ar`, `ko`, `es`, `zh`, `ps`)
- `--json` — خروجی JSON ساختاریافته
- `-q`, `--quiet` — کاهش خروجی‌های غیرضروری
- `-V`, `--version` — نمایش نسخه `agu`

### داشبوردها و تنظیم زبان
```bash
agu                                    # باز کردن مرکز کنترل تعاملی ترمینال (TUI)
agu ui [--port N] [--no-browser]       # باز کردن داشبورد وب محلی (اکانت‌ها، نوار مصرف، L1/L2، دکتر)
agu lang [code]                        # نمایش یا ذخیره زبان رابط
```

### آنلاک یک‌مرحله‌ای و وصله L1
```bash
agu auto [--ui-lang fa]                # بستن برنامه، وصله L1، فارسی‌سازی، تنظیم L2، اجرای مجدد و بررسی
agu status                             # نمایش برنامه‌ها، باینری‌ها، وضعیت IDE/VS Code و وصله‌ها
agu patch [--proxy] [--no-resign] [--force]  # L1: وصله باینری Go (--proxy مسیر AG_LS_PROXY را اضافه می‌کند)
agu restore [--no-resign]              # بازگرداندن وصله L1 (بایت‌به‌بایت)
agu ide [--restore] [--path FILE]      # وصله یا بازگردانی main.js در Antigravity IDE
agu vscode [--restore] [--path FILE]   # وصله یا بازگردانی افزونه VS Code
```

### شبکه و پراکسی L2
```bash
agu doctor                             # بررسی DoH و پینگ TCP هاست‌های دروازه (فقط خواندن)
agu hosts [--apply | --remove]         # ثبت یا حذف هاست‌های دروازه در /etc/hosts (نیازمند sudo/admin)
agu proxy <url>                        # تنظیم AG_LS_PROXY (پراکسی‌های موقت MITM را رد می‌کند)
agu serve-proxy [--port 10810] [--upstream URL]  # اجرای رله محلی SmartDNS CONNECT
agu clean-env                          # پاک‌سازی متغیرهای قدیمی HTTPS_PROXY / HTTP_PROXY
```

### لاگین چنداکانته، سوییچ و میزان مصرف
```bash
agu login [name] [--no-browser] [--no-activate]  # ورود با گوگل (OAuth2 PKCE) و ذخیره/فعال‌سازی پروفایل
agu accounts <scope> list|ls                     # لیست پروفایل‌های ذخیره‌شده (scope: cli-manager | ide)
agu accounts <scope> login [name] [--no-browser] [--no-activate]  # ورود با گوگل در cli-manager
agu accounts <scope> save <name>                 # ذخیره نشست فعلی به‌عنوان پروفایل
agu accounts <scope> switch|use <name>           # سوییچ به اکانت دیگر
agu accounts <scope> rename <old> <new>          # تغییر نام پروفایل
agu accounts <scope> rm|remove <name>            # حذف پروفایل
agu accounts <scope> logout                      # خروج از نشست فعال
agu quota [--scope cli-manager|ide] [--name P]   # نمایش زنده مصرف ۵ ساعته، هفتگی و زمان ریست
```

### بومی‌سازی، آپدیت و عیب‌یابی
```bash
agu localize [--ui-lang fa]            # تزریق مترجم فارسی در app.asar
agu unlocalize                         # بازگرداندن app.asar از نسخه پشتیبان .orig
agu verify                             # خواندن لاگ کلاینت برای حکم واقعی (OK / BLOCKED)
agu logs [-n 30]                       # نمایش لاگ‌های تشخیصی agu
agu update [--apply]                   # نصب آپدیت staged و وصله مجدد
agu update --repatch                   # اعمال مجدد وصله‌ها پس از آپدیت خارجی
agu update --watch-install             # نصب LaunchAgent مک برای وصله خودکار پس از آپدیت
agu update --watch-remove              # حذف LaunchAgent دیده‌بان آپدیت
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
python3 -m unittest discover -s tests -q
# Ran 54 tests — OK
```

این مجموعه تست بدون نیاز به کتابخانه خارجی اجرا می‌شود و وصله بایت‌به‌بایت L1، ادغام hosts، راندتریپ `app.asar`، مترجم UI، وصله IDE/VS Code، رله SmartDNS، تکمیل بودن ترجمه در هر ۹ زبان، ورود OAuth گوگل و چرخه پروفایل‌ها، محاسبه مصرف/خطاها و APIهای داشبورد وب را پوشش می‌دهد.

## سلب مسئولیت

این یک ابزار شخص‌ثالث برای دور‌زدن **محدودیت منطقه‌ای روی کلاینتی است که از قبل مالک و لایسنس آن هستید**. قابلیت‌های پرداختی را باز نمی‌کند، دسترسی به داده‌ای که مجاز به آن نبودید نمی‌دهد و احراز هویت را دور نمی‌زند؛ تنها یک بررسی مکان را حذف می‌کند و بومی‌سازی رابط کاربری ارائه می‌دهد. فقط جایی استفاده کنید که پیامدهای آن را تحت شرایط سرویس ارائه‌دهنده می‌پذیرید. **همان‌گونه که هست** ارائه می‌شود، بدون ضمانت؛ مسئولیت نصب شما بر عهده خودتان است.