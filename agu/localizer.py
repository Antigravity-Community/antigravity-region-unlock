"""UI localization: inject a guarded DOM translator into the renderer.

Antigravity 2.0's UI is served remotely into a webview, so there is no static
HTML in app.asar to edit. The reliable hook is `dist/preload.js`, which runs in
every renderer frame. We prepend a self-contained translator (MutationObserver
that swaps visible text nodes via a dictionary) fenced by a marker so it is
applied once and removed cleanly.

Best-effort: survives relaunch, reverts from the pristine asar backup.
"""
from __future__ import annotations
import hashlib, os, json, plistlib, shutil, struct, subprocess, sys, tempfile
from .asar import Asar

MARK = b"/*[AGU_LOCALIZE]*/"
PRELOAD = "/dist/preload.js"


TERM = b"}catch(e){}})();\n"
_LEGACY_BUGGY_TERM = b"}}catch(e){}})();\n"


RTL_LANGS = frozenset({"fa", "ar", "ps"})
SUPPORTED_LANGS = ("fa", "ar", "ps", "ru", "be", "ko", "es", "zh")

_PATTERN_TPLS = {
    "fa": ("نمایش $1 مورد دیگر", "$1 دقیقه پیش", "$1 ساعت پیش", "$1 روز پیش", "$1 ماه", "$1 هفته", "$1 روز", "$1 ساعت", "$1 دقیقه", "$1 فایل تغییر کرد", "مدت انجام: $1", "طرح شما: $1", "اعتبار هوش مصنوعی موجود: $1", "بخشی از سقف هفتگی مصرف شده؛ بازنشانی کامل تا $1", "بخشی از سقف ۵ ساعته مصرف شده؛ بازنشانی کامل تا $1"),
    "ar": ("عرض $1 المزيد", "منذ $1 د", "منذ $1 س", "منذ $1 ي", "$1 ش", "$1 أ", "$1 ي", "$1 س", "$1 د", "تم تغيير $1 ملف", "استغرق $1", "خطتك: $1", "أرصدة الذكاء الاصطناعي المتاحة: $1", "استهلكت جزءاً من الحد الأسبوعي؛ يتجدد بالكامل خلال $1", "استهلكت جزءاً من حد 5 ساعات؛ يتجدد بالكامل خلال $1"),
    "ps": ("$1 نور ښودل", "$1 دقیقې مخکې", "$1 ساعته مخکې", "$1 ورځې مخکې", "$1 میاشت", "$1 اونۍ", "$1 ورځ", "$1 ساعت", "$1 دقیقه", "$1 فایلونه بدل شول", "موده: $1", "ستاسو پلان: $1", "شته AI کریډیټ: $1", "د اونیز حد یوه برخه کارول شوې؛ بشپړ تازه کېدل په $1 کې", "د ۵ ساعتونو حد یوه برخه کارول شوې؛ بشپړ تازه کېدل په $1 کې"),
    "ru": ("Показать ещё $1", "$1 мин. назад", "$1 ч. назад", "$1 дн. назад", "$1 мес.", "$1 нед.", "$1 д.", "$1 ч.", "$1 м.", "Изменено файлов: $1", "Время работы: $1", "Ваш план: $1", "Доступно ИИ-кредитов: $1", "Часть недельного лимита использована; обновление через $1", "Часть 5-часового лимита использована; обновление через $1"),
    "be": ("Паказаць яшчэ $1", "$1 хв. таму", "$1 гадз. таму", "$1 дз. таму", "$1 мес.", "$1 тыд.", "$1 дз.", "$1 гадз.", "$1 хв.", "Зменена файлаў: $1", "Час працы: $1", "Ваш план: $1", "Даступна ШІ-крэдытаў: $1", "Частка тыднёвага ліміту выкарыстана; абнаўленне праз $1", "Частка 5-гадзіннага ліміту выкарыстана; абнаўленне праз $1"),
    "ko": ("$1개 더 보기", "$1분 전", "$1시간 전", "$1일 전", "$1개월", "$1주", "$1일", "$1시간", "$1분", "$1개 파일 변경됨", "작업 시간: $1", "현재 요금제: $1", "사용 가능한 AI 크레딧: $1", "주간 한도의 일부를 사용했습니다. $1 후 초기화됩니다", "5시간 한도의 일부를 사용했습니다. $1 후 초기화됩니다"),
    "es": ("Mostrar $1 más", "hace $1 min", "hace $1 h", "hace $1 d", "$1 mes", "$1 sem", "$1 d", "$1 h", "$1 min", "$1 archivos modificados", "Duración: $1", "Tu plan: $1", "Créditos de IA disponibles: $1", "Has usado parte de tu límite semanal; se restablece en $1", "Has usado parte de tu límite de 5 horas; se restablece en $1"),
    "zh": ("显示另外 $1 项", "$1 分钟前", "$1 小时前", "$1 天前", "$1个月", "$1周", "$1天", "$1小时", "$1分钟", "$1 个文件已更改", "耗时: $1", "当前方案: $1", "可用 AI 额度: $1", "已使用部分每周限额，将在 $1 后完全刷新", "已使用部分 5 小时限额，将在 $1 后完全刷新"),
}


def _payload(dictionary: dict, lang: str = "fa") -> bytes:
    is_rtl = lang in RTL_LANGS
    (
        show_more_tpl, ago_m, ago_h, ago_d,
        short_mo, short_w, short_d, short_h, short_m,
        files_changed_tpl, worked_for_tpl,
        plan_tpl, credits_tpl, refresh_wk_tpl, refresh_5h_tpl,
    ) = _PATTERN_TPLS.get(lang, _PATTERN_TPLS["fa"])
    css = (
        ":root{--font-sans:'Vazirmatn','Vazirmatn UI',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif!important;}"
        "html[dir='rtl'] *:not(code):not(pre):not(kbd):not(samp):not(.monaco-editor):not([class*='font-mono']):not([class*='material-symbols']):not(.codicon):not([class*='lucide']):not(svg):not(path){"
        "font-family:'Vazirmatn','Vazirmatn UI',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif!important;}"
        "html[dir='rtl'] code,html[dir='rtl'] code *,html[dir='rtl'] pre,html[dir='rtl'] pre *,"
        "html[dir='rtl'] kbd,html[dir='rtl'] samp,html[dir='rtl'] .monaco-editor,html[dir='rtl'] .monaco-editor *,"
        "html[dir='rtl'] [class*='font-mono']{"
        "font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace!important;"
        "direction:ltr!important;text-align:left!important;unicode-bidi:isolate!important;}"
        "html[dir='rtl'] .truncate{unicode-bidi:plaintext!important;text-align:start!important;}"
        "html[dir='rtl'] p,html[dir='rtl'] h1,html[dir='rtl'] h2,html[dir='rtl'] h3{unicode-bidi:plaintext;text-align:start;}"
        "html[dir='rtl'] [role='dialog'] button[aria-label='بستن'],"
        "html[dir='rtl'] [role='dialog'] button[aria-label='إغلاق'],"
        "html[dir='rtl'] [role='dialog'] button[aria-label='تړل'],"
        "html[dir='rtl'] [role='dialog'] button[aria-label='Close']{right:auto!important;left:12px!important;}"
        "html[dir='rtl'] .tabular-nums{direction:ltr!important;unicode-bidi:isolate!important;}"
        "html[dir='rtl'] .border-r{border-right-width:0!important;border-left-width:1px!important;}"
        "html[dir='rtl'] .pl-4{padding-left:.5rem!important;padding-right:1rem!important;}"
        "html[dir='rtl'] .pl-5{padding-left:.5rem!important;padding-right:1.25rem!important;}"
        "html[dir='rtl'] .pl-6{padding-left:.5rem!important;padding-right:1.5rem!important;}"
        "html[dir='rtl'] .pl-7{padding-left:.5rem!important;padding-right:1.75rem!important;}"
        "html[dir='rtl'] .pl-8{padding-left:.5rem!important;padding-right:2rem!important;}"
        "html[dir='rtl'] aside,html[dir='rtl'] nav{padding-inline:8px!important;}"
    ) if is_rtl else ""
    rtl_fn = (
        "function applyRtl(){"
        "var de=document.documentElement;"
        "if(de){if(de.getAttribute('dir')!=='rtl')de.setAttribute('dir','rtl');"
        "if(de.getAttribute('lang')!==L)de.setAttribute('lang',L);}"
        "if(document.body&&document.body.dir!=='rtl')document.body.dir='rtl';"
        "var hd=document.head||de;"
        "if(hd&&!document.getElementById('agu-vazir-font')){"
        "var lk=document.createElement('link');lk.id='agu-vazir-font';lk.rel='stylesheet';lk.href=FURL;hd.appendChild(lk);}"
        "if(hd&&!document.getElementById('agu-rtl-style')){"
        "var st=document.createElement('style');st.id='agu-rtl-style';st.textContent=CSS;hd.appendChild(st);}}"
    ) if is_rtl else (
        "function applyRtl(){"
        "var de=document.documentElement;"
        "if(de&&de.getAttribute('lang')!==L)de.setAttribute('lang',L);}"
    )
    js = (
        "var D=" + json.dumps(dictionary, ensure_ascii=False) + ";"
        "var L=" + json.dumps(lang) + ";"
        + ("var CSS=" + json.dumps(css) + ";var FURL='https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700&display=swap';" if is_rtl else "")
        + "function tr(t){"
        "if(!t)return t;"
        "var k=t.trim();"
        "if(!k)return t;"
        "if(D[k])return D[k];"
        "if(k.slice(-1)==='.'&&D[k.slice(0,-1)])return D[k.slice(0,-1)]+'.';"
        "var m=k.match(/^Show\\s+(\\d+)\\s+More$/i);"
        "if(m)return " + json.dumps(show_more_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)\\s+files?\\s+changed$/i);"
        "if(m)return " + json.dumps(files_changed_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^Worked\\s+for\\s+(.+)$/i);"
        "if(m)return " + json.dumps(worked_for_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^Your\\s+plan:\\s*(.+)$/i);"
        "if(m)return " + json.dumps(plan_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^Available\\s+AI\\s+credits:\\s*(.+)$/i);"
        "if(m)return " + json.dumps(credits_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^You\\s+have\\s+used\\s+some\\s+of\\s+your\\s+weekly\\s+limit,\\s*it\\s+will\\s+fully\\s+refresh\\s+in\\s+(.+?)\\.?$/i);"
        "if(m)return " + json.dumps(refresh_wk_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^You\\s+have\\s+used\\s+some\\s+of\\s+your\\s+5-hour\\s+limit,\\s*it\\s+will\\s+fully\\s+refresh\\s+in\\s+(.+?)\\.?$/i);"
        "if(m)return " + json.dumps(refresh_5h_tpl, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)m\\s+ago$/i);"
        "if(m)return " + json.dumps(ago_m, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)h\\s+ago$/i);"
        "if(m)return " + json.dumps(ago_h, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)d\\s+ago$/i);"
        "if(m)return " + json.dumps(ago_d, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)mo$/i);"
        "if(m)return " + json.dumps(short_mo, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)w$/i);"
        "if(m)return " + json.dumps(short_w, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)d$/i);"
        "if(m)return " + json.dumps(short_d, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)h$/i);"
        "if(m)return " + json.dumps(short_h, ensure_ascii=False) + ".replace('$1',m[1]);"
        "m=k.match(/^(\\d+)m$/i);"
        "if(m)return " + json.dumps(short_m, ensure_ascii=False) + ".replace('$1',m[1]);"
        "return t;}"
        + rtl_fn +
        "var busy=false;"
        "function trAttr(el){"
        "var attrs=['placeholder','data-placeholder','title','aria-label'];"
        "for(var j=0;j<attrs.length;j++){"
        "var a=attrs[j],ov=el.getAttribute(a);"
        "if(ov){var nv=tr(ov);if(nv!==ov)el.setAttribute(a,nv);}}}"
        "function walk(n){"
        "if(!n)return;"
        "if(n.nodeType===3){var v=tr(n.nodeValue);if(v!==n.nodeValue)n.nodeValue=v;return;}"
        "if(n.nodeType===1){"
        "trAttr(n);"
        "if(n.childNodes&&!/^(CODE|PRE|SCRIPT|STYLE|TEXTAREA)$/.test(n.tagName)){"
        "for(var i=0;i<n.childNodes.length;i++)walk(n.childNodes[i]);}}}"
        "function run(){if(busy)return;busy=true;try{applyRtl();if(document.body)walk(document.body);}finally{busy=false;}}"
        "document.addEventListener('DOMContentLoaded',run);"
        "if(document.readyState!=='loading')run();"
        "new MutationObserver(function(ms){"
        "if(busy)return;busy=true;try{applyRtl();"
        "ms.forEach(function(m){"
        "if(m.type==='characterData'){walk(m.target);}"
        "else{m.addedNodes.forEach(walk);}});"
        "}finally{busy=false;}"
        "}).observe(document,{childList:true,subtree:true,characterData:true});"
    )
    return MARK + b"\n;(function(){try{" + js.encode("utf-8") + TERM


def status(asar_path: str) -> dict:
    if not os.path.isfile(asar_path):
        return {"ok": False, "detail": "app.asar not found"}
    a = Asar.load(asar_path)
    if not a.exists(PRELOAD):
        return {"ok": False, "detail": "preload.js missing in asar"}
    present = MARK in a.read(PRELOAD)
    return {"ok": True, "patched": present, "detail": "injected" if present else "original"}


def _strip_injected(pre: bytes) -> bytes | None:
    if MARK not in pre:
        return None
    for term in (TERM, _LEGACY_BUGGY_TERM):
        idx = pre.find(term)
        if idx != -1:
            return pre[idx + len(term):]
    return None


def _asar_header_sha256(asar_path: str) -> str:
    with open(asar_path, "rb") as f:
        raw = f.read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    return hashlib.sha256(raw[16:16 + jlen]).hexdigest()


def _sync_asar_integrity(asar_path: str) -> bool:
    """Keep macOS Info.plist ElectronAsarIntegrity hash in sync with app.asar and re-sign."""
    real = os.path.realpath(asar_path)
    res_dir = os.path.dirname(real)
    contents_dir = os.path.dirname(res_dir)
    if os.path.basename(res_dir) != "Resources" or os.path.basename(contents_dir) != "Contents":
        return False
    plist_path = os.path.join(contents_dir, "Info.plist")
    if not os.path.isfile(plist_path):
        return False
    changed = False
    try:
        with open(plist_path, "rb") as f:
            pl = plistlib.load(f)
        eai = pl.get("ElectronAsarIntegrity")
        rel_key = f"Resources/{os.path.basename(real)}"
        if isinstance(eai, dict) and isinstance(eai.get(rel_key), dict):
            new_hash = _asar_header_sha256(real)
            if eai[rel_key].get("hash") != new_hash:
                eai[rel_key]["hash"] = new_hash
                fd, tmp = tempfile.mkstemp(prefix=".agu-plist-", dir=contents_dir)
                os.close(fd)
                try:
                    with open(tmp, "wb") as f:
                        plistlib.dump(pl, f)
                    os.chmod(tmp, os.stat(plist_path).st_mode)
                    os.replace(tmp, plist_path)
                    changed = True
                except Exception:
                    if os.path.exists(tmp):
                        os.unlink(tmp)
                    raise
    except Exception:
        return False
    if changed and sys.platform == "darwin":
        bundle = os.path.dirname(contents_dir)
        subprocess.run(["codesign", "-f", "-s", "-", bundle], capture_output=True)
        subprocess.run(["xattr", "-cr", bundle], capture_output=True)
    return changed


def _clear_preload_cache() -> None:
    if sys.platform != "darwin":
        return
    base = os.path.expanduser("~/Library/Application Support/Antigravity/Code Cache")
    for sub in ("electron-preload", "js"):
        d = os.path.join(base, sub)
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)


def apply(asar_path: str, dictionary_path: str, lang: str | None = None) -> dict:
    dictionary = json.load(open(dictionary_path, encoding="utf-8"))
    if not lang:
        base = os.path.splitext(os.path.basename(dictionary_path))[0].lower()
        lang = base if base in SUPPORTED_LANGS else "fa"
    payload = _payload(dictionary, lang=lang)
    a = Asar.load(asar_path)
    pre = a.read(PRELOAD)
    if MARK in pre:
        stripped = _strip_injected(pre)
        if stripped is not None:
            if pre == payload + stripped:
                synced = _sync_asar_integrity(asar_path)
                if synced:
                    _clear_preload_cache()
                    return {"ok": True, "changed": True, "detail": "synced asar integrity"}
                return {"ok": True, "changed": False, "detail": "already localized"}
            pre = stripped
    # keep original as first comment so restore is exact
    a.write(PRELOAD, payload + pre)
    tmp = asar_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(a.dump())
    os.replace(tmp, asar_path)
    _sync_asar_integrity(asar_path)
    _clear_preload_cache()
    return {"ok": True, "changed": True, "detail": f"{len(dictionary)} strings injected"}


def restore(asar_path: str) -> dict:
    a = Asar.load(asar_path)
    pre = a.read(PRELOAD)
    if MARK not in pre:
        _sync_asar_integrity(asar_path)
        return {"ok": True, "changed": False, "detail": "not localized"}
    body = _strip_injected(pre)
    if body is None:
        return {"ok": False, "changed": False, "detail": "cannot locate injected block"}
    a.write(PRELOAD, body)
    tmp = asar_path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(a.dump())
    os.replace(tmp, asar_path)
    _sync_asar_integrity(asar_path)
    _clear_preload_cache()
    return {"ok": True, "changed": True, "detail": "restored"}
