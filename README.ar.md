[English](README.md) | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | **[العربية](README.ar.md)** | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!NOTE]
> هذا المستودع **صندوق أدوات نظيف الغرفة ومعتمد على المكتبة القياسية فقط** يعيد إنتاج القلب العملي لتسعة مشاريع مفتوحة المصدر لتجاوز قفل المنطقة في Antigravity داخل حزمة بايثون واحدة قابلة للتدقيق (`agu`، نحو 1.1 ألف سطر). يعدّل فقط **ملفات التثبيت المحلية** على جهازك: لا يتصل بأي نقطة نهاية تابعة لـ Google، ولا يثبّت أي شهادة، وكل تغيير قابل للعكس بايت ببايت.

# فتح قفل المنطقة في Antigravity (`agu`)

يزيل `agu` بوابتين مستقلتين تجعلان عميل Antigravity لسطح المكتب يرفض العمل خارج منطقة مسموحة، مع طبقة اختيارية لتعريب الواجهة. كل طبقة **قابلة للإيقاف والتراجع**.

| الطبقة | العَرَض الذي تعالجه | التقنية |
|---|---|---|
| **L1 - بوابة التحقق المحلي من الأهلية** | `Unable to verify account eligibility` / `Eligibility check failed` | إعادة تسمية نصية بالطول نفسه داخل ملف `language_server` المكتوب بـ Go (`ineligible` → `inexigible`) |
| **L2 - بوابة المنطقة على الخادم** | `User location is not supported for the API use` (HTTP 400 بحسب IP المصدر) | تمرير المضيفات الثلاثة للبوابة فقط عبر مخرج في منطقة مسموحة (تثبيت في hosts / وسيط HTTP / NRPT في ويندوز) |
| **UI - تعريب** | واجهة بالإنجليزية فقط | مترجم DOM محمي يُحقن في مُصيّر Electron |

لا شيء هنا يختلق نتيجة: يقرأ `agu verify` **سجل العميل نفسه** ليحصل على الحكم الحقيقي.

---

## لماذا البوابتان منفصلتان (ولماذا L2 ليس تعديلًا)

**L1 عيب في العميل يمكن إصلاحه محليًا.** يربط الملف التنفيذي المكتوب بـ Go الجلسة بمقطع حرفي في حقل protobuf اسمه `ineligible`. إعادة تسمية اسم الحقل، مع وسم `json:` الخاص به في Go، إلى كلمة بلا معنى بالطول نفسه تعني أن JSON الذي يستقبله العميل لم يعد يحمل الحقل الذي يعرف كيف يُقفل عليه. ولأن الاستبدال **بالطول نفسه تمامًا**، تبقى كل الإزاحات وإعادات التموضع وتخطيط المقاطع في Mach-O / PE / ELF دون مساس، وبالتالي:

- يظل الملف التنفيذي يُحمَّل ويعمل،
- يعيد `agu restore` النسخة الأصلية **مطابقة بايت ببايت**،
- وفي macOS يُعاد توقيع الملف التنفيذي وحزمة `.app` توقيعًا مؤقتًا (ad-hoc) مع إزالة الحجر الصحي تلقائيًا.

**L2 حقيقة شبكية، لا عيب في العميل.** يجيب Google بـ `HTTP 400 User location is not supported` لأي IP مصدر محظور على `cloudcode-pa.googleapis.com` و`daily-cloudcode-pa.googleapis.com` و`aicode.googleapis.com`. لا يمكن لأي تعديل بايتي محلي أن يغيّر قرارًا من جهة الخادم مبنيًا على IP. لذلك يمرّر L2 **هذه المضيفات الثلاثة فقط** عبر مخرج في منطقة مسموحة، بأحد الخيارات:

1. تثبيت صريح في `/etc/hosts` على عنوان في منطقة مسموحة (`agu hosts --apply`)،
2. وسيط HTTP يُوجَّه إليه `language_server` عبر متغير بيئة مُعاد تسميته بطول 11 حرفًا `AG_LS_PROXY` (`agu proxy http://host:port`)،
3. قاعدة NRPT في ويندوز (بدون root وبدون تعديل hosts).

لا يستطيع فحص TCP عادي **أن يرى** هذه البوابة (كل مخرج يجيب 401/400). سجل العميل نفسه وحده يثبت ذلك، وهو ما يقرأه `agu verify`.

---

## التثبيت

لا تبعيات. بايثون 3.9 أو أحدث.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # سرد التثبيتات وأهداف التعديل والحالة الحالية (قراءة فقط)
```

أو `./agu.sh status`.

## الأوامر

```bash
agu status                    # سرد الأهداف + حالة التعديل (قراءة فقط)
agu patch                     # L1: تعديل نصي بالطول نفسه على ملفات Go التنفيذية
agu patch --proxy             # L1 + تثبيت دعم مسار AG_LS_PROXY
agu restore                   # التراجع عن L1 (بايت ببايت)
agu doctor                    # L2: تحليل وفحص مضيفات البوابة (خطة قراءة فقط)
agu hosts --apply             # L2: تثبيت مضيفات البوابة على عناوين منطقة مسموحة (يتطلب sudo)
agu hosts --remove            # L2: إزالة التثبيتات
agu proxy http://host:port    # L2: توجيه language_server إلى وسيط (بدون root)
agu localize --lang fa        # UI: حقن مترجم في app.asar
agu unlocalize                # UI: استعادة app.asar من ملف .orig
agu verify                    # قراءة سجل العميل نفسه للحكم الحقيقي
agu update --apply            # تثبيت تحديث مُهيأ، ثم إعادة `agu patch`
```

## ماذا يُخرج `agu status` (مخرجات حقيقية، macOS، Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## خريطة المصادر - ما تم دمجه

| المستودع المصدر | التقنية المستعارة | الطبقة هنا |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | تعديل بايتي للبوابة في `language_server` / `agy` / `main.js` | L1 |
| QNIX `eligibility-antigravity-patcher` | البوابات نفسها، فحص المقطع التنفيذي + التحقق والتراجع | L1 (نموذج الأمان) |
| confeden `Antigravity` (AI Unlocker) | إعادة تسمية `ineligible→inexigible` + `AG_LS_PROXY` + توجيه DNS | **قلب L1 + L2** |
| vezlin1 `antigravity-bypass-russia` | مرحّل SmartDNS + تعديل محلي للمنطقة | L2 |
| kakajan `antigravity-patch` | اختطاف الوسيط عبر `version.dll` في ويندوز | L2 (مسار NRPT في ويندوز) |
| MIMICTE `Antigravity-zh-CN` | فك `app.asar` + مترجم DOM | UI |
| justhil `agy-tool` | تعديل الطلب ونافذة السياق في الملف التنفيذي | غير مُضمّن (شأن منفصل) |

## قيود التصميم

- **المكتبة القياسية فقط.** لا `pip install`، ولا ملفات تنفيذية مُرفقة، ولا اتصالات شبكية خاصة به.
- **عكس بايت ببايت.** كل كتابة تحفظ ملف `.orig`؛ ويعيد `restore` و`unhosts` و`unlocalize` إلى الحالة الأصلية.
- **غير مُدمّر.** يرفض `patch` العمل بينما التطبيق مفتوح إلا مع `--force`.
- **لا اعتراض TLS، ولا تثبيت شهادات، ولا قياس عن بُعد.**
- **الحقيقة قبل الفحص.** يثق `verify` بسجل العميل، لأن فحص TCP يجيب 401/400 على كل مخرج ولا يميّز المسار العامل من المحظور.

## ملاحظة مهمة حول التحديث التلقائي

تعديل `app.asar` أو الملف التنفيذي المكتوب بـ Go يُبطل توقيع Google. عندها يرفض Squirrel.Mac في macOS التحديث التلقائي بالخطأ التالي:

```
Code signature did not pass validation
```

هذا متوقع وليس عيبًا. ثبّت التحديث يدويًا ثم أعد التعديل:

```bash
agu update --apply      # ditto -xk لملف zip المُهيأ، ثم تذكير بإعادة التعديل
agu patch
```

- **ويندوز:** `Expand-Archive` لملف zip المُهيأ، ثم `agu patch`.
- **لينكس:** `sudo dpkg -i antigravity*.deb`، ثم `agu patch`.

## التحقق والاختبارات

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

المجموعة مبنية على assert، وبالمكتبة القياسية فقط، وتغطي الثوابت الأربعة المهمة: إعادة التسمية تحافظ على الطول وتعود ذهابًا وإيابًا بايت ببايت؛ دمج hosts مُتماثل (idempotent)؛ ترويسة `app.asar` تعود ذهابًا وإيابًا على ملف معدّل؛ وحمولة المترجم لا تُفسد الكود المصدري في نهاية الملف أبدًا.

## إخلاء المسؤولية

هذه أداة طرف ثالث لتجاوز **قيد إقليمي على عميل تملكه بالفعل وتملك ترخيصه**. لا تفتح ميزات مدفوعة، ولا تمنح وصولًا إلى بيانات لم يكن مسموحًا لك بها، ولا تتجاوز المصادقة؛ إنها تزيل فحصًا للموقع الجغرافي فقط وتوفر تعريبًا للواجهة. استخدمها فقط حيث تقبل التبعات بموجب شروط الخدمة لدى المزوّد. تُقدَّم **كما هي**، دون ضمان؛ وأنت مسؤول عن تثبيتك.