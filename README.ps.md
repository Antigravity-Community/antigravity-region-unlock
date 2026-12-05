[English](README.md) | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md) | **[پښتو](README.ps.md)**

> [!NOTE]
> دا زېرمه یو **پاکه خونه (clean-room)، یوازې معیاري کتابتون** وسیله ده چې د نهو خلاصې سرچینې Antigravity د سیمې د بند د تېرولو پروژو کارکوونکې زړه په یو د پلټلو وړ Python بنډل (`agu`، نږدې ۱٬۱۰۰ کرښې) کې بیا جوړوي. یوازې **ستاسو په خپل ماشین کې د نصب محلي فایلونه** بدلوي: خپله هېڅ د Google پای ټکي ته نه ځي، هېڅ سند نه نصبوي، او هر بدلون په بایټ بایټ ډول د بېرته راګرځېدو وړ دی.

# د Antigravity سیمې بند تېرول (`agu`)

`agu` هغه دوه خپلواکې دروازې لرې کوي چې د Antigravity ډیسکټاپ کلاینټ د اجازه‌لرونکې سیمې څخه بهر کار کولو څخه منع کوي، او همدارنګه د مخ (UI) د ژباړې یو اختیاري پوړ. هر پوړ **د بندېدو او بېرته ګرځېدو وړ** دی.

| پوړ | هغه نښه چې حل کوي | تخنیک |
|---|---|---|
| **L1 - د محلي وړتیا دروازه** | `Unable to verify account eligibility` / `Eligibility check failed` | په Go لیکل شوي `language_server` دننه د هم‌اوږده توري نوم بدلول (`ineligible` → `inexigible`) |
| **L2 - د سرور سیمې دروازه** | `User location is not supported for the API use` (د سرچینې IP له مخې HTTP 400) | یوازې هغه درې دروازې کوربه د اجازه‌لرونکې سیمې د وتلو له لارې تېرول (په hosts کې ټینګول / HTTP پراکسي / د Windows NRPT) |
| **UI - سیمه‌ای کول** | یوازې انګلیسي مخ | په Electron رینډرر کې ټینګ شوی ساتل شوی DOM ژباړونکی |

دلته هېڅ شی پایله نه جعل کوي: `agu verify` د **کلاینټ خپل لاګ** لولي تر څو ریښتینی حکم ترلاسه کړي.

---

## ولې دوه دروازې جلا دي (او ولې L2 پیچ نه دی)

**L1 د کلاینټ یوه نیمګړتیا ده چې محلي ډول یې سمولای شو.** د Go باینري غونډه په protobuf کې د `ineligible` د ساحې توري باندې بندوي. د دې ساحې نوم، د Go د `json:` ټګ سره یوځای، په هم‌اوږده بې‌مانا کلمه بدلول لامل کېږي چې کلاینټ ته رسېدونکی JSON نور هغه ساحه ونه‌لري چې پېژني او پرې بند پلي کوي. ځکه چې بدلون **په بشپړه توګه هم‌اوږد** دی، د Mach-O / PE / ELF ټول افستونه، بیاځای‌مېشتېدنې او د برخو ترتیب لاس‌نه‌وهل شوي پاتې کېږي، له همدې کبله:

- باینري لا هم بار کېږي او ځي،
- `agu restore` اصلي بڼې ته **په بایټ بایټ بشپړه ورته** بېرته ګرځي،
- او په macOS کې باینري او `.app` بنډل په ad-hoc ډول بیا لاسلیک کېږي او quarantine په اتوماتيک ډول لرې کېږي.

**L2 یوه شبکه‌ای حقیقت دی، نه د کلاینټ نیمګړتیا.** Google د بند شوې سرچینې IP لپاره پر `cloudcode-pa.googleapis.com`، `daily-cloudcode-pa.googleapis.com` او `aicode.googleapis.com` د `HTTP 400 User location is not supported` ځواب ورکوي. هېڅ محلي بایټ پیچ نشي کولای چې د سرور اړخ پر IP ولاړ پرېکړه بدله کړي. نو L2 **یوازې هماغه درې کوربه** د اجازه‌لرونکې سیمې د وتلو له لارې لېږي، چې یوه له دغو لارو ټاکل کېږي:

1. په `/etc/hosts` کې د اجازه‌لرونکې سیمې پتې ته ښکاره ټینګول (`agu hosts --apply`),
2. هغه HTTP پراکسي چې `language_server` د ۱۱ توري نوم‌بدل شوي چاپېریال متغیر `AG_LS_PROXY` له لارې ورته اشاره کوي (`agu proxy http://host:port`),
3. د Windows NRPT قاعده (بې له root او بې له hosts سمون).

یو ساده TCP پلټنه **نشي کولای** دا دروازه وویني (هر وتل 401/400 ځوابوي). یوازې د کلاینټ خپل لاګ یې ثابتولای شي، او هماغه دی چې `agu verify` لولي.

---

## نصب

هېڅ تکیه نه غواړي. Python 3.9 یا لوړ.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # د نصبونو، د پیچ هدفونو او اوسني حالت لړلیک (یوازې لوستل)
```

یا `./agu.sh status`.

## حکمونه

```bash
agu status                    # هدفونه + د پیچ حالت (یوازې لوستل)
agu patch                     # L1: پر Go باینریونو د هم‌اوږده توري پیچ
agu patch --proxy             # L1 + د AG_LS_PROXY د لارې ملاتړ نصب
agu restore                   # L1 بېرته ګرځول (په بایټ بایټ)
agu doctor                    # L2: د دروازې کوربه حل او پلټنه (یوازې لوستل کېدونکی پلان)
agu hosts --apply             # L2: د دروازې کوربه د اجازه‌لرونکې سیمې IP ته ټینګول (sudo غواړي)
agu hosts --remove            # L2: ټینګونې لرې کول
agu proxy http://host:port    # L2: language_server پر پراکسي اشاره کول (بې root)
agu localize --lang fa        # UI: په app.asar کې ژباړونکی ټینګول
agu unlocalize                # UI: app.asar له .orig څخه بېرته راوستل
agu verify                    # د ریښتیني حکم لپاره د کلاینټ خپل لاګ لوستل
agu update --apply            # چمتو شوی تازه‌والی نصبول، بیا `agu patch` بیا چلول
```

## څه چې `agu status` چاپوي (ریښتینی وتل، macOS، Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## د سرچینو نقشه - څه چې یوځای شول

| پورتنۍ زېرمه | پور شوی تخنیک | دلته پوړ |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | په `language_server` / `agy` / `main.js` باندې د دروازې بایټ پیچ | L1 |
| QNIX `eligibility-antigravity-patcher` | هماغه دروازې، د اجرا وړ برخې سکن + verify/rollback | L1 (د خوندیتوب ماډل) |
| confeden `Antigravity` (AI Unlocker) | `ineligible→inexigible` نوم بدلول + `AG_LS_PROXY` + د DNS لارښونه | **د L1 + L2 زړه** |
| vezlin1 `antigravity-bypass-russia` | SmartDNS ریلې + محلي سیمې پیچ | L2 |
| kakajan `antigravity-patch` | په Windows کې د `version.dll` پراکسي غلا | L2 (د Windows NRPT لاره) |
| MIMICTE `Antigravity-zh-CN` | د `app.asar` خلاصول + DOM ژباړونکی | UI |
| justhil `agy-tool` | په باینري کې د پوښتنې / د متن کړکۍ پیچ | نه دی شامل (جلا موضوع) |

## د ډیزاین محدودیتونه

- **یوازې معیاري کتابتون.** نه `pip install`، نه ګډ باینریونه، نه خپل شبکه‌ای غږونه.
- **په بایټ بایټ بېرته ګرځېدل.** هر لیکنه یو `.orig` ساتي؛ `restore`، `unhosts` او `unlocalize` پاک حالت ته بېرته ګرځي.
- **نازیانمنونکی.** `patch` تر هغه نه چلېږي چې اپلیکیشن پرانیستی وي، مګر د `--force` سره.
- **بې TLS منځګړیتوب، بې سند نصبولو، بې ټیلمیټري.**
- **حقیقت پر پلټنې.** `verify` د کلاینټ لاګ باور کوي، ځکه TCP پلټنه پر هر وتل 401/400 ځوابوي او کارکوونکې لاره له بندې شوې لارې نه شي توپیرولای.

## د اتوماتیک تازه‌والي مهم یادښت

د `app.asar` یا Go باینري پیچ کول د Google لاسلیک باطلوي. بیا په macOS کې Squirrel.Mac له دې غلطۍ سره اتوماتیک تازه‌والی ردوي:

```
Code signature did not pass validation
```

دا تمه‌شوې ده، نه نیمګړتیا. تازه‌والی په لاسي ډول نصب کړئ او بیا پیچ کړئ:

```bash
agu update --apply      # د چمتو zip لپاره ditto -xk، بیا د بیا پیچ یادونه
agu patch
```

- **Windows:** د چمتو zip لپاره `Expand-Archive`، بیا `agu patch`.
- **Linux:** `sudo dpkg -i antigravity*.deb`، بیا `agu patch`.

## تصدیق او ازموینې

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

دا ټولګه پر assert ولاړه، یوازې معیاري کتابتون کاروي او هغه څلور مهم نامتغیرونه پوښي: نوم بدلون اوږدوالی ساتي او په بایټ بایټ ګرځي‌راځي؛ د hosts یوځای کول idempotent دي؛ د `app.asar` سرلیک پر پیچ شوي فایل ګرځي‌راځي؛ او د ژباړونکي محتوا هېڅکله د فایل په پای کې اصلي سرچینه نه خرابوي.

## د مسؤلیت انکار

دا د درېیمې خوا وسیله ده د **هغه کلاینټ باندې د سیمې محدودیت د تېرولو لپاره چې تاسو دمخه یې مالک یاست او جواز لرئ**. تادې شوې ځانګړنې نه خلاصوي، هغه ډاټا ته لاسرسی نه ورکوي چې تاسو ورته حق نه لرئ، او تصدیق نه تېروي؛ یوازې د ځای یوه پلټنه لرې کوي او د مخ سیمه‌ای کول وړاندې کوي. یوازې هغه ځای وکاروئ چې د برابرونکي د خدمت شرایطو له مخې پایلې منئ. **هماغسې چې ده** وړاندې کېږي، بې تضمین؛ ستاسو د نصب مسؤلیت ستاسو پر غاړه دی.