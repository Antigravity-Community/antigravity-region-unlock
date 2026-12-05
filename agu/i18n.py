"""Multilingual UI catalog + terminal styling for agu (stdlib only).

One tuple per key, values in LANGS order:
    (en, fa, ru, be, ar, ko, es, zh, ps)

Language resolution: --lang > $AGU_LANG > ~/.agu_lang > $LC_ALL/$LANG > en.
Colour is on only for a TTY, and honours NO_COLOR / AGU_COLOR=0|1.
"""
from __future__ import annotations
import os, sys

LANGS = ("en", "fa", "ru", "be", "ar", "ko", "es", "zh", "ps")
RTL = frozenset({"fa", "ar", "ps"})
NAMES = {
    "en": "English", "fa": "فارسی", "ru": "Русский", "be": "Беларуская",
    "ar": "العربية", "ko": "한국어", "es": "Español", "zh": "简体中文", "ps": "پښتو",
}

# fmt: off
CAT = {
"desc": (
 "Antigravity region-unlock toolkit",
 "جعبه‌ابزار دورزدن قفل منطقه Antigravity",
 "Утилита разблокировки региона Antigravity",
 "Утыліта разблакіроўкі рэгіёна Antigravity",
 "أداة فتح قفل المنطقة في Antigravity",
 "Antigravity 지역 잠금 해제 도구",
 "Kit de desbloqueo regional de Antigravity",
 "Antigravity 区域解锁工具",
 "د Antigravity سیمې بند تېرولو وسیله"),
"h_status": (
 "show targets and patch state",
 "نمایش هدف‌ها و وضعیت وصله",
 "показать цели и состояние патча",
 "паказаць мэты і стан патча",
 "عرض الأهداف وحالة التعديل",
 "대상과 패치 상태 표시",
 "mostrar objetivos y estado del parche",
 "显示目标与补丁状态",
 "هدفونه او د پیچ حالت ښودل"),
"h_patch": (
 "L1: string-patch the Go binaries (--proxy: also the route var)",
 "L1: وصله رشته‌ای باینری‌های Go (--proxy: متغیر مسیر هم)",
 "L1: патч строк в Go-бинарниках (--proxy: и переменная маршрута)",
 "L1: патч радкоў у Go-бінарніках (--proxy: і зменная маршруту)",
 "L1: تعديل نصي لملفات Go (--proxy: ومتغير المسار)",
 "L1: Go 바이너리 문자열 패치 (--proxy: 경로 변수 포함)",
 "L1: parche de cadenas en binarios Go (--proxy: y variable de ruta)",
 "L1：对 Go 二进制做字符串补丁（--proxy：同时装路由变量）",
 "L1: پر Go باینریونو د تورو پیچ (--proxy: د لارې متغیر هم)"),
"h_restore": (
 "revert the L1 patch (byte-exact)",
 "بازگرداندن وصله L1 (بایت‌به‌بایت)",
 "откат патча L1 (байт-в-байт)",
 "адкат патча L1 (байт-у-байт)",
 "التراجع عن تعديل L1 (بايت ببايت)",
 "L1 패치 되돌리기 (바이트 단위 일치)",
 "revertir el parche L1 (byte a byte)",
 "回滚 L1 补丁（逐字节一致）",
 "L1 پیچ بېرته ګرځول (په بایټ بایټ)"),
"h_doctor": (
 "L2: resolve and probe the gate hosts (read-only)",
 "L2: resolve و پروب هاست‌های دروازه (فقط خواندن)",
 "L2: resolve и проба хостов шлюза (только чтение)",
 "L2: resolve і проба хостаў шлюза (толькі чытанне)",
 "L2: تحليل وفحص مضيفات البوابة (قراءة فقط)",
 "L2: 게이트 호스트 확인 및 프로브 (읽기 전용)",
 "L2: resolver y sondear los hosts de la puerta (solo lectura)",
 "L2：解析并探测关卡主机（只读）",
 "L2: د دروازې کوربه حل او پلټنه (یوازې لوستل)"),
"h_hosts": (
 "L2: pin gate hosts to permitted-region addresses",
 "L2: pin هاست‌های دروازه به آدرس‌های منطقه مجاز",
 "L2: привязать хосты шлюза к адресам разрешённого региона",
 "L2: прывязаць хасты шлюза да адрасоў дазволенага рэгіёна",
 "L2: تثبيت مضيفات البوابة على عناوين منطقة مسموحة",
 "L2: 게이트 호스트를 허용 지역 주소로 고정",
 "L2: fijar los hosts de la puerta a direcciones de región permitida",
 "L2：把关卡主机固定到许可区域地址",
 "L2: د دروازې کوربه د اجازه‌لرونکې سیمې پتې ته ټینګول"),
"h_proxy": (
 "L2: point language_server at a permitted-region proxy",
 "L2: اشاره language_server به پراکسی منطقه مجاز",
 "L2: направить language_server на прокси разрешённого региона",
 "L2: накіраваць language_server на проксі дазволенага рэгіёна",
 "L2: توجيه language_server إلى وسيط منطقة مسموحة",
 "L2: language_server를 허용 지역 프록시로 지정",
 "L2: apuntar language_server a un proxy de región permitida",
 "L2：让 language_server 走许可区域代理",
 "L2: language_server د اجازه‌لرونکې سیمې پراکسي ته اشاره کول"),
"h_localize": (
 "UI: inject the translator into app.asar",
 "UI: تزریق مترجم در app.asar",
 "UI: внедрить переводчик в app.asar",
 "UI: увесці перакладчык у app.asar",
 "UI: حقن المترجم في app.asar",
 "UI: app.asar에 번역기 주입",
 "UI: inyectar el traductor en app.asar",
 "UI：向 app.asar 注入翻译器",
 "UI: په app.asar کې ژباړونکی ټینګول"),
"h_unlocalize": (
 "UI: restore app.asar from the pristine backup",
 "UI: بازگرداندن app.asar از نسخه پشتیبان اصل",
 "UI: вернуть app.asar из чистого бэкапа",
 "UI: вярнуць app.asar з чыстага бэкапа",
 "UI: استعادة app.asar من النسخة الأصلية",
 "UI: 원본 백업에서 app.asar 복원",
 "UI: restaurar app.asar desde el respaldo original",
 "UI：从原始备份还原 app.asar",
 "UI: app.asar له اصلي بیک‌اپ څخه بېرته راوستل"),
"h_verify": (
 "read the client's own log for the real verdict",
 "خواندن لاگ خود کلاینت برای حکم واقعی",
 "прочитать лог самого клиента для реального вердикта",
 "прачытаць лог самога кліента для рэальнага вердыкта",
 "قراءة سجل العميل نفسه للحكم الحقيقي",
 "실제 판정을 위해 클라이언트 로그 읽기",
 "leer el registro del propio cliente para el veredicto real",
 "读取客户端自身日志以取得真实结论",
 "د ریښتیني حکم لپاره د کلاینټ خپل لاګ لوستل"),
"h_auto": (
 "one-shot: quit, patch, relaunch, attempt L2, verify",
 "یک‌مرحله‌ای: بستن، وصله، اجرا، تلاش L2، بررسی",
 "одним заходом: закрыть, патч, запуск, L2, проверка",
 "адным заходам: закрыць, патч, запуск, L2, праверка",
 "دفعة واحدة: إغلاق، تعديل، تشغيل، L2، تحقق",
 "한 번에: 종료, 패치, 재실행, L2, 검증",
 "de una vez: cerrar, parche, relanzar, L2, verificar",
 "一次性：关闭、补丁、重启、尝试 L2、验证",
 "په یو ځل: بندول، پیچ، بیا چلول، L2، تصدیق"),
"h_update": (
 "install a staged update, then re-run patch",
 "نصب آپدیت آماده‌شده، سپس اجرای دوباره patch",
 "установить подготовленное обновление, затем снова patch",
 "усталяваць падгатаванае абнаўленне, затым зноў patch",
 "تثبيت تحديث جاهز، ثم إعادة patch",
 "준비된 업데이트 설치 후 patch 다시 실행",
 "instalar una actualización preparada y luego reejecutar patch",
 "安装已暂存的更新，然后重新执行 patch",
 "چمتو شوی تازه‌والی نصب، بیا patch بیا چلول"),
"h_lang": (
 "show or set the interface language",
 "نمایش یا تنظیم زبان رابط",
 "показать или задать язык интерфейса",
 "паказаць або задаць мову інтэрфейсу",
 "عرض أو تعيين لغة الواجهة",
 "인터페이스 언어 표시 또는 설정",
 "mostrar o fijar el idioma de la interfaz",
 "显示或设置界面语言",
 "د مخ ژبه ښودل یا ټاکل"),
"status_title": (
 "Antigravity installs:",
 "نصب‌های Antigravity:",
 "Установки Antigravity:",
 "Усталёўкі Antigravity:",
 "تثبيتات Antigravity:",
 "Antigravity 설치:",
 "Instalaciones de Antigravity:",
 "Antigravity 安装：",
 "د Antigravity نصبونه:"),
"status_bins": (
 "Patchable Go binaries:",
 "باینری‌های Go قابل وصله:",
 "Патчабельные Go-бинарники:",
 "Патчабельныя Go-бінарнікі:",
 "ملفات Go القابلة للتعديل:",
 "패치 가능한 Go 바이너리:",
 "Binarios Go parcheables:",
 "可打补丁的 Go 二进制：",
 "د پیچ وړ Go باینریونه:"),
"status_asar": (
 "UI (app.asar):",
 "رابط کاربری (app.asar):",
 "Интерфейс (app.asar):",
 "Інтэрфейс (app.asar):",
 "الواجهة (app.asar):",
 "인터페이스 (app.asar):",
 "Interfaz (app.asar):",
 "界面 (app.asar)：",
 "مخ (app.asar):"),
"tag_patched": ("PATCHED", "وصله‌شده", "ПАТЧЕН", "ПАТЧАНА", "معدّل", "패치됨", "PARCADO", "已打补丁", "پیچ شوی"),
"tag_original": ("original", "اصل", "исходный", "зыходны", "أصلي", "원본", "original", "原始", "اصلي"),
"none_bin": (
 "none found - is Antigravity installed?",
 "چیزی یافت نشد - آیا Antigravity نصب است؟",
 "не найдено - Antigravity установлен?",
 "не знойдзена - Antigravity усталяваны?",
 "لا شيء موجود - هل Antigravity مثبّت؟",
 "찾지 못함 - Antigravity가 설치되어 있나요?",
 "nada encontrado - ¿está instalado Antigravity?",
 "未找到，Antigravity 安装了吗？",
 "هېڅ ونه موندل شو - Antigravity نصب دی؟"),
"no_ls": (
 "no language_server found",
 "language_server یافت نشد",
 "language_server не найден",
 "language_server не знойдзены",
 "لم يُعثر على language_server",
 "language_server를 찾지 못함",
 "no se encontró language_server",
 "未找到 language_server",
 "language_server ونه موندل شو"),
"running": (
 "Antigravity is running - close it first, or pass --force",
 "Antigravity در حال اجراست - اول ببندید، یا --force بدهید",
 "Antigravity запущен - закройте его или передайте --force",
 "Antigravity запушчаны - зачыніце яго або перадайце --force",
 "Antigravity قيد التشغيل - أغلقه أولًا أو مرّر ‎--force",
 "Antigravity 실행 중 - 먼저 닫거나 --force를 넘기세요",
 "Antigravity está en ejecución - ciérralo o pasa --force",
 "Antigravity 正在运行，请先关闭或加 --force",
 "Antigravity پرانیستی دی - لومړی یې بند کړئ یا --force ورکړئ"),
"patched_ok": (
 "patched: {note}  {p}",
 "وصله شد: {note}  {p}",
 "пропатчен: {note}  {p}",
 "прапатчаны: {note}  {p}",
 "عُدّل: {note}  {p}",
 "패치됨: {note}  {p}",
 "parcheado: {note}  {p}",
 "已打补丁：{note}  {p}",
 "پیچ شو: {note}  {p}"),
"restored_ok": (
 "restored: {p} -> patched={st}",
 "بازگردانده شد: {p} -> وصله={st}",
 "восстановлен: {p} -> патч={st}",
 "адноўлены: {p} -> патч={st}",
 "استُعيد: {p} -> معدّل={st}",
 "복원됨: {p} -> 패치={st}",
 "restaurado: {p} -> parche={st}",
 "已还原：{p} -> 补丁={st}",
 "بېرته راوستل شو: {p} -> پیچ={st}"),
"failed": (
 "FAILED {p}: {e}",
 "ناموفق {p}: {e}",
 "СБОЙ {p}: {e}",
 "ЗБОЙ {p}: {e}",
 "فشل {p}: {e}",
 "실패 {p}: {e}",
 "FALLÓ {p}: {e}",
 "失败 {p}：{e}",
 "ناکام {p}: {e}"),
"doctor_resolving": (
 "Resolving gate hosts (DoH, falling back to system DNS)...",
 "در حال resolve هاست‌های دروازه (DoH، سپس DNS سیستم)...",
 "Разрешение хостов шлюза (DoH, затем системный DNS)...",
 "Разрозванне хостаў шлюза (DoH, затым сістэмны DNS)...",
 "جارٍ تحليل مضيفات البوابة (DoH ثم DNS النظام)...",
 "게이트 호스트 확인 중 (DoH, 다음 시스템 DNS)...",
 "Resolviendo hosts de la puerta (DoH, luego DNS del sistema)...",
 "正在解析关卡主机（DoH，退回系统 DNS）...",
 "د دروازې کوربه حلېږي (DoH، بیا سیسټم DNS)..."),
"doctor_unres": ("unresolved", "حل نشد", "не разрешён", "не разрозван", "غير محلول", "확인 불가", "sin resolver", "未解析", "حل نه شو"),
"doctor_unreach": ("unreachable", "دسترسی‌ناپذیر", "недостижим", "недасяжны", "غير قابل للوصول", "도달 불가", "inalcanzable", "不可达", "نه رسېدونکی"),
"doctor_notes": (
 "A TCP probe cannot see the region gate (every exit answers 401/400).\nOnly `agu verify` (the client's own log) proves the account really works.\nIn a blocked region, DoH and system DNS both fail or lie; Layer 2 needs a\npermitted-region exit: `agu proxy http://host:port` (patched with --proxy).",
 "پروب TCP دروازه منطقه را نمی‌بیند (هر خروجی 401/400 می‌دهد).\nفقط `agu verify` (لاگ خود کلاینت) اثبات می‌کند حساب واقعاً کار می‌کند.\nدر منطقه مسدود، DoH و DNS سیستم هر دو شکست می‌خورند یا دروغ می‌گویند؛ لایه ۲ به\nیک خروجی منطقه مجاز نیاز دارد: `agu proxy http://host:port` (با --proxy وصله شود).",
 "TCP-проба не видит региональный шлюз (любой выход отвечает 401/400).\nТолько `agu verify` (лог самого клиента) доказывает, что аккаунт работает.\nВ заблокированном регионе DoH и системный DNS лгут; слою 2 нужен\nвыход разрешённого региона: `agu proxy http://host:port` (патч с --proxy).",
 "TCP-проба не бачыць рэгіянальны шлюз (любы выхад адказвае 401/400).\nТолькі `agu verify` (лог самога кліента) даказвае, што акаўнт працуе.\nУ заблакаваным рэгіёне DoH і сістэмны DNS лгуць; слою 2 патрэбны\nвыхад дазволенага рэгіёна: `agu proxy http://host:port` (патч з --proxy).",
 "فحص TCP لا يرى بوابة المنطقة (كل مخرج يجيب 401/400).\nفقط `agu verify` (سجل العميل نفسه) يثبت أن الحساب يعمل فعلًا.\nفي منطقة محظورة يكذب DoH وDNS النظام؛ الطبقة 2 تحتاج\nمخرجًا في منطقة مسموحة: `agu proxy http://host:port` (مع --proxy).",
 "TCP 프로브는 지역 게이트를 볼 수 없습니다 (모든 출구가 401/400).\n`agu verify`(클라이언트 로그)만이 계정이 실제 작동함을 증명합니다.\n차단 지역에서는 DoH와 시스템 DNS가 모두 실패하거나 거짓말합니다. L2에는\n허용 지역 출구가 필요합니다: `agu proxy http://host:port` (--proxy로 패치).",
 "Una sonda TCP no ve la puerta regional (toda salida responde 401/400).\nSolo `agu verify` (el registro del cliente) prueba que la cuenta funciona.\nEn una región bloqueada, DoH y el DNS del sistema fallan o mienten; la capa 2 necesita\nuna salida de región permitida: `agu proxy http://host:port` (con --proxy).",
 "TCP 探测看不到区域关卡（任何出口都返回 401/400）。\n只有 `agu verify`（客户端自身日志）能证明账户确实可用。\n在被封锁区域，DoH 与系统 DNS 都会失败或说谎；第 2 层需要一个\n许可区域出口：`agu proxy http://host:port`（以 --proxy 打补丁）。",
 "TCP پلټنه د سیمې دروازه نه شي لیدلای (هر وتل 401/400 ځوابوي).\nیوازې `agu verify` (د کلاینټ خپل لاګ) ثابتولای شي چې حساب واقعاً کار کوي.\nپه بند شوې سیمه کې DoH او سیسټم DNS دواړه ناکامېږي یا درواغ وایي؛ L2 ته\nد اجازه‌لرونکې سیمې وتل غواړي: `agu proxy http://host:port` (له --proxy سره پیچ)."),
"hosts_nores": (
 "no reachable permitted-region address found",
 "هیچ آدرس دسترسی‌پذیرِ منطقه مجاز یافت نشد",
 "не найден достижимый адрес разрешённого региона",
 "не знойдзены дасяжны адрас дазволенага рэгіёна",
 "لم يُعثر على عنوان قابل للوصول في منطقة مسموحة",
 "도달 가능한 허용 지역 주소를 찾지 못함",
 "no se encontró una dirección alcanzable de región permitida",
 "未找到可达的许可区域地址",
 "د اجازه‌لرونکې سیمې رسېدونکې پته ونه موندل شوه"),
"hosts_plan": ("plan:", "نقشه:", "план:", "план:", "الخطة:", "계획:", "plan:", "计划：", "پلان:"),
"hosts_dry": (
 "(dry run) re-run with --apply (needs sudo)",
 "(اجرای آزمایشی) با --apply دوباره اجرا کنید (نیازمند sudo)",
 "(пробный прогон) перезапустите с --apply (нужен sudo)",
 "(прабежны запуск) перазапусціце з --apply (патрэбны sudo)",
 "(تجربة) أعد التشغيل مع ‎--apply (يتطلب sudo)",
 "(시험 실행) --apply로 다시 실행 (sudo 필요)",
 "(simulación) reejecuta con --apply (requiere sudo)",
 "（试运行）加 --apply 重新执行（需要 sudo）",
 "(ازموینه) له --apply سره بیا چل کړئ (sudo غواړي)"),
"hosts_removed": (
 "gate hosts unpinned",
 "هاست‌های دروازه آزاد شدند",
 "хосты шлюза отвязаны",
 "хасты шлюза адвязаны",
 "أُزيل تثبيت مضيفات البوابة",
 "게이트 호스트 고정 해제됨",
 "hosts de la puerta desfijados",
 "关卡主机已取消固定",
 "د دروازې کوربه ازاد شول"),
"proxy_usage": (
 "usage: agu proxy http://host:port",
 "کاربرد: agu proxy http://host:port",
 "использование: agu proxy http://host:port",
 "выкарыстанне: agu proxy http://host:port",
 "الاستخدام: agu proxy http://host:port",
 "사용법: agu proxy http://host:port",
 "uso: agu proxy http://host:port",
 "用法：agu proxy http://host:port",
 "کارونه: agu proxy http://host:port"),
"proxy_restart": (
 "Restart Antigravity. Only a build patched with --proxy reads AG_LS_PROXY.",
 "Antigravity را دوباره اجرا کنید. فقط نسخه وصله‌شده با --proxy متغیر AG_LS_PROXY را می‌خواند.",
 "Перезапустите Antigravity. AG_LS_PROXY читает только сборка, пропатченная с --proxy.",
 "Перазапусціце Antigravity. AG_LS_PROXY чытае толькі зборка, прапатчаная з --proxy.",
 "أعد تشغيل Antigravity. المتغير AG_LS_PROXY يقرأه فقط بناء معدّل بـ --proxy.",
 "Antigravity를 재실행하세요. AG_LS_PROXY는 --proxy로 패치된 빌드만 읽습니다.",
 "Reinicia Antigravity. Solo una compilación con --proxy lee AG_LS_PROXY.",
 "重启 Antigravity。只有以 --proxy 打补丁的构建会读取 AG_LS_PROXY。",
 "Antigravity بیا چل کړئ. AG_LS_PROXY یوازې له --proxy سره پیچ شوی جوړښت لولي."),
"no_app": (
 "no Antigravity app found",
 "اپ Antigravity یافت نشد",
 "приложение Antigravity не найдено",
 "праграма Antigravity не знойдзена",
 "لم يُعثر على تطبيق Antigravity",
 "Antigravity 앱을 찾지 못함",
 "no se encontró la aplicación Antigravity",
 "未找到 Antigravity 应用",
 "د Antigravity اپ ونه موندل شو"),
"no_asar": (
 "app.asar not found",
 "app.asar یافت نشد",
 "app.asar не найден",
 "app.asar не знойдзены",
 "لم يُعثر على app.asar",
 "app.asar를 찾지 못함",
 "app.asar no encontrado",
 "未找到 app.asar",
 "app.asar ونه موندل شو"),
"no_upd": (
 "no staged update found",
 "آپدیت آماده‌شده‌ای یافت نشد",
 "подготовленное обновление не найдено",
 "падгатаванае абнаўленне не знойдзена",
 "لم يُعثر على تحديث جاهز",
 "준비된 업데이트를 찾지 못함",
 "no se encontró una actualización preparada",
 "未找到已暂存的更新",
 "چمتو شوی تازه‌والی ونه موندل شو"),
"upd_dry": (
 "(dry run) re-run with --apply",
 "(اجرای آزمایشی) با --apply دوباره اجرا کنید",
 "(пробный прогон) перезапустите с --apply",
 "(прабежны запуск) перазапусціце з --apply",
 "(تجربة) أعد التشغيل مع ‎--apply",
 "(시험 실행) --apply로 다시 실행",
 "(simulación) reejecuta con --apply",
 "（试运行）加 --apply 重新执行",
 "(ازموینه) له --apply سره بیا چل کړئ"),
"upd_rerun": (
 "Re-run `agu patch` afterwards (the update restores Google's original).",
 "پس از آن `agu patch` را دوباره اجرا کنید (آپدیت نسخه اصلی گوگل را برمی‌گرداند).",
 "Затем снова выполните `agu patch` (обновление возвращает оригинал Google).",
 "Затым зноў выканайце `agu patch` (абнаўленне вяртае арыгінал Google).",
 "ثم أعد `agu patch` (التحديث يعيد نسخة Google الأصلية).",
 "그 후 `agu patch`를 다시 실행하세요 (업데이트가 Google 원본을 복원합니다).",
 "Luego reejecuta `agu patch` (la actualización restaura el original de Google).",
 "随后重新执行 `agu patch`（更新会恢复 Google 原始版本）。",
 "بیا `agu patch` بیا چل کړئ (تازه‌والی د Google اصلي نسخه بېرته راولي)."),
"lang_set": (
 "language set to {l} ({n})",
 "زبان روی {l} ({n}) تنظیم شد",
 "язык: {l} ({n})",
 "мова: {l} ({n})",
 "اللغة: {l} ({n})",
 "언어: {l} ({n})",
 "idioma: {l} ({n})",
 "语言：{l} ({n})",
 "ژبه: {l} ({n})"),
"lang_now": (
 "current language: {l} ({n})",
 "زبان فعلی: {l} ({n})",
 "текущий язык: {l} ({n})",
 "бягучая мова: {l} ({n})",
 "اللغة الحالية: {l} ({n})",
 "현재 언어: {l} ({n})",
 "idioma actual: {l} ({n})",
 "当前语言：{l} ({n})",
 "اوسنۍ ژبه: {l} ({n})"),
"h_ui": (
 "open the local web dashboard in your browser",
 "باز کردن داشبورد وب محلی در مرورگر",
 "открыть локальную веб-панель в браузере",
 "адкрыць лакальную вэб-панэль у браўзеры",
 "فتح لوحة التحكم المحلية في المتصفح",
 "브라우저에서 로컬 웹 대시보드 열기",
 "abrir el panel web local en tu navegador",
 "在浏览器中打开本地 Web 仪表板",
 "په براوزر کې محلي ویب ډشبورډ خلاصول"),
"menu_title": (
 "Interactive Control Center",
 "مرکز کنترل تعاملی",
 "Интерактивный центр управления",
 "Інтэрактыўны цэнтр кіравання",
 "مركز التحكم التفاعلي",
 "대화형 제어 센터",
 "Centro de control interactivo",
 "交互式控制中心",
 "متقابل کنټرول مرکز"),
"menu_prompt": (
 "Choose an action [1-9, r=refresh, q=quit]: ",
 "یک گزینه انتخاب کنید [1-9، r=تازه‌سازی، q=خروج]: ",
 "Выберите действие [1-9, r=обновить, q=выход]: ",
 "Выберыце дзеянне [1-9, r=абнавіць, q=выхад]: ",
 "اختر إجراءً [1-9، r=تحديث، q=خروج]: ",
 "작업을 선택하세요 [1-9, r=새로고침, q=종료]: ",
 "Elige una acción [1-9, r=actualizar, q=salir]: ",
 "请选择操作 [1-9, r=刷新, q=退出]: ",
 "یو عمل وټاکئ [1-9، r=تازه کول، q=وتل]: "),
"menu_press_enter": (
 "Press Enter to return to the menu...",
 "برای بازگشت به منو Enter را بزنید...",
 "Нажмите Enter, чтобы вернуться в меню...",
 "Націсніце Enter, каб вярнуцца ў меню...",
 "اضغط Enter للعودة إلى القائمة...",
 "메뉴로 돌아가려면 Enter를 누르세요...",
 "Pulsa Enter para volver al menú...",
 "按 Enter 返回菜单...",
 "منو ته د بېرته تګ لپاره Enter کېکاږئ..."),
"web_title": (
 "Antigravity Region Unlock | Control Center",
 "مرکز کنترل Antigravity Unlock",
 "Центр управления Antigravity Unlock",
 "Цэнтр кіравання Antigravity Unlock",
 "مركز تحكم Antigravity Unlock",
 "Antigravity Unlock 제어 센터",
 "Centro de control Antigravity Unlock",
 "Antigravity Unlock 控制中心",
 "Antigravity Unlock کنټرول مرکز"),
"web_sub": (
 "localhost dashboard, stdlib only",
 "داشبورد محلی، فقط کتابخانه استاندارد",
 "локальная панель, только стандартная библиотека",
 "лакальная панэль, толькі стандартная бібліятэка",
 "لوحة محلية، المكتبة القياسية فقط",
 "로컬 대시보드, 표준 라이브러리만",
 "panel local, solo biblioteca estándar",
 "本地仪表板，仅用标准库",
 "ځایي ډشبورډ، یوازې معیاري کتابتون"),
"web_refresh": (
 "Refresh",
 "تازه‌سازی",
 "Обновить",
 "Абнавіць",
 "تحديث",
 "새로고침",
 "Actualizar",
 "刷新",
 "تازه کول"),
"web_actions": ("Actions", "کنش‌ها", "Действия", "Дзеянні", "الإجراءات", "작업", "Acciones", "操作", "کړنې"),
"web_auto": ("Auto Unlock", "آنلاک خودکار", "Авто-разблокировка", "Аўта-разблакіроўка", "فتح تلقائي", "자동 잠금 해제", "Desbloqueo automático", "自动解锁", "اتومات آنلاک"),
"web_patch_l1": ("Patch L1", "وصله L1", "Патч L1", "Патч L1", "تعديل L1", "L1 패치", "Parche L1", "补丁 L1", "L1 پیچ"),
"web_restore_l1": ("Restore L1", "بازگردانی L1", "Откат L1", "Адкат L1", "تراجع L1", "L1 복원", "Restaurar L1", "还原 L1", "L1 بېرته راوستل"),
"web_doctor": ("Run Doctor", "اجرای دکتر", "Запустить доктор", "Запусціць доктар", "تشغيل الطبيب", "진단 실행", "Ejecutar diagnóstico", "运行诊断", "ډاکټر چلول"),
"web_localize": ("Localize UI", "بومی‌سازی رابط", "Локализовать интерфейс", "Лакалізаваць інтэрфейс", "تعريب الواجهة", "UI 현지화", "Localizar interfaz", "本地化界面", "مخ سیمه‌ای کول"),
"web_unlocalize": ("Unlocalize UI", "بازگردانی رابط", "Делокализовать интерфейс", "Дэлакалізаваць інтэрфейс", "إلغاء تعريب الواجهة", "UI 현지화 해제", "Deslocalizar interfaz", "还原界面", "مخ سیمه‌ای نه کول"),
"web_verify": ("Verify Logs", "بررسی لاگ‌ها", "Проверить логи", "Праверыць лагі", "تحقق من السجلات", "로그 검증", "Verificar registros", "验证日志", "لاګونه تصدیق کول"),
"web_save_proxy": ("Save and Test Proxy", "ذخیره و آزمایش پراکسی", "Сохранить и проверить прокси", "Захаваць і праверыць проксі", "حفظ واختبار الوسيط", "저장 후 프록시 테스트", "Guardar y probar proxy", "保存并测试代理", "پراکسي ساتل او ازمویل"),
"web_probe_title": ("Gate Host Probe (L2)", "پروب هاست دروازه (L2)", "Проба хостов шлюза (L2)", "Проба хостаў шлюза (L2)", "فحص مضيفات البوابة (L2)", "게이트 호스트 프로브 (L2)", "Sonda de hosts de la puerta (L2)", "关卡主机探测（L2）", "د دروازې کوربه پلټنه (L2)"),
"web_host": ("Host", "هاست", "Хост", "Хост", "المضيف", "호스트", "Host", "主机", "کوربه"),
"web_ip": ("Best IP", "بهترین IP", "Лучший IP", "Найлепшы IP", "أفضل IP", "최적 IP", "Mejor IP", "最佳 IP", "غوره IP"),
"web_latency": ("Latency", "تأخیر", "Задержка", "Затрымка", "الكمون", "지연", "Latencia", "延迟", "ځنډ"),
"web_source": ("Source", "منبع", "Источник", "Крыніца", "المصدر", "출처", "Fuente", "来源", "سرچینه"),
"web_console": ("Output Console", "کنسول خروجی", "Консоль вывода", "Кансоль вываду", "وحدة الخرج", "출력 콘솔", "Consola de salida", "输出控制台", "د وتلو کنسول"),
"web_ready": ("Ready.", "آماده.", "Готово.", "Гатова.", "جاهز.", "준비됨.", "Listo.", "就绪。", "چمتو."),
"web_l1_card": ("L1 Binary", "باینری L1", "Бинарник L1", "Бінарнік L1", "ملف L1", "L1 바이너리", "Binario L1", "L1 二进制", "L1 باینري"),
"web_l2_card": ("L2 Proxy", "پراکسی L2", "Прокси L2", "Проксі L2", "وسيط L2", "L2 프록시", "Proxy L2", "L2 代理", "L2 پراکسي"),
"web_loc_card": ("UI Localization", "بومی‌سازی رابط", "Локализация интерфейса", "Лакалізацыя інтэрфейсу", "تعريب الواجهة", "UI 현지화", "Localización de interfaz", "界面本地化", "د مخ سیمه‌ای کول"),
"web_verdict_card": ("Log Verdict", "حکم لاگ", "Вердикт лога", "Вердыкт лога", "حكم السجل", "로그 판정", "Veredicto del registro", "日志结论", "د لاګ حکم"),
"web_not_set": ("not set", "تنظیم نشده", "не задан", "не зададзены", "غير مضبوط", "설정 안 됨", "sin definir", "未设置", "نه دی ټاکل شوی"),
"web_missing": ("missing", "ناموجود", "отсутствует", "адсутнічае", "مفقود", "없음", "faltante", "缺失", "نسته"),
"web_app_running": ("app running", "برنامه در حال اجراست", "приложение запущено", "праграма запушчана", "التطبيق قيد التشغيل", "앱 실행 중", "aplicación en ejecución", "应用运行中", "اپ روان دی"),
"web_app_stopped": ("app stopped", "برنامه متوقف است", "приложение остановлено", "праграма спынена", "التطبيق متوقف", "앱 중지됨", "aplicación detenida", "应用已停止", "اپ بند دی"),
"web_no_binary": ("no binary", "بدون باینری", "нет бинарника", "няма бінарніка", "لا ملف", "바이너리 없음", "sin binario", "无二进制", "باینري نشته"),
"web_running_action": ("Running", "در حال اجرا", "Выполняется", "Выконваецца", "قيد التنفيذ", "실행 중", "Ejecutando", "执行中", "روان دی"),
"web_testing_proxy": ("Testing proxy TLS handshake", "آزمایش دست‌دهی TLS پراکسی", "Проверка TLS-рукопожатия прокси", "Праверка TLS-рукаціскання проксі", "اختبار مصافحة TLS للوسيط", "프록시 TLS 핸드셰이크 테스트", "Probando el apretón TLS del proxy", "正在测试代理 TLS 握手", "د پراکسي TLS لاس‌ورکړه ازمویل"),
"web_probing": ("Probing gate hosts...", "در حال پروب هاست‌های دروازه...", "Проба хостов шлюза...", "Проба хостаў шлюза...", "جارٍ فحص مضيفات البوابة...", "게이트 호스트 프로브 중...", "Sondeando hosts de la puerta...", "正在探测关卡主机...", "د دروازې کوربه پلټل کېږي..."),
"web_blocked": ("blocked", "مسدود", "заблокировано", "заблакавана", "محظور", "차단됨", "bloqueado", "已封锁", "بند شوی"),
"web_unknown": ("unknown", "نامعلوم", "неизвестно", "невядома", "غير معروف", "알 수 없음", "desconocido", "未知", "نامعلوم"),
"web_injected": ("injected", "تزریق‌شده", "внедрено", "уведзена", "محقون", "주입됨", "inyectado", "已注入", "ټینګ شوی"),
"web_original": ("original", "اصل", "оригинал", "арыгінал", "أصلي", "원본", "original", "原始", "اصلي"),
"web_unreachable": ("unreachable", "دسترسی‌ناپذیر", "недостижим", "недасяжны", "غير قابل للوصول", "도달 불가", "inalcanzable", "不可达", "نه رسېدونکی"),
"v_no_log": (
 "no Antigravity log found - launch the app first",
 "لاگ Antigravity یافت نشد - اول برنامه را اجرا کنید",
 "лог Antigravity не найден - сначала запустите приложение",
 "лог Antigravity не знойдзены - спачатку запусціце праграму",
 "لم يُعثر على سجل Antigravity - شغّل التطبيق أولًا",
 "Antigravity 로그를 찾지 못함 - 먼저 앱을 실행하세요",
 "no se encontró el registro de Antigravity - abre la aplicación primero",
 "未找到 Antigravity 日志，请先启动应用",
 "د Antigravity لاګ ونه موندل شو - لومړی اپ چل کړئ"),
"v_blocked": (
 "'User location is not supported' present - needs a permitted-region exit",
 "پیام 'User location is not supported' موجود است - نیازمند خروجی منطقه مجاز",
 "'User location is not supported' присутствует - нужен выход разрешённого региона",
 "'User location is not supported' прысутнічае - патрэбны выхад дазволенага рэгіёна",
 "'User location is not supported' موجود - يحتاج مخرجًا في منطقة مسموحة",
 "'User location is not supported' 발견 - 허용 지역 출구가 필요합니다",
 "aparece 'User location is not supported' - hace falta una salida de región permitida",
 "出现 'User location is not supported' - 需要许可区域出口",
 "'User location is not supported' شته - اجازه‌لرونکې سیمې ته وتل غواړي"),
"v_ok": (
 "model answered (streamGenerateContent/ResponseID) - unlocked",
 "مدل پاسخ داد (streamGenerateContent/ResponseID) - قفل باز است",
 "модель ответила (streamGenerateContent/ResponseID) - разблокировано",
 "мадэль адказала (streamGenerateContent/ResponseID) - разблакавана",
 "أجاب النموذج (streamGenerateContent/ResponseID) - مفتوح",
 "모델이 응답함 (streamGenerateContent/ResponseID) - 잠금 해제",
 "el modelo respondió (streamGenerateContent/ResponseID) - desbloqueado",
 "模型已应答（streamGenerateContent/ResponseID）- 已解锁",
 "ماډل ځواب ورکړ (streamGenerateContent/ResponseID) - خلاص شو"),
"v_auth": (
 "local auth gate still firing - run `agu patch`",
 "دروازه احراز محلی هنوز فعال است - `agu patch` را اجرا کنید",
 "локальный шлюз авторизации всё ещё срабатывает - выполните `agu patch`",
 "лакальны шлюз аўтарызацыі ўсё яшчэ спрацоўвае - выканайце `agu patch`",
 "بوابة المصادقة المحلية ما زالت تعمل - نفّذ `agu patch`",
 "로컬 인증 게이트가 여전히 작동 - `agu patch` 실행",
 "la puerta de autenticación local sigue activa - ejecuta `agu patch`",
 "本地认证关卡仍在触发 - 运行 `agu patch`",
 "د محلي تصدیق دروازه لا هم فعاله - `agu patch` چل کړئ"),
"v_net": (
 "network error on cloudcode-pa - proxy path not reaching Google end-to-end",
 "خطای شبکه روی cloudcode-pa - مسیر پراکسی به گوگل نمی‌رسد",
 "сетевая ошибка на cloudcode-pa - прокси не доходит до Google",
 "сеткавая памылка на cloudcode-pa - проксі не даходзіць да Google",
 "خطأ شبكة على cloudcode-pa - مسار الوسيط لا يصل إلى Google",
 "cloudcode-pa 네트워크 오류 - 프록시 경로가 Google까지 닿지 않음",
 "error de red en cloudcode-pa - la ruta del proxy no llega a Google",
 "cloudcode-pa 网络错误 - 代理路径未端到端到达 Google",
 "پر cloudcode-pa شبکه‌ای تېروتنه - د پراکسي لاره Google ته نه رسېږي"),
"v_none": (
 "no decisive verdict yet - send one message in the Antigravity chat, then re-run",
 "هنوز حکم قطعی نیست - یک پیام در چت Antigravity بفرستید و دوباره اجرا کنید",
 "решающего вердикта пока нет - отправьте сообщение в чат Antigravity и повторите",
 "вырашальнага вердыкту пакуль няма - дашліце паведамленне ў чат Antigravity і паўтарыце",
 "لا حكم قاطع بعد - أرسل رسالة في محادثة Antigravity ثم أعد التشغيل",
 "아직 확정 판정 없음 - Antigravity 채팅에서 메시지 하나를 보낸 뒤 다시 실행",
 "aún no hay veredicto decisivo - envía un mensaje en el chat de Antigravity y reejecuta",
 "尚无确定结论 - 在 Antigravity 对话中发送一条消息后重新运行",
 "تر اوسه قطعي حکم نشته - په Antigravity چټ کې یو پیغام ولېږئ بیا چل کړئ"),
"web_safe_update": ("Safe Update and Repatch", "بروزرسانی ایمن و وصله دوباره", "Безопасное обновление и повторный патч", "Бяспечнае абнаўленне і паўторны патч", "تحديث آمن وإعادة تعديل", "안전 업데이트 후 재패치", "Actualización segura y re-parche", "安全更新并重新打补丁", "خوندي تازه‌والی او بیا پیچ"),
"web_watcher": ("Auto-Repatch Watcher", "ناظر وصله خودکار", "Наблюдатель авто-патча", "Назіральнік аўта-патча", "مراقب التعديل التلقائي", "자동 재패치 감시자", "Vigilante de re-parche automático", "自动重打补丁守护", "اتومات بیا پیچ څارونکی"),
"web_save_current": ("Save Current", "ذخیره وضعیت فعلی", "Сохранить текущее", "Захаваць бягучае", "حفظ الحالي", "현재 저장", "Guardar actual", "保存当前", "اوسنی وساتل"),
"web_profile_placeholder": ("profile name (e.g. main)", "نام پروفایل (مثلاً main)", "имя профиля (например main)", "імя профілю (напрыклад main)", "اسم الملف (مثل main)", "프로필 이름 (예: main)", "nombre del perfil (ej. main)", "配置文件名称（例如 main）", "د پروفایل نوم (لکه main)"),
"web_active": ("Active", "فعال", "Активен", "Актыўны", "نشط", "활성", "Activo", "已启用", "فعال"),
"web_relogin": ("Re-login", "ورود دوباره", "Повторный вход", "Паўторны ўваход", "إعادة تسجيل الدخول", "다시 로그인", "Volver a iniciar sesión", "重新登录", "بیا ننوتل"),
"web_unsaved": ("Current (unsaved)", "فعلی (ذخیره‌نشده)", "Текущий (не сохранён)", "Бягучы (не захаваны)", "الحالي (غير محفوظ)", "현재 (저장 안 됨)", "Actual (sin guardar)", "当前（未保存）", "اوسنی (نه ساتل شوی)"),
"web_token_expired": ("OAuth token expired or revoked, re-login required", "توکن OAuth منقضی یا باطل شده، ورود دوباره لازم است", "Токен OAuth истёк или отозван, нужен повторный вход", "Токен OAuth скончыўся або адкліканы, патрэбны паўторны ўваход", "انتهت صلاحية رمز OAuth أو أُلغي، يلزم إعادة الدخول", "OAuth 토큰이 만료되었거나 취소됨, 다시 로그인 필요", "El token de OAuth expiró o fue revocado, hace falta volver a iniciar sesión", "OAuth 令牌已过期或被撤销，需要重新登录", "OAuth ټوکن پای ته رسېدلی یا لغوه شوی، بیا ننوتل غواړي"),
"web_switch": ("Switch", "تغییر", "Переключить", "Пераключыць", "تبديل", "전환", "Cambiar", "切换", "بدلول"),
"web_next_reset": ("Next reset:", "بازنشانی بعدی:", "Следующий сброс:", "Наступны скід:", "إعادة الضبط التالية:", "다음 초기화:", "Próximo reinicio:", "下次重置：", "بل بیا تنظیم:"),
"web_no_accounts": ("No accounts found.", "حسابی یافت نشد.", "Аккаунты не найдены.", "Акаўнты не знойдзены.", "لم يُعثر على حسابات.", "계정을 찾지 못함.", "No se encontraron cuentas.", "未找到账户。", "حسابونه ونه موندل شول."),
"web_limited": ("Limited", "محدود", "Ограничено", "Абмежавана", "محدود", "제한됨", "Limitado", "受限", "محدود"),
"web_verifyineligible": ("Verify / Ineligible", "تأیید / واجد شرایط نبودن", "Проверка / Не соответствует", "Праверка / Не адпавядае", "تحقق / غير مؤهل", "확인 / 자격 없음", "Verificar / No elegible", "验证 / 不符合资格", "تصدیق / نه وړ"),
"web_region": ("Region Blocked", "منطقه مسدود", "Регион заблокирован", "Рэгіён заблакаваны", "المنطقة محظورة", "지역 차단", "Región bloqueada", "区域封锁", "سیمه بند"),
"web_neterr": ("Network Error", "خطای شبکه", "Сетевая ошибка", "Сеткавая памылка", "خطأ شبكة", "네트워크 오류", "Error de red", "网络错误", "شبکه‌ای تېروتنه"),
"v_token_expired": (
 "OAuth token expired or revoked, re-login required",
 "توکن OAuth منقضی یا باطل شده، ورود دوباره لازم است",
 "Токен OAuth истёк или отозван, нужен повторный вход",
 "Токен OAuth скончыўся або адкліканы, патрэбны паўторны ўваход",
 "انتهت صلاحية رمز OAuth أو أُلغي، يلزم إعادة الدخول",
 "OAuth 토큰 만료 또는 취소됨, 다시 로그인 필요",
 "El token de OAuth expiró o fue revocado, hace falta volver a iniciar sesión",
 "OAuth 令牌已过期或被撤销，需要重新登录",
 "OAuth ټوکن پای ته رسېدلی یا لغوه شوی، بیا ننوتل غواړي"),
"m_accounts": ("Accounts", "حساب‌ها", "Аккаунты", "Акаўнты", "الحسابات", "계정", "Cuentas", "账户", "حسابونه"),
"web_loading_accounts": ("Loading accounts...", "در حال بارگذاری حساب‌ها...", "Загрузка аккаунтов...", "Загрузка акаўнтаў...", "جارٍ تحميل الحسابات...", "계정 불러오는 중...", "Cargando cuentas...", "正在加载账户...", "حسابونه بارېږي..."),
"web_signout": ("Sign Out (New Account)", "خروج (حساب جدید)", "Выйти (новый аккаунт)", "Выйсці (новы акаўнт)", "تسجيل الخروج (حساب جديد)", "로그아웃 (새 계정)", "Cerrar sesión (cuenta nueva)", "退出（新账户）", "وتل (نوی حساب)"),
"web_scope_both": ("Both (IDE + CLI)", "هر دو (IDE + CLI)", "Оба (IDE + CLI)", "Абодва (IDE + CLI)", "كلاهما (IDE + CLI)", "둘 다 (IDE + CLI)", "Ambos (IDE + CLI)", "两者（IDE + CLI）", "دواړه (IDE + CLI)"),
"web_delete": ("Delete", "حذف", "Удалить", "Выдаліць", "حذف", "삭제", "Eliminar", "删除", "ړنګول"),
"web_serving": (
 "Web dashboard running at {url}  (Ctrl+C to stop)",
 "داشبورد وب در آدرس {url} در حال اجراست (برای توقف Ctrl+C)",
 "Веб-панель запущена по адресу {url} (Ctrl+C для остановки)",
 "Вэб-панэль працуе на {url} (Ctrl+C для спынення)",
 "لوحة الويب تعمل على {url} (اضغط Ctrl+C للإيقاف)",
 "웹 대시보드가 {url}에서 실행 중입니다 (중지: Ctrl+C)",
 "Panel web activo en {url} (Ctrl+C para detener)",
 "Web 仪表板正在 {url} 运行（按 Ctrl+C 停止）",
 "ویب ډشبورډ په {url} کې روان دی (د درولو لپاره Ctrl+C)"),
"h_ide": (
 "patch or restore Antigravity IDE main.js",
 "وصله یا بازگرداندن main.js در Antigravity IDE",
 "пропатчить или откатить main.js в Antigravity IDE",
 "прапатчыць або адкаціць main.js у Antigravity IDE",
 "تعديل أو استعادة main.js في Antigravity IDE",
 "Antigravity IDE main.js 패치 또는 복원",
 "parchear o restaurar main.js de Antigravity IDE",
 "修补或还原 Antigravity IDE 的 main.js",
 "د Antigravity IDE د main.js پیچ یا بېرته راوستل"),
"h_vscode": (
 "patch or restore the Antigravity VS Code extension",
 "وصله یا بازگرداندن افزونه Antigravity در VS Code",
 "пропатчить или откатить расширение Antigravity для VS Code",
 "прапатчыць або адкаціць пашырэнне Antigravity для VS Code",
 "تعديل أو استعادة إضافة Antigravity في VS Code",
 "Antigravity VS Code 확장 패치 또는 복원",
 "parchear o restaurar la extensión de VS Code",
 "修补或还原 Antigravity VS Code 扩展",
 "د VS Code Antigravity شاتړ پیچ یا بېرته راوستل"),
"h_accounts": (
 "manage multi-account profiles (save/switch/list/rm)",
 "مدیریت پروفایل‌های چنداکانته (ذخیره/تعویض/فهرست/حذف)",
 "управление профилями аккаунтов (save/switch/list/rm)",
 "кіраванне профілямі акаўнтаў (save/switch/list/rm)",
 "إدارة ملفات الحسابات المتعددة (حفظ/تبديل/عرض/حذف)",
 "다중 계정 프로필 관리 (저장/전환/목록/삭제)",
 "gestionar perfiles multicuenta (guardar/cambiar/listar/borrar)",
 "管理多账号配置文件（保存/切换/列表/删除）",
 "د څو حسابونو پروفایلونه اداره کول"),
"h_quota": (
 "show live 5h/weekly model quota across accounts",
 "نمایش سهمیه زنده ۵ ساعته و هفتگی مدل‌ها",
 "показать текущие 5ч/недельные квоты моделей",
 "паказаць бягучыя 5г/тыднёвыя квоты мадэляў",
 "عرض حصة النماذج الحية (5 ساعات/أسبوعية)",
 "계정별 실시간 5시간/주간 모델 할당량 표시",
 "mostrar cuota en vivo (5h/semanal) por cuenta",
 "显示各账号实时 5 小时/每周模型配额",
 "د ماډلونو ژوندۍ 5h/اونیزه ونډه ښودل"),
"h_serve_proxy": (
 "run the local SmartDNS CONNECT relay for AG_LS_PROXY",
 "اجرای رله محلی SmartDNS CONNECT برای AG_LS_PROXY",
 "запустить локальный SmartDNS CONNECT релей для AG_LS_PROXY",
 "запусціць лакальны SmartDNS CONNECT рэлэй для AG_LS_PROXY",
 "تشغيل مرحل SmartDNS CONNECT المحلي لـ AG_LS_PROXY",
 "AG_LS_PROXY용 로컬 SmartDNS CONNECT 릴레이 실행",
 "ejecutar el relé local SmartDNS CONNECT para AG_LS_PROXY",
 "运行用于 AG_LS_PROXY 的本地 SmartDNS CONNECT 中继",
 "د AG_LS_PROXY لپاره سیمه‌ییز SmartDNS CONNECT ریلې چلول"),
"h_clean_env": (
 "remove stale HTTPS_PROXY/HTTP_PROXY env vars",
 "پاک‌سازی متغیرهای قدیمی HTTPS_PROXY/HTTP_PROXY",
 "удалить устаревшие переменные HTTPS_PROXY/HTTP_PROXY",
 "выдаліць састарэлыя зменныя HTTPS_PROXY/HTTP_PROXY",
 "إزالة متغيرات HTTPS_PROXY/HTTP_PROXY القديمة",
 "오래된 HTTPS_PROXY/HTTP_PROXY 환경 변수 제거",
 "eliminar variables obsoletas HTTPS_PROXY/HTTP_PROXY",
 "清理过时的 HTTPS_PROXY/HTTP_PROXY 环境变量",
 "زاړه HTTPS_PROXY/HTTP_PROXY متغیرونه پاکول"),
"m_ide": (
 "Patch Antigravity IDE (main.js)",
 "وصله Antigravity IDE (main.js)",
 "Патч Antigravity IDE (main.js)",
 "Патч Antigravity IDE (main.js)",
 "تعديل Antigravity IDE (main.js)",
 "Antigravity IDE 패치 (main.js)",
 "Parchear Antigravity IDE (main.js)",
 "修补 Antigravity IDE (main.js)",
 "د Antigravity IDE پیچ (main.js)"),
"m_vscode": (
 "Patch VS Code extension",
 "وصله افزونه VS Code",
 "Патч расширения VS Code",
 "Патч пашырэння VS Code",
 "تعديل إضافة VS Code",
 "VS Code 확장 패치",
 "Parchear extensión VS Code",
 "修补 VS Code 扩展",
 "د VS Code شاتړ پیچ"),
"m_quota": (
 "Live model quotas & accounts",
 "سهمیه زنده مدل‌ها و اکانت‌ها",
 "Квоты моделей и аккаунты",
 "Квоты мадэляў і акаўнты",
 "الحصص الحية والحسابات",
 "실시간 모델 할당량 및 계정",
 "Cuotas en vivo y cuentas",
 "实时模型配额与账号",
 "ژوندۍ ونډې او حسابونه"),
"m_clean_env": (
 "Clean stale proxy env vars",
 "پاک‌سازی متغیرهای قدیمی پراکسی",
 "Очистить устаревшие прокси-переменные",
 "Ачысціць састарэлыя проксі-зменныя",
 "تنظيف متغيرات الوسيط القديمة",
 "오래된 프록시 환경 변수 정리",
 "Limpiar variables de proxy antiguas",
 "清理过时代理环境变量",
 "زاړه پراکسي متغیرونه پاکول"),
"m_login": (
 "login with Google (add account)",
 "ورود با گوگل (افزودن اکانت)",
 "войти через Google (добавить аккаунт)",
 "увайсці праз Google (дадаць акаўнт)",
 "تسجيل الدخول عبر Google (إضافة حساب)",
 "Google 로그인 (계정 추가)",
 "iniciar sesión con Google (añadir cuenta)",
 "通过 Google 登录（添加账号）",
 "د Google له لارې ننوتل (حساب زیاتول)"),
"web_login_google": (
 "+ Login with Google",
 "+ ورود با گوگل",
 "+ Войти через Google",
 "+ Увайсці праз Google",
 "+ تسجيل الدخول عبر Google",
 "+ Google 로그인",
 "+ Iniciar sesión con Google",
 "+ Google 登录",
 "+ د Google سره ننوتل"),
"web_login_waiting": (
 "Waiting for Google sign-in in browser...",
 "در انتظار تکمیل ورود در مرورگر...",
 "Ожидание входа через Google в браузере...",
 "Чаканне ўваходу праз Google у браўзеры...",
 "في انتظار تسجيل الدخول عبر Google في المتصفح...",
 "브라우저에서 Google 로그인 대기 중...",
 "Esperando inicio de sesión de Google en el navegador...",
 "正在等待浏览器中的 Google 登录...",
 "په براوزر کې د Google ننوتلو ته انتظار..."),
"web_login_done": (
 "Account added successfully",
 "اکانت با موفقیت اضافه شد",
 "Аккаунт успешно добавлен",
 "Акаўнт паспяхова дададзены",
 "تمت إضافة الحساب بنجاح",
 "계정이 성공적으로 추가되었습니다",
 "Cuenta añadida correctamente",
 "账号添加成功",
 "حساب په بریالیتوب سره زیات شو"),
"web_rename": (
 "Rename",
 "تغییر نام",
 "Переименовать",
 "Перайменаваць",
 "إعادة تسمية",
 "이름 바꾸기",
 "Renombrar",
 "重命名",
 "نوم بدلول"),
"web_quota_5h": (
 "5h",
 "۵ ساعته",
 "5ч",
 "5г",
 "5 ساعات",
 "5시간",
 "5h",
 "5小时",
 "۵ ساعته"),
"web_quota_wk": (
 "Weekly",
 "هفتگی",
 "Неделя",
 "Тыдзень",
 "أسبوعي",
 "주간",
 "Semanal",
 "每周",
 "اونیز"),
}
# fmt: on

KEYS = tuple(CAT)
EN = {k: v[0] for k, v in CAT.items()}
TR = {lang: {k: CAT[k][i] for k in CAT} for i, lang in enumerate(LANGS)}


def _env(k: str) -> str:
    return os.environ.get(k, "").strip()


def resolve(pref: str | None = None) -> str:
    for cand in (pref, _env("AGU_LANG"), _env("AGU_LANG_PREF")):
        if cand in TR:
            return cand
    try:
        with open(os.path.expanduser("~/.agu_lang"), encoding="utf-8") as f:
            v = f.read().strip()
        if v in TR:
            return v
    except OSError:
        pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = _env(var).lower()
        for lang in LANGS:
            if lang != "en" and (v.startswith(lang + "_") or v == lang):
                return lang
    return "en"


def save(lang: str) -> str:
    assert lang in TR, lang
    p = os.path.expanduser("~/.agu_lang")
    try:
        with open(p, "w", encoding="utf-8") as f:
            f.write(lang + "\n")
    except OSError:
        return "could not save ~/.agu_lang"
    return f"saved {p}"


def tr(key: str, lang: str = "en", **kw) -> str:
    s = TR.get(lang, EN).get(key, EN.get(key, key))
    return s.format(**kw) if kw else s


def is_rtl(lang: str) -> bool:
    return lang in RTL


# ---------- terminal styling (delegated to agu.ui) ----------

try:
    from . import ui as _ui
except ImportError:
    import ui as _ui

color_on = _ui.color_on
ok = _ui.ok
bad = _ui.bad
warn = _ui.warn
info = _ui.info
dim = _ui.dim
bold = _ui.bold


def pad(s: str, n: int, lang: str) -> str:
    """Pad a label to visual width `n` (ANSI-aware); RTL pads on the left."""
    return _ui.pad(s, n, align="right" if is_rtl(lang) else "left")


if __name__ == "__main__":
    for k in KEYS:
        assert len(CAT[k]) == len(LANGS), k
        assert all(isinstance(x, str) and x for x in CAT[k]), k
    assert resolve("fa") == "fa"
    assert tr("no_ls", "en") == "no language_server found"
    assert tr("patched_ok", "fa", note="x", p="y") == "وصله شد: x  y"
    assert is_rtl("ar") and not is_rtl("zh")
    print("i18n.py self-check OK")