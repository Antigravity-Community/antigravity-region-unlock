[English](README.md) | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | **[Español](README.es.md)** | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!NOTE]
> Este repositorio es un **kit de herramientas de sala limpia, solo biblioteca estándar**, que reproduce el núcleo funcional de nueve proyectos de código abierto de desbloqueo regional de Antigravity en un único paquete Python auditable (`agu`, unas 1000 líneas). Solo modifica **artefactos de instalación locales** en tu propia máquina: no contacta ningún endpoint de Google, no instala certificados y cada cambio es reversible byte a byte.

# Desbloqueo regional de Antigravity (`agu`)

`agu` elimina las dos puertas independientes que hacen que el cliente de escritorio Antigravity se niegue a funcionar fuera de una región permitida, más una capa opcional de traducción de la interfaz. Cada capa es **conmutable y reversible**.

| Capa | Síntoma que corrige | Técnica |
|---|---|---|
| **L1 - puerta local de elegibilidad** | `Unable to verify account eligibility` / `Eligibility check failed` | renombrado de cadena con la misma longitud dentro del `language_server` escrito en Go (`ineligible` → `inexigible`) |
| **L2 - puerta de región del servidor** | `User location is not supported for the API use` (HTTP 400 según la IP de origen) | enrutar solo los tres hosts de la puerta a través de una salida en región permitida (fijación en hosts / proxy HTTP / NRPT de Windows) |
| **UI - localización** | interfaz solo en inglés | traductor DOM protegido inyectado en el renderizador de Electron |

Aquí nada fabrica un resultado: `agu verify` lee **el registro del propio cliente** para obtener el veredicto real.

---

## Por qué las dos puertas están separadas (y por qué L2 no es un parche)

**L1 es un fallo del cliente que podemos corregir localmente.** El binario Go bloquea la sesión con un literal de campo protobuf `ineligible`. Renombrar ese nombre de campo, junto con su etiqueta `json:` de Go, a una palabra sin sentido de igual longitud hace que el JSON que recibe el cliente ya no contenga un campo sobre el que sepa bloquear. Como el reemplazo tiene **exactamente la misma longitud**, todos los desplazamientos, reubicaciones y la disposición de secciones de Mach-O / PE / ELF quedan intactos, por lo que:

- el binario sigue cargando y ejecutándose,
- `agu restore` vuelve a un original **idéntico byte a byte**,
- y en macOS el binario y el paquete `.app` se vuelven a firmar ad-hoc eliminando la cuarentena automáticamente.

**L2 es un hecho de red, no un fallo del cliente.** Google responde `HTTP 400 User location is not supported` para una IP de origen bloqueada en `cloudcode-pa.googleapis.com`, `daily-cloudcode-pa.googleapis.com` y `aicode.googleapis.com`. Ningún parche local de bytes puede cambiar una decisión del servidor basada en IP. Por eso L2 envía **solo esos tres hosts** a través de una salida en región permitida, elegida entre:

1. una fijación explícita en `/etc/hosts` a una dirección de región permitida (`agu hosts --apply`),
2. un proxy HTTP al que se apunta `language_server` mediante la variable de entorno renombrada de 11 caracteres `AG_LS_PROXY` (`agu proxy http://host:port`),
3. una regla NRPT de Windows (sin root, sin editar hosts).

Una sonda TCP simple **no puede** ver esta puerta (toda salida responde 401/400). Solo el registro del propio cliente lo demuestra, y eso es lo que lee `agu verify`.

---

## Instalación

Sin dependencias. Python 3.9+.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # lista instalaciones, objetivos de parche y estado actual (solo lectura)
```

O `./agu.sh status`.

## Comandos

```bash
agu status                    # lista objetivos + estado del parche (solo lectura)
agu patch                     # L1: parche de cadena de igual longitud en los binarios Go
agu patch --proxy             # L1 + instala el soporte de ruta AG_LS_PROXY
agu restore                   # revierte L1 (idéntico byte a byte)
agu doctor                    # L2: resuelve y sondea los hosts de la puerta (plan de solo lectura)
agu hosts --apply             # L2: fija los hosts de la puerta a IP de región permitida (requiere sudo)
agu hosts --remove            # L2: elimina las fijaciones
agu proxy http://host:port    # L2: apunta language_server a un proxy (sin root)
agu localize --lang fa        # UI: inyecta un traductor en app.asar
agu unlocalize                # UI: restaura app.asar desde .orig
agu verify                    # lee el registro del propio cliente para el veredicto real
agu update --apply            # instala una actualización preparada y luego reejecuta `agu patch`
```

## Qué imprime `agu status` (salida real en macOS, Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## Mapa de fuentes: qué se integró

| Repositorio de origen | Técnica tomada | Capa aquí |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | parche de bytes de la puerta en `language_server` / `agy` / `main.js` | L1 |
| QNIX `eligibility-antigravity-patcher` | mismas puertas, escaneo de sección ejecutable + verify/rollback | L1 (modelo de seguridad) |
| confeden `Antigravity` (AI Unlocker) | renombrado `ineligible→inexigible` + `AG_LS_PROXY` + enrutamiento DNS | **núcleo L1 + L2** |
| vezlin1 `antigravity-bypass-russia` | relé SmartDNS + parche regional local | L2 |
| kakajan `antigravity-patch` | secuestro del proxy mediante `version.dll` en Windows | L2 (ruta NRPT de Windows) |
| MIMICTE `Antigravity-zh-CN` | desempaquetado de `app.asar` + traductor DOM | UI |
| justhil `agy-tool` | parcheo del prompt y la ventana de contexto en el binario | no incluido (tema aparte) |

## Restricciones de diseño

- **Solo biblioteca estándar.** Sin `pip install`, sin binarios incluidos, sin llamadas de red propias.
- **Reversibilidad byte a byte.** Cada escritura conserva un `.orig`; `restore`, `unhosts` y `unlocalize` devuelven al estado prístino.
- **No destructivo.** `patch` se niega a ejecutarse mientras la aplicación está abierta, salvo con `--force`.
- **Sin interceptación TLS, sin instalación de certificados, sin telemetría.**
- **La verdad antes que las sondas.** `verify` confía en el registro del cliente, porque una sonda TCP responde 401/400 en toda salida y no distingue una ruta funcional de una bloqueada.

## La advertencia sobre la actualización automática (importante)

Parchear `app.asar` o el binario Go invalida la firma de Google. Entonces Squirrel.Mac en macOS se niega a actualizar automáticamente con:

```
Code signature did not pass validation
```

Eso es esperado, no un error. Instala las actualizaciones a mano y vuelve a parchear:

```bash
agu update --apply      # ditto -xk del zip preparado y luego recuerda reaplicar el parche
agu patch
```

- **Windows:** `Expand-Archive` del zip preparado y luego `agu patch`.
- **Linux:** `sudo dpkg -i antigravity*.deb` y luego `agu patch`.

## Verificación y pruebas

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

La suite se basa en asserts, usa solo la biblioteca estándar y cubre los cuatro invariantes que importan: el renombrado conserva la longitud y hace ida y vuelta byte a byte; las fusiones de hosts son idempotentes; la cabecera de `app.asar` hace ida y vuelta sobre un archivo parcheado; y la carga del traductor nunca corrompe el código fuente original al final del archivo.

## Descargo de responsabilidad

Esta es una herramienta de terceros para eludir una **restricción regional en un cliente que ya posees y tienes licenciado**. No desbloquea funciones de pago, no concede acceso a datos a los que no tenías derecho ni elude la autenticación: solo elimina una comprobación de ubicación y ofrece localización de la interfaz. Úsala únicamente donde aceptes las consecuencias según los Términos de Servicio del proveedor. Se ofrece **tal cual**, sin garantía; eres responsable de tu propia instalación.