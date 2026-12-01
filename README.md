# luci-app-candy

为 [candy-go](https://github.com/rock339/candy-go) 提供 OpenWrt 支持：LuCI 管理界面、procd 后台服务、UCI 配置和基于 rpcd 的最小权限控制。candy-go 是 [candy](https://github.com/lanthora/candy) 组网客户端的 Go 重构版，服务端由 [cacao](https://github.com/lanthora/cacao) 提供。

当前版本：**0.2.1**

## 特性

- **前台（LuCI）**：运行状态、隧道地址、节点数量、中继连接、实时日志、启动/停止/重启。
- **后台（procd）**：开机自启、崩溃拉起、配置变更自动重载、参数校验。
- **防火墙**：启动时自动为 candy TUN 设备创建独立 fw4 zone（input/output 放行），
  对端可直接 ping 或访问路由器服务；停止、停用或卸载时自动清理该 zone，设备名跟随
  配置（`name` 为空时为 `candy`，否则为 `candy-<name>`）。
- **OpenWrt 软件包**：`candy-go` 从上游源码构建，自动应用状态输出补丁，安装 `kmod-tun` 依赖。
- **权限控制**：独立的 rpcd ACL，仅授予 UCI、服务状态、状态文件和必要 init 操作的权限。
- **状态输出**：守护进程每 2 秒原子写入 `/var/run/candy/status.json`，供前端展示。
- **中文界面**：内置 `zh_Hans` 翻译，未翻译语言自动回退英文。
- **纯 Go、无 CGO 依赖**：可交叉编译到 OpenWrt 支持的 ARM、AArch64、MIPS 等架构。

## 兼容性

| 项目 | 要求 |
| --- | --- |
| OpenWrt | 24.10 或更新版本（需要 Go 1.22+ 构建环境，建议 Go 1.25+） |
| 25.12+ 包格式 | apk v3（`apk add`），不再使用 opkg/ipk |
| 内核模块 | `kmod-tun`（软件包自动依赖） |
| 运行权限 | root（创建 TUN、配置地址和路由） |
| 服务端 | cacao，支持 `ws://` 与 `wss://` |

## 仓库结构

```text
.
├── Makefile                              # luci-app-candy 软件包
├── htdocs/luci-static/resources
│   ├── candy/common.js                   # 前公共模块（RPC、状态、日志）
│   └── view/candy
│       ├── overview.js                   # 概览页面
│       └── settings.js                   # 设置页面
├── root
│   ├── usr/libexec/candy-logtail         # 日志读取助手（受限行数）
│   ├── usr/share/luci/menu.d             # LuCI 菜单
│   └── usr/share/rpcd/acl.d              # LuCI ACL 权限
├── candy-go
│   ├── Makefile                          # candy-go 守护进程软件包
│   ├── files
│   │   ├── candy.init                    # procd 服务脚本
│   │   ├── candy.config                  # UCI 默认配置
│   │   └── candy.uci-defaults            # 首次启动初始化
│   └── patches
│       └── 100-openwrt-status.patch      # 状态输出、状态目录、运行统计
├── po                                    # 翻译
└── scripts/check.sh                      # 静态检查脚本
```

本仓库同时包含两个 OpenWrt 软件包：

- `candy-go`：守护进程、init 脚本、UCI 配置。
- `luci-app-candy`：Web 界面、菜单、ACL，依赖 `candy-go`。

## 安装

### 方式一：作为 feed

```sh
cd /path/to/openwrt

# 本地开发
echo 'src-link candy /path/to/luci-app-candy' >> feeds.conf.default

# 或从 Git 获取
echo 'src-git candy https://github.com/rock339/luci-app-candy.git' >> feeds.conf.default

./scripts/feeds update candy
./scripts/feeds install -a -p candy

make menuconfig
#   LuCI -> Applications -> luci-app-candy
#   Network -> candy-go
make package/luci-app-candy/compile V=s
```

### 方式二：复制到 package 目录

```sh
cp -r luci-app-candy /path/to/openwrt/package/
```

随后在 `make menuconfig` 中选中 `luci-app-candy` 和 `candy-go`，正常编译固件或软件包。

### 直接安装 apk（OpenWrt 25.12+）

25.12 起 OpenWrt 使用 apk v3，opkg 的 ipk 无法安装。从 GitHub Release 下载
`candy-go_0.2.1-r1_aarch64_generic.apk` 与 `luci-app-candy_0.2.1-r1_noarch.apk`
后执行：

```sh
apk add --allow-untrusted ./candy-go_0.2.1-r1_aarch64_generic.apk \
                         ./luci-app-candy_0.2.1-r1_noarch.apk
```

`luci-app-candy` 只依赖 `luci-base`、`rpcd` 和 `candy-go`，菜单使用 menu.d + JS
view，不需要 `luci-compat`。中文翻译（`candy.zh-cn.lmo`）随包安装，界面语言跟随
LuCI 设置。首次开机或手动执行 `/etc/uci-defaults/99-candy-go` 后会启用服务。

### 安装 ipk（24.10 及更早）

```sh
opkg update
opkg install candy-go luci-app-candy
```

安装后刷新 LuCI 页面，在 **服务 -> Candy Go** 中配置。

## 快速开始

### LuCI

1. 打开 **服务 -> Candy Go -> 设置**。
2. 填写信令服务器，例如 `wss://canets.org/username`。
3. 填写共享密码（与服务端一致）。
4. 按需填写静态隧道地址；留空则由服务端分配（DHCP）。
5. 勾选“启用”，点击 **保存并应用**。
6. 回到 **概览** 查看运行状态、隧道地址、节点数量和日志。

### UCI

```sh
uci set candy.main.enabled='1'
uci set candy.main.websocket='wss://canets.org/username'
uci set candy.main.password='your-password'
uci commit candy
/etc/init.d/candy restart
```

## 配置项

配置文件：`/etc/config/candy`，节名称固定为 `main`。

| UCI 选项 | LuCI 名称 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `enabled` | 启用 | `0` | 是否启动并保持 candy-go 运行 |
| `websocket` | 信令服务器 | 空 | cacao 地址，支持 `ws://`、`wss://` |
| `password` | 密码 | 空 | 认证与 P2P 加密共享密码 |
| `name` | 接口名后缀 | 空 | TUN 设备名为 `candy-<后缀>`，后缀最多 9 字符 |
| `tun` | 静态隧道地址 | 空 | CIDR 地址；留空使用 DHCP |
| `strict` | 严格报文校验 | `0` | 丢弃不在隧道网段内的报文 |
| `stun` | STUN 服务器 | 空 | 例如 `stun://stun.canets.org` |
| `discovery` | 主动发现间隔 | `0` | 秒，`0` 表示关闭 |
| `route` | 中继路由开销 | `0` | `0` 表示关闭中继 |
| `port` | P2P UDP 端口 | `0` | `0` 表示由内核分配 |
| `localhost` | 本地 IPv4 地址 | 空 | 留空自动探测 |
| `insecure` | 跳过 TLS 校验 | `0` | 关闭 `wss://` 证书校验，仅用于调试 |
| `ca` | CA 证书文件 | 空 | PEM CA 证书，用于校验 `wss://` 服务端 |
| `mtu` | MTU | `1400` | 范围 576-9000 |
| `connections` | WebSocket 连接数 | `1` | 范围 1-8 |
| `debug` | 调试日志 | `0` | 写入 `/var/log/candy/app.log` |

> 密码以明文形式保存在 UCI 配置中，文件权限为 `0600`。init 脚本会将其写入 `/var/run/candy/password`（`0600`，目录 `0700`）并通过 `--password-file` 传给守护进程，密码不会出现在进程 argv 中。

## 后台服务

- 服务脚本：`/etc/init.d/candy`（procd 托管）。
- 可执行文件：`/usr/bin/candy-go`。
- 启动参数由 UCI 配置生成，启动前会校验 WebSocket 地址、CIDR（每段 0-255、掩码 0-32）和数值范围；布尔值使用 `config_get_bool` 兼容 `1/true/on`。
- 配置提交后由 procd 文件触发器自动重载，也可手动执行 `/etc/init.d/candy restart`。
- 日志：`/var/log/candy/app.log`（位于 tmpfs，重启后清空），单文件 10 MiB，保留 5 个历史文件。
- 状态文件：`/var/run/candy/status.json`，每 2 秒原子更新；`/var/run/candy` 权限为 `0700`。
- 运行态密码文件：`/var/run/candy/password`（`0600`），停止服务时删除。
- 持久化状态：`/etc/candy/address/<name>` 与 `/etc/candy/vmac/<name>`。OpenWrt 的 `/var` 是内存盘，因此 init 脚本通过 `--state-dir /etc/candy` 将状态保存到 overlay。

状态文件示例：

```json
{
  "version": "0.2.1",
  "pid": 12345,
  "started_at": "2026-11-30T12:00:00+08:00",
  "updated_at": "2026-11-30T12:00:10+08:00",
  "uptime": 300,
  "running": true,
  "name": "",
  "websocket": "wss://canets.org/username",
  "tun": "",
  "vmac": "0123456789abcdef",
  "mtu": 1400,
  "connections": 1,
  "strict": false,
  "discovery": 0,
  "route_cost": 0,
  "insecure_tls": false,
  "interface": "candy",
  "address": "192.168.202.2",
  "cidr": "192.168.202.2/24",
  "peers": 3,
  "peers_connected": 2,
  "data_connections": 0
}
```

## 权限与安全

- **rpcd ACL**：`/usr/share/rpcd/acl.d/luci-app-candy.json` 仅授予：
  - 读写 `candy` UCI 配置；
  - 读取 `service list` 与 `/var/run/candy/*`；
  - 执行受限的日志助手 `/usr/libexec/candy-logtail`；
  - 执行 `/etc/init.d/candy start|stop|restart`。
- **文件权限**：`/etc/config/candy` 为 `0600 root:root`，服务启动时会再次校正；`/var/run/candy` 为 `0700`，运行态密码文件为 `0600`。
- **密码传递**：密码不再通过命令行参数传递，避免本机用户通过 `/proc/<pid>/cmdline` 读取。
- **运行身份**：守护进程需要 root 或 `CAP_NET_ADMIN`，因为它要创建 TUN、配置地址并写入路由。
- **认证**：密码参与 SHA-256 认证与 P2P 密钥派生，请使用强密码。
- **TLS**：candy-go v0.1.5 起默认校验 `wss://` 证书。自签证书请通过 `ca` 指定 PEM CA，或显式启用 `insecure` 关闭校验（不推荐）。
- **时间同步**：认证哈希包含时间戳，设备时间偏差过大时会导致认证失败，请确保 NTP 正常。
- **防火墙**：固定 `port` 时，如需提升 P2P 直连成功率，可在防火墙中放行对应 UDP 入站端口；使用随机端口或仅中继时无需放行。

## 构建与静态检查

要求：Go 1.22+、Node.js、jq、shellcheck、gettext。

```sh
./scripts/check.sh
```

该脚本执行：

- `node --check`：校验全部前端 JavaScript 语法；
- `jq empty`：校验菜单和 ACL JSON；
- `sh -n`：校验 init、uci-defaults、日志助手和检查脚本；
- `shellcheck -s sh`：静态分析 Shell 脚本；
- `msgfmt -c`：校验翻译目录。

守护进程补丁可独立验证：

```sh
git clone https://github.com/rock339/candy-go.git /tmp/candy-go
cd /tmp/candy-go
patch -p1 < /path/to/luci-app-candy/candy-go/patches/100-openwrt-status.patch
gofmt -l .
go build ./...
go vet ./...
go test ./...
```

`candy-go` 软件包（`0.2.1-1`）使用 OpenWrt 的 `golang-package.mk` 交叉编译，并通过 `GO_PKG_LDFLAGS_X` 注入版本号 `0.2.1`。

## 故障排查

| 现象 | 排查方向 |
| --- | --- |
| 服务无法启动 | 检查 `/var/log/candy/app.log`；确认 `websocket` 以 `ws://` 或 `wss://` 开头 |
| 没有 `candy` 网卡 | 确认已安装 `kmod-tun`，且 `/dev/net/tun` 存在 |
| 认证失败 | 检查密码是否与服务端一致，系统时间是否准确 |
| 节点一直未连接 | 检查 STUN 配置、防火墙 UDP 策略，或改用 WebSocket 中继 |
| 页面没有数据 | 确认服务已启动；状态文件为 `/var/run/candy/status.json` |
| 修改配置后未生效 | 执行 `/etc/init.d/candy restart`，或在 LuCI 中重新保存并应用 |

## 版本

**0.2.1**

- 修复 candy TUN 入站被拒：设备不属于任何 netifd 网络，fw4 默认 input REJECT，
  导致对端 ping 显示 Destination Port Unreachable、TCP Connection refused。现在
  init 启动时自动创建 `firewall.candy` zone（`candy`/`candy-<name>` 设备，
  input/output ACCEPT），停止、停用与卸载时自动删除并重载防火墙。
- 针对 OpenWrt 25.12 重做并重新发布：提供 apk v3 产物（`candy-go` aarch64 与
  `luci-app-candy` noarch），不再提供 ipk。
- 随包编译并安装中文 `.lmo`（`candy.zh-cn.lmo`，同时提供 `zh_Hans` 别名）。
- 适配 25.12 的 uci 空值不落盘：默认配置不再写入空 `option`，init 与前端都通过
  显式默认值读取，不依赖空的 `uci get` 结果。
- 菜单继续使用 menu.d + JS view，并确认运行时不依赖 `luci-compat`。
- 修复构建可复现性问题：`candy-go` 的 `PKG_SOURCE_VERSION` 由已不在任何 ref 上的 `1dde774` 改为远端 `main` 的 `44b94e4`（两者 tree 一致），避免标准 clone/fetch 取不到对象导致构建失败。
- 版本号统一更新为 `0.2.1`。

**0.1.5**

- 跟进 candy-go v0.1.5（`44b94e4`，上游强推后由 `1dde774` 迁移）：`wss://` 默认校验证书，新增 `--ca` / `--insecure`。
- STUN 响应校验源地址与 transaction ID；DHCP 响应校验时间戳与密码哈希。
- STUN/DNS/UDP 初始化失败时降级为 WebSocket 中继，不再中断已建立的隧道。
- 重连改为 1-30 秒指数退避；地址变化持续持久化；TUN 地址变化时重新配置设备。
- 状态文件名清洗路径分隔符并追加哈希，避免路径穿越与重名。
- LuCI 新增“跳过 TLS 校验”和“CA 证书文件”选项，概览显示 TLS 校验状态。
- 安全加固：密码改为通过 `/var/run/candy/password`（`0600`，目录 `0700`）和 `--password-file` 传递，不再出现在进程 argv 中。
- 加强 init 校验：IPv4 CIDR 每段限制 0-255、掩码 0-32，并拒绝前导零和空段。
- `strict`、`debug` 改用 `config_get_bool`，兼容 `1/true/on`。
- 服务启动时校正 `/etc/config/candy` 为 `0600`，降低配置被重写后权限漂移的风险。
- 补丁将 `--status`、`--state-dir`、`--password-file` 登记为带值参数，避免配置文件路径预扫描误判。
- `candy-go` 包版本为 `0.1.5-1`，`luci-app-candy` 版本为 `0.1.5-1`。

**0.1.4**

- 跟进 candy-go 最新提交 `ea1cdea`（v0.1.4，包含 v0.1.3 的变更）。
- v0.1.3：relay 刷新周期由 60 秒缩短到 5 秒；配置文件支持 `logdir`。
- v0.1.4：非法 TUN 地址启动即报错；逐包读取 AEAD；重复系统路由不再导致退出；重复 TUN 地址不再重复创建设备；日志轮转错误处理；控制连接 PING 与数据连接超时策略对齐上游。
- OpenWrt 补丁保持精简，仅保留状态输出、`--state-dir`、运行统计等集成改动。
- 版本号更新为 0.1.4。

**0.1.2**

- 跟进 candy-go v0.1.2：修复 `-config` 参数、`tunAddr/aead` 竞态、启动窗口 SIGTERM 丢失、关闭后 WebSocket 拨号泄漏，版本号支持 ldflags 注入。
- OpenWrt 补丁相应精简，仅保留状态输出、`--state-dir`、运行统计等集成改动。
- 版本号更新为 0.1.2。

**0.1.1**

- 跟进 candy-go v0.1.1：TUN 读取缓冲区复用、WebSocket 帧大小限制、报文/路由队列上限、STUN IPv4 校验、退出竞态、路由地址规范化、连接退避修复。
- 升级 `candy-go` 软件包源码基线到 `4fc9e6b`，并重新适配 OpenWrt 补丁。
- 版本号更新为 0.1.1。

**0.1.0**

- 首个 OpenWrt 版本：新增 `candy-go` 与 `luci-app-candy` 软件包。
- 新增 LuCI 概览与设置页面、中文翻译、rpcd ACL。
- 新增 procd 服务脚本、UCI 配置和参数校验。
- 守护进程补丁：JSON 状态输出、构建版本注入、持久化目录可配置、peer 状态并发访问修复。

## 许可证

[GNU General Public License v3.0 or later](LICENSE)。
