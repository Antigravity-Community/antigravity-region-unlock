[English](README.md) | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | **[한국어](README.ko.md)** | [Español](README.es.md) | [简体中文](README.zh-CN.md) | [پښتو](README.ps.md)

> [!NOTE]
> 이 저장소는 아홉 개의 오픈소스 Antigravity 지역 잠금 우회 프로젝트의 작동 핵심을 하나의 감사 가능한 Python 패키지(`agu`, 약 1,100줄)로 재현한 **클린룸(clean-room) 표준 라이브러리 전용 도구**입니다. 오직 **자신의 컴퓨터에 설치된 로컬 파일**만 수정합니다. 자체적으로 Google 엔드포인트에 접속하지 않고, 인증서를 설치하지 않으며, 모든 변경은 바이트 단위로 완전히 되돌릴 수 있습니다.

# Antigravity 지역 잠금 해제 (`agu`)

`agu`는 허용 지역 밖에서 Antigravity 데스크톱 클라이언트가 작동을 거부하게 만드는 두 개의 독립적인 게이트를 제거하고, 선택적인 UI 번역 계층을 더합니다. 각 계층은 **켜고 끌 수 있으며 되돌릴 수 있습니다**.

| 계층 | 해결하는 증상 | 기법 |
|---|---|---|
| **L1 - 로컬 자격 검증 게이트** | `Unable to verify account eligibility` / `Eligibility check failed` | Go로 작성된 `language_server` 내부에서 길이가 같은 문자열 이름 변경 (`ineligible` → `inexigible`) |
| **L2 - 서버 지역 게이트** | `User location is not supported for the API use` (출발지 IP 기준 HTTP 400) | 게이트 호스트 세 개만 허용 지역 출구를 통해 라우팅 (hosts 고정 / HTTP 프록시 / Windows NRPT) |
| **UI - 현지화** | 영어 전용 인터페이스 | Electron 렌더러에 주입되는 보호된 DOM 번역기 |

여기서 결과를 조작하는 일은 없습니다. `agu verify`는 **클라이언트 자체 로그**를 읽어 실제 판정을 보여줍니다.

---

## 두 게이트가 분리된 이유 (그리고 L2가 패치가 아닌 이유)

**L1은 로컬에서 고칠 수 있는 클라이언트 결함입니다.** Go 바이너리는 protobuf 필드 리터럴 `ineligible`로 세션을 잠급니다. 이 필드 이름과 Go의 `json:` 태그를 같은 길이의 무의미한 단어로 바꾸면, 클라이언트가 받는 JSON에 더 이상 잠금 판단에 쓰는 필드가 존재하지 않습니다. 대체 문자열의 **길이가 정확히 같기** 때문에 모든 Mach-O / PE / ELF 오프셋, 재배치, 섹션 배치가 그대로 유지되므로:

- 바이너리는 계속 로드되고 실행되며,
- `agu restore`는 **바이트 단위로 동일한** 원본으로 되돌리고,
- macOS에서는 바이너리와 `.app` 번들이 ad-hoc으로 다시 서명되고 격리 속성(quarantine)이 자동으로 제거됩니다.

**L2는 네트워크 사실이며 클라이언트 결함이 아닙니다.** Google은 차단된 출발지 IP에 대해 `cloudcode-pa.googleapis.com`, `daily-cloudcode-pa.googleapis.com`, `aicode.googleapis.com`에서 `HTTP 400 User location is not supported`를 반환합니다. 로컬 바이트 패치로는 서버 측 IP 판단을 바꿀 수 없습니다. 그래서 L2는 **오직 그 세 호스트만** 허용 지역 출구를 통해 보내며, 방법은 다음 중 하나입니다.

1. 허용 지역 주소로 `/etc/hosts`에 명시적으로 고정 (`agu hosts --apply`),
2. 이름이 같은 길이(11자)로 바뀐 환경 변수 `AG_LS_PROXY`를 통해 `language_server`가 지정하는 HTTP 프록시 (`agu proxy http://host:port`),
3. Windows NRPT 규칙 (root 불필요, hosts 편집 불필요).

단순 TCP 프로브로는 이 게이트를 **볼 수 없습니다** (모든 출구가 401/400을 반환). 클라이언트 자체 로그만이 이를 증명할 수 있고, `agu verify`가 바로 그 로그를 읽습니다.

---

## 설치

의존성 없음. Python 3.9 이상.

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # 설치 목록, 패치 대상, 현재 상태 표시 (읽기 전용)
```

또는 `./agu.sh status`.

## 명령

```bash
agu status                    # 대상 목록 + 패치 상태 (읽기 전용)
agu patch                     # L1: Go 바이너리에 같은 길이 문자열 패치
agu patch --proxy             # L1 + AG_LS_PROXY 경로 지원 설치
agu restore                   # L1 되돌리기 (바이트 단위 동일)
agu doctor                    # L2: 게이트 호스트 확인 및 프로브 (읽기 전용 계획)
agu hosts --apply             # L2: 게이트 호스트를 허용 지역 IP로 고정 (sudo 필요)
agu hosts --remove            # L2: 고정 항목 제거
agu proxy http://host:port    # L2: language_server를 프록시로 지정 (root 불필요)
agu localize --lang fa        # UI: app.asar에 번역기 주입
agu unlocalize                # UI: .orig에서 app.asar 복원
agu verify                    # 실제 판정을 위해 클라이언트 자체 로그 읽기
agu update --apply            # 준비된 업데이트 설치 후 `agu patch` 다시 실행
```

## `agu status`의 실제 출력 (macOS, Antigravity 2.38.0)

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## 소스 맵 - 무엇이 통합되었나

| 업스트림 저장소 | 차용한 기법 | 여기서의 계층 |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | `language_server` / `agy` / `main.js`의 바이트 게이트 패치 | L1 |
| QNIX `eligibility-antigravity-patcher` | 동일 게이트, 실행 섹션 스캔 + verify/rollback | L1 (안전 모델) |
| confeden `Antigravity` (AI Unlocker) | `ineligible→inexigible` 이름 변경 + `AG_LS_PROXY` + DNS 라우팅 | **L1 + L2 핵심** |
| vezlin1 `antigravity-bypass-russia` | SmartDNS 릴레이 + 로컬 지역 패치 | L2 |
| kakajan `antigravity-patch` | Windows `version.dll` 프록시 하이재킹 | L2 (Windows NRPT 경로) |
| MIMICTE `Antigravity-zh-CN` | `app.asar` 언팩 + DOM 번역기 | UI |
| justhil `agy-tool` | 프롬프트 / 컨텍스트 윈도 바이너리 패치 | 미포함 (별개 사안) |

## 설계 제약

- **표준 라이브러리 전용.** `pip install` 없음, 내장 바이너리 없음, 자체 네트워크 호출 없음.
- **바이트 단위 완전 복원.** 모든 쓰기는 `.orig`를 남기며, `restore`, `unhosts`, `unlocalize`는 원래 상태로 되돌립니다.
- **비파괴적.** `patch`는 `--force` 없이는 앱이 실행 중일 때 동작하지 않습니다.
- **TLS 가로채기 없음, 인증서 설치 없음, 텔레메트리 없음.**
- **프로브보다 진실.** `verify`는 클라이언트 로그를 신뢰합니다. TCP 프로브는 모든 출구에서 401/400을 반환하므로 작동하는 경로와 차단된 경로를 구분하지 못합니다.

## 자동 업데이트 관련 중요한 주의

`app.asar` 또는 Go 바이너리를 패치하면 Google 서명이 무효화됩니다. 그러면 macOS의 Squirrel.Mac이 자동 업데이트를 거부합니다.

```
Code signature did not pass validation
```

이것은 버그가 아니라 예상된 동작입니다. 업데이트를 수동으로 설치한 뒤 다시 패치하십시오.

```bash
agu update --apply      # 준비된 zip에 ditto -xk 적용 후 재패치 안내
agu patch
```

- **Windows:** 준비된 zip에 `Expand-Archive` 후 `agu patch`.
- **Linux:** `sudo dpkg -i antigravity*.deb` 후 `agu patch`.

## 검증 및 테스트

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

이 스위트는 assert 기반이며 표준 라이브러리만 사용하고, 중요한 네 가지 불변식을 다룹니다. 이름 변경은 길이를 보존하며 바이트 단위로 왕복합니다. hosts 병합은 멱등입니다. `app.asar` 헤더는 패치된 파일에서 왕복합니다. 번역기 페이로드는 파일 끝의 원본 소스를 절대 훼손하지 않습니다.

## 면책 조항

이것은 **이미 소유하고 라이선스를 보유한 클라이언트의 지역 제한을 우회**하기 위한 서드파티 도구입니다. 유료 기능을 해제하지 않고, 권한이 없던 데이터에 접근을 부여하지 않으며, 인증을 우회하지 않습니다. 위치 확인을 제거하고 UI 현지화를 제공할 뿐입니다. 제공자의 서비스 약관에 따른 결과를 수용하는 경우에만 사용하십시오. **있는 그대로** 제공되며 보증이 없습니다. 설치에 대한 책임은 사용자에게 있습니다.