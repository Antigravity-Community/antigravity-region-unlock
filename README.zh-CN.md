[English](README.md) | [فارسی](README.fa.md) | [Русский](README.ru.md) | [Беларуская](README.be.md) | [العربية](README.ar.md) | [한국어](README.ko.md) | [Español](README.es.md) | **[简体中文](README.zh-CN.md)** | [پښتو](README.ps.md)

> [!NOTE]
> 本仓库是一个**净室（clean-room）、仅用标准库的工具包**，把九个开源 Antigravity 区域锁项目的可用内核复现为一个可审计的 Python 包（`agu`，约 1100 行）。它只修改**你本机上的本地安装文件**：自身不访问任何 Google 端点，不安装任何证书，每一次修改都可按字节精确回滚。

# Antigravity 区域解锁（`agu`）

`agu` 移除两道彼此独立的关卡，正是它们导致 Antigravity 桌面客户端在许可区域之外拒绝工作，另附一个可选的界面本地化层。每一层都**可开关、可回滚**。

| 层级 | 它解决的问题 | 手法 |
|---|---|---|
| **L1 - 本地资格校验关卡** | `Unable to verify account eligibility` / `Eligibility check failed` | 在 Go 编写的 `language_server` 内部做等长字符串改名（`ineligible` → `inexigible`） |
| **L2 - 服务端区域关卡** | `User location is not supported for the API use`（按源 IP 返回 HTTP 400） | 只把该关卡的三个主机经许可区域出口转发（hosts 固定 / HTTP 代理 / Windows NRPT） |
| **UI - 本地化** | 仅英文界面 | 注入 Electron 渲染进程的受控 DOM 翻译器 |

这里不伪造任何结果：`agu verify` 读取**客户端自身的日志**来得出真实结论。

---

## 为什么是两道关卡（以及为什么 L2 不是补丁）

**L1 是可以在本地修复的客户端缺陷。** Go 二进制以 protobuf 字段字面量 `ineligible` 作为会话的关卡判断。把该字段名连同它的 Go `json:` 标签改成一个等长的无意义词之后，客户端收到的 JSON 里就不再带有它认识的关卡字段。因为替换**长度完全一致**，所有 Mach-O / PE / ELF 偏移、重定位和段布局都不受影响，所以：

- 二进制仍能加载和运行，
- `agu restore` 会回到**逐字节完全相同**的原始文件，
- 在 macOS 上，二进制与 `.app` 包会自动重新 ad-hoc 签名并清除 quarantine 属性。

**L2 是网络事实，不是客户端缺陷。** 对位于受封锁区域的源 IP，Google 会在 `cloudcode-pa.googleapis.com`、`daily-cloudcode-pa.googleapis.com` 和 `aicode.googleapis.com` 上返回 `HTTP 400 User location is not supported`。任何本地字节补丁都无法改变服务端基于 IP 的判断。因此 L2 只让**这三个主机**穿过一个许可区域出口，可选方式：

1. 在 `/etc/hosts` 中显式固定到许可区域地址（`agu hosts --apply`），
2. 通过改名后的 11 字符环境变量 `AG_LS_PROXY` 让 `language_server` 指向一个 HTTP 代理（`agu proxy http://host:port`），
3. Windows NRPT 规则（无需 root，不修改 hosts）。

普通 TCP 探测**看不到**这道关卡（任何出口都返回 401/400）。只有客户端自身的日志能证明，这正是 `agu verify` 读取的内容。

---

## 安装

无依赖。Python 3.9+。

```bash
git clone https://github.com/Antigravity-Community/antigravity-region-unlock
cd antigravity-region-unlock
python3 -m agu status        # 列出安装、补丁目标与当前状态（只读）
```

或 `./agu.sh status`。

## 命令

```bash
agu status                    # 列出目标 + 补丁状态（只读）
agu patch                     # L1：对 Go 二进制做等长字符串补丁
agu patch --proxy             # L1 + 安装 AG_LS_PROXY 路由支持
agu restore                   # 回滚 L1（逐字节一致）
agu doctor                    # L2：解析并探测关卡主机（只读方案）
agu hosts --apply             # L2：把关卡主机固定到许可区域 IP（需要 sudo）
agu hosts --remove            # L2：移除固定记录
agu proxy http://host:port    # L2：让 language_server 走代理（无需 root）
agu localize --lang fa        # UI：向 app.asar 注入翻译器
agu unlocalize                # UI：从 .orig 还原 app.asar
agu verify                    # 读取客户端自身日志以得出真实结论
agu update --apply            # 安装已暂存的更新，然后重新执行 `agu patch`
```

## `agu status` 的真实输出（macOS，Antigravity 2.38.0）

```
Antigravity installs:
  app  /Applications/Antigravity.app
Patchable Go binaries:
  210166480 bytes  PATCHED +AG_LS_PROXY  /Applications/Antigravity.app/Contents/Resources/bin/language_server
      asar          /Applications/Antigravity.app/Contents/Resources/app.asar  -> original
```

## 来源映射 - 合并了什么

| 上游仓库 | 借用的手法 | 本工具的层级 |
|---|---|---|
| khode-mwri / DrAmir0240 / trustybird `Antigravity-Patcher` | 对 `language_server` / `agy` / `main.js` 的字节关卡补丁 | L1 |
| QNIX `eligibility-antigravity-patcher` | 相同的关卡、可执行段扫描 + verify/rollback | L1（安全模型） |
| confeden `Antigravity`（AI Unlocker） | `ineligible→inexigible` 改名 + `AG_LS_PROXY` + DNS 路由 | **L1 + L2 核心** |
| vezlin1 `antigravity-bypass-russia` | SmartDNS 中继 + 本地区域补丁 | L2 |
| kakajan `antigravity-patch` | Windows 下 `version.dll` 代理劫持 | L2（Windows NRPT 路径） |
| MIMICTE `Antigravity-zh-CN` | 解包 `app.asar` + DOM 翻译器 | UI |
| justhil `agy-tool` | 提示词 / 上下文窗口的二进制补丁 | 未纳入（独立议题） |

## 设计约束

- **仅用标准库。** 没有 `pip install`，没有内置二进制，自身不发网络请求。
- **逐字节可逆。** 每次写入都保留 `.orig`；`restore`、`unhosts` 与 `unlocalize` 回到初始状态。
- **非破坏性。** 应用运行时 `patch` 会拒绝执行，除非加上 `--force`。
- **不做 TLS 拦截，不安装证书，不上报遥测。**
- **事实优于探测。** `verify` 信任客户端日志，因为 TCP 探测在任何出口都返回 401/400，无法区分可用路由与被封锁路由。

## 自动更新的重要提醒

给 `app.asar` 或 Go 二进制打补丁会使 Google 的签名失效。此时 macOS 的 Squirrel.Mac 会拒绝自动更新：

```
Code signature did not pass validation
```

这是预期行为，不是缺陷。请手动安装更新，然后重新打补丁：

```bash
agu update --apply      # 对已暂存的 zip 执行 ditto -xk，然后提醒重新打补丁
agu patch
```

- **Windows：** 对已暂存的 zip 执行 `Expand-Archive`，然后 `agu patch`。
- **Linux：** `sudo dpkg -i antigravity*.deb`，然后 `agu patch`。

## 验证与测试

```bash
python3 tests/test_agu.py
# PASS test_rename_roundtrip
# PASS test_hosts_idempotent
# PASS test_asar_roundtrip
# PASS test_localizer_inject_strip
# all checks OK
```

该测试集基于 assert、仅用标准库，覆盖四个关键不变量：改名保持长度且能逐字节往返；hosts 合并是幂等的；`app.asar` 头部能在打过补丁的文件上往返；翻译器载荷绝不会破坏文件末尾的原始源码。

## 免责声明

这是一个第三方工具，用于绕过**你已经拥有并持有许可的客户端的区域限制**。它不解除付费功能，不授予你本无权访问的数据，也不绕过身份验证，它只移除一次位置校验并提供界面本地化。仅在你能接受服务提供方服务条款后果的情况下使用。**按原样**提供，不作任何担保；安装风险由你自己承担。