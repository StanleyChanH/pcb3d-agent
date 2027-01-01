# pcb3d-agent

**面向编码 Agent 的一站式、证据门控硬件设计套件。** 初始化到项目目录后，Claude Code、Codex、Antigravity、
ZCode、Cursor、Gemini CLI、Copilot、OpenCode 等 Agent 即可把一个产品想法从
**规格 → 原理图 → PCB → 生产文件 → 参数化 3D 打印外壳** 一路做完：通过官方 CLI 驱动
**嘉立创EDA专业版（LCEDA Pro）/ EasyEDA Pro 国际版**，每个阶段之间都有一道可机器校验的门，每一份导出文件都做独立校验。

[![CI](https://github.com/StanleyChanH/pcb3d-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/StanleyChanH/pcb3d-agent/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/StanleyChanH/pcb3d-agent?include_prereleases)](https://github.com/StanleyChanH/pcb3d-agent/releases)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Stars](https://img.shields.io/github/stars/StanleyChanH/pcb3d-agent?style=social)](https://github.com/StanleyChanH/pcb3d-agent/stargazers)
[![Agent Skills](https://img.shields.io/badge/skills-Agent%20Skills%20标准-9%20%C3%97-8a2be2)](skills/)
[![Node](https://img.shields.io/badge/node-%E2%89%A520-brightgreen)](package.json)
[![Python](https://img.shields.io/badge/python-3.12%20(uv)-3776ab)](kit/pyproject.toml)

[English](README.md) · [契约](docs/CONTRACTS.md) · [架构](docs/architecture.md) · [排错](docs/troubleshooting.md) · [黄金样例](examples/blink/)

<img src="docs/images/hero.png" alt="blink 黄金样例：LCEDA Pro 中带 GND 铺铜的 PCB（左）、3D 打印外壳本体（中）与刻字盖子（右），全部由套件产出" width="100%">

*上图全部由 Agent 用本套件在真实的 LCEDA Pro 4.1.148 客户端上做出：原理图 → DRC 干净、带 GND 铺铜的 PCB →
独立校验的 Gerber/BOM/CPL → 与真实 PCB STEP 零干涉的 build123d 外壳。见 [`examples/blink`](examples/blink/)。*

## 工作方式

```mermaid
flowchart LR
    S[spec.md<br/>spec-nets.json] --> SC[原理图<br/>schematic-design]
    SC -->|原理图 DRC 0 错误<br/>网表 = 规格| R1[评审<br/>独立会话]
    R1 -->|结论 pass| P[布局 · 布线<br/>pcb-layout-routing]
    P -->|PCB DRC 严格通过| R2[评审<br/>独立会话]
    R2 -->|结论 pass| F[Gerber · BOM · CPL<br/>fab-jlcpcb]
    F -->|9 道独立校验门| B[board.json<br/>PCB STEP]
    B --> E[外壳<br/>build123d]
    E -->|0 mm³ 干涉 · 水密| T[打印包<br/>PRINT.md]
    T --> H[🧑 人在嘉立创下单<br/>套件永不付款]
```

每一个箭头都是一道门：`pcb3d gate <stage> --passed --evidence …` 会拒绝缺失的证据文件和越阶段操作，
而 EDA 的 `ok:true` 从不被当作任何事情的证明。

---

## 为什么做这个

Agent 会写代码，但硬件多了三样代码没有的东西：**外部工具链**（必须用程序驱动的 EDA）、
**物理后果**（一根接错的网、0.1 mm 的间距不足，都是要花钱重打的板子）、**没有单元测试**
（正确性只能靠证据证明，不能靠口头断言）。pcb3d-agent 正是围绕这三点构建的：

| 原则 | 套件如何实现 |
|---|---|
| **脚本化 EDA，不靠截图** | `tools/lceda` 把 LCEDA/EasyEDA Pro 的 CLI（`open` / `invoke` / `doc api`）封装成 39 个带类型的命令：JSON 信封、会话持久化、单位处理、等待屏障、重试——Node 零依赖。每一条行为都在真实客户端（4.1.148）上验证过，坑都写进了文档。 |
| **带证据的阶段门** | `.pcb3d/state.json` 里的 12 个阶段。`pcb3d gate <stage> --passed --evidence …` 会拒绝不存在的证据文件和越阶段的操作。EDA CLI 的 `ok:true` 从不被当作成功。 |
| **独立校验** | `tools/verify` **不依赖 EDA** 重新读取 Gerber/Excellon、BOM、CPL 和网表：外框闭合、最小线宽/钻孔、过孔环宽、铜皮与孔到板边、LCSC 料号、Basic/Extended 分类、网表与规格期望网表对比、陈旧导出检测。9 个门，31 个测试。 |
| **独立评审** | `design-review` 由与作者**不同**的 Agent 会话执行，重新推导数据，输出 P0/P1/P2 报告和 `pass｜fail｜blocked` 结论。 |
| **PCB → 外壳零重复录入** | `board.json`（外框、孔、器件、高度、连接器、叠层）直接从 PCB 生成；`build123d` 构建参数化外壳；用真实 PCB STEP 做布尔干涉检查；trimesh 检查可打印性；OpenSCAD 渲染预览图。 |
| **Agent 原生打包** | Skill 遵循 [Agent Skills](https://agentskills.io) 标准（6 字段 frontmatter、≤ 500 行），安装到 `.agents/skills` + `.claude/skills`；8 家 Agent 的 MCP 配置；Antigravity 规则；斜杠命令；Claude Code / ZCode 插件清单；一份所有 Agent 都会读的 `AGENTS.md`。 |

## 你会得到什么

```
pcb3d-agent/
├── skills/          9 个 Agent-Skills 标准 skill（英文撰写，附中英术语表）
│   hw-workflow        阶段门控流水线、交接协议、何时停下来问人
│   lceda-cli          驱动 LCEDA/EasyEDA Pro：会话、单位、命令、错误码、自定义 worker、已知坑
│   schematic-design   功能块拆分、嘉立创选型（精确 LCSC 查询）、连线、DRC 处理、网表证明
│   pcb-layout-routing 叠层、布局、布线、铺铜、DRC 策略、安装孔
│   design-review      原理图 + PCB 的独立对抗式评审（P0/P1/P2、结论）
│   fab-jlcpcb         Gerber/BOM/CPL 导出、JLC 工艺规则、DFM 检查、FABRICATION.md（付款前停止）
│   board-interface    board.json + PCB STEP + 高度覆盖文件
│   enclosure-design   build123d 参数化 box_lid / clamshell / open_frame，装配与网格检查
│   3d-print-dfm       FDM 规则、可打印性检查、切片检查、PRINT.md
├── kit/             初始化时复制到你的项目 .pcb3d/kit/
│   tools/lceda/       Node ≥ 20，零依赖：39 个命令
│   tools/verify/      Python 标准库：bom、cpl、gerber（含过孔环宽）、netlist、jlc_lint、fab_package、cross_check、run_all（31 个测试）
│   tools/enclosure/   build123d 库 + build / check_fit / check_mesh / render / validate_board / slice_check
│   tools/calc/        线宽、过孔、分压、RC、LED 限流、限流电阻（标准库）
│   rules/             jlc-capabilities.yaml、fdm-defaults.yaml、design-rules-defaults.yaml
│   recipes/           10 个声明式电路块（去耦、LDO、USB-C CC、I²C 上拉、SWD……）
├── cli/             `pcb3d` — doctor / init / sync / status / gate / verify（Node ≥ 20，零依赖）
├── adapters/        各 Agent 的 MCP 配置、Antigravity 规则、8 个斜杠命令
├── templates/       AGENTS.md、CLAUDE.md、README、docs/spec.md、.gitignore
├── examples/blink/  用套件端到端做出来的黄金样例（见下）
└── docs/CONTRACTS.md 所有命令行与 JSON 形状的唯一事实来源
```

## 快速开始

### 前置条件

| 工具 | 用途 | 安装 |
|---|---|---|
| Node.js ≥ 20 | CLI + EDA 桥接 | <https://nodejs.org> |
| **嘉立创EDA专业版**（LCEDA Pro）或 **EasyEDA Pro** 国际版 ≥ 4.1.70 | 原理图、PCB、导出 | <https://pro.lceda.cn> —— 桌面客户端自带 CLI（`lceda-pro` / `easyeda-pro`）；不在 `PATH` 时设置 `LCEDA_EXE` |
| [uv](https://docs.astral.sh/uv/) | Python 3.12 + build123d/trimesh（首次 `verify`/`build` 时自动安装） | `winget install astral-sh.uv` · `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| OpenSCAD（可选） | 外壳 PNG 渲染 | `winget install openscad` · `brew install openscad` |
| 切片器 CLI（可选） | `slice_check.py` 可打印性检查 | PrusaSlicer / OrcaSlicer / Bambu Studio |

本地 `.eprj3` 工程**无头运行、无需登录**；在线工程和部分库功能需要在客户端登录。

### 1 — 初始化项目

```bash
git clone https://github.com/StanleyChanH/pcb3d-agent.git
cd pcb3d-agent
node cli/index.mjs init ../my-board --name my-board      # 或在已有目录里：node cli/index.mjs init --here
```

会生成 `AGENTS.md`、`.agents/skills/*` + `.claude/skills/*`（全部 9 个 skill）、每个检测到的 Agent 的 MCP 配置、
`.pcb3d/`（状态、证据、kit 副本、清单）、`docs/spec.md`、`hardware/{eda,exports,fab}`、`enclosure/`。
运行 `node cli/index.mjs doctor` 检查工具链。

> npm 包 `pcb3d` 发布后即可 `npx pcb3d@latest init`；在此之前请从克隆目录运行 CLI。
> Claude Code / ZCode 用户也可以把仓库作为插件市场添加（`.claude-plugin/marketplace.json`）。

### 2 — 把任务交给 Agent

在 Agent 里打开项目目录，例如：

> 设计一个 USB-C 供电的 LED 指示灯，30×20 mm，带一个 3D 打印外壳。按 hw-workflow skill 来。

Agent 加载 `hw-workflow`（由 `AGENTS.md` 引导），逐阶段推进，只在真正需要你决定的地方停下来
（接口有歧义、Extended 料、破坏性操作、下单）。

```bash
node cli/index.mjs status        # 进度、证据健康度、下一个阶段
```

### 3 — 走完各个阶段

| # | 阶段 | 负责 skill | 必须存在的证据 |
|---|---|---|---|
| 1 | `spec` | hw-workflow + 你 | `docs/spec.md`、`docs/spec-nets.json`（设计**必须**具备的网） |
| 2 | `schematic` | schematic-design | `.pcb3d/evidence/sch-drc.json`（0 错误）、`hardware/exports/netlist.net`（与期望网表一致） |
| 3 | `schematic-review` | design-review（另一会话） | `docs/review/schematic-review.md` 结论 `pass` |
| 4 | `pcb-placement` | pcb-layout-routing | `pcb-drc.json`（无器件在板框外）、`pcb.png` |
| 5 | `pcb-routing` | pcb-layout-routing | `pcb-drc.json`（全部网络布通、铺铜已重建） |
| 6 | `pcb-drc` | design-review | `gate.passed === true` + `docs/review/pcb-review.md` |
| 7 | `fab-export` | fab-jlcpcb | `<name>_Gerber.zip`、`_BOM.xlsx`、`_CPL.xlsx`、`FABRICATION.md` |
| 8 | `fab-verify` | fab-jlcpcb | `.pcb3d/evidence/verify-report.json` → `ok: true`（9 个独立门） |
| 9 | `board-interface` | board-interface | `enclosure/board.json`、PCB STEP |
| 10 | `enclosure-design` | enclosure-design | `enclosure/design.yaml`、`build/*.step`、`manifest.json` |
| 11 | `enclosure-verify` | enclosure-design | `checks/fit.json`（0 mm³ 干涉）、`checks/mesh.json`（水密） |
| 12 | `print-package` | 3d-print-dfm | `enclosure/PRINT.md` |

Agent 运行的命令全部是项目相对路径，且都写在 [`docs/CONTRACTS.md`](docs/CONTRACTS.md) 里——运行时不会凭空发明：

```bash
node .pcb3d/kit/tools/lceda/lceda.mjs project create --name my-board --dir hardware/eda
node .pcb3d/kit/tools/lceda/lceda.mjs part lookup --lcsc C21190
node .pcb3d/kit/tools/lceda/lceda.mjs sch place --lcsc C21190 --designator R1 --x 600 --y 400
node .pcb3d/kit/tools/lceda/lceda.mjs sch drc --heal --out .pcb3d/evidence/sch-drc.json
node .pcb3d/kit/tools/lceda/lceda.mjs pcb outline --rect 50.8,50.8,30,20 --unit mm
node .pcb3d/kit/tools/lceda/lceda.mjs pcb autoroute --nets GND,CC1,CC2,LED_A
node .pcb3d/kit/tools/lceda/lceda.mjs export --what gerber,bom,cpl,step,pdf --out hardware/fab
node .pcb3d/kit/tools/lceda/lceda.mjs board-json --out enclosure/board.json --step-rel hardware/exports/my-board.step
uv run --project .pcb3d/kit python .pcb3d/kit/tools/enclosure/build.py --board enclosure/board.json --design enclosure/design.yaml --out enclosure/build
node cli/index.mjs verify          # 9 个门，自动更新 fab-verify
```

### 4 — 交接

你拿到 EDA 工程、生产文件包和校验过的外壳，以及一份报告：所有被接受的警告、精确的嘉立创下单参数。
**套件永远不下单、不付款。**

## 黄金样例 — `examples/blink`

一个 USB-C 供电 LED 指示灯（5.1 kΩ CC 下拉、1 kΩ + 红色 0603 LED、30 × 20 mm、两层板），
完全通过套件在真实的 LCEDA Pro 4.1.148 客户端上做出：

| 产物 | 结果 |
|---|---|
| 原理图 DRC | 0 错误；6 个 `CHECKFLOATPIN` 警告来自未使用的 USB 数据脚（规格中已说明） |
| 网表 vs `docs/spec-nets.json` | 完全一致，5 个网络，`allow_extra_nets: false` |
| PCB DRC | 严格通过，0 违规，0 个器件在板框外；独立评审抓到一个原生检查不报的问题——过孔环宽 0.15 mm（低于 JLC 的 0.18 mm）→ 已修到 0.25 mm，并为此新增了一道门 |
| Gerber（独立解析） | 29.997 × 19.99 mm，外框闭合，最小线宽 0.254 mm，环宽 ≥ 0.25 mm，钻孔 0.305 / 0.6 / 0.7 / 3.2 mm，双面 GND 铺铜，铜皮距板边 ≥ 0.406 mm |
| BOM / CPL | 4 行（3 个 Basic、1 个 Extended 连接器），全部器件有坐标 |
| 外壳 | box_lid，35 × 25 × 14.5 mm 本体 + 盖；与真实 PCB STEP **0 mm³ 干涉**；最小间隙 0.675 mm；4/4 孔位对齐；两个零件均水密 |
| 校验报告 | `ok: true` —— 9 个门全绿 |

打开 [`examples/blink/`](examples/blink/README.md) 查看全部证据文件、STEP/STL、渲染图和评审报告。

## 支持的 Agent

| Agent | Skill | MCP | 其他 |
|---|---|---|---|
| Claude Code | `.claude/skills` + `.agents/skills` | `.mcp.json` | `CLAUDE.md` → `@AGENTS.md`，插件市场 |
| Codex CLI | `.agents/skills` | `.codex/config.toml` | `AGENTS.md` |
| Antigravity | `.agents/skills` | `.agents/mcp_config.json` | `.agents/rules/*.md`（带 `trigger:` frontmatter） |
| ZCode | `.agents/skills` | `.zcode/config.json` | `.zcode-plugin/plugin.json` |
| Cursor | `.agents/skills` | `.cursor/mcp.json` | |
| Gemini CLI | `.agents/skills` | `.gemini/settings.json` | |
| GitHub Copilot / VS Code | `.agents/skills` | `.vscode/mcp.json` | |
| OpenCode | `.agents/skills` | `opencode.json` | |

`pcb3d init --agents claude-code,codex` 可限定生成范围；共享的 `.agents/skills/` 根目录一次覆盖 50+ Agent。
Skill 是纯 Markdown，任何能读文件、跑 shell 的 Agent 都能用——MCP 是可选项
（LCEDA 的 MCP 服务只暴露 help / discover / call 三个泛化工具；CLI 才是可复现的路径）。

## 坦诚的限制

* 在 **LCEDA Pro 4.1.148（Windows）** 上验证；EasyEDA Pro 国际版和 macOS/Linux 走同一套 CLI 桥接，但尚未端到端跑过。
  客户端版本间的 API 漂移是主要风险——套件在运行时发现签名，并把每一条验证过的行为记录在
  `skills/lceda-cli/references/pitfalls.md`。
* 器件高度优先取库属性，没有则用启发式；`board-interface` 的 overlay 用来修正它们。装配检查用的是
  **真实 PCB STEP**，所以检查质量取决于 EDA 里绑定的 3D 模型。
* 固件、仿真、多板/拼板流程不在 v0.1 范围内（见路线图）。
* 与嘉立创 / JLCPCB / EasyEDA 无隶属关系。`kit/rules/*.yaml` 中的工艺数字都带来源链接和核对日期——下单前请再确认。
* 套件负责准备文件和证据；**下单、付款、确认 Gerber 预览是人的工作**，这是刻意设计。

## 路线图

- **v0.2** —— 语义化 MCP 服务（带类型的工具替代泛化的 3 工具桥接）、KiCad 导出路径、更多 recipes
  （USB-PD、RS-485、CAN、电池充电）、拼板助手、LCSC 库存/价格缓存。
- **v1.0** —— 固件脚手架（Zephyr / PlatformIO / ESP-IDF）、回放录制 EDA 会话的 CI 夹具、macOS/Linux 验证、多板工程。
- 之后 —— 仿真（ngspice）钩子、成本估算、其他外壳工艺（CNC、钣金）。

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。CI 会跑：

```bash
npm test && npm run lint:skills
python -m unittest kit.tools.verify.test_verify kit.tools.calc.test_calc kit.tools.enclosure.test_validate_board
uv sync --project kit && uv run --project kit python kit/tools/verify/run_all.py --project examples/blink
```

改契约的顺序：先改 `docs/CONTRACTS.md`，再改工具，最后改 skill。

## 作者

**StanleyChanH** — [GitHub](https://github.com/StanleyChanH)，专注 Claude Code Skill、MCP 与自托管 AI。
欢迎按 [CONTRIBUTING.md](CONTRIBUTING.md) 参与；契约变更永远从 [`docs/CONTRACTS.md`](docs/CONTRACTS.md) 开始。
如果这套件帮你省了一次打板，一个 ⭐ 是让更多人看到它的最便宜的方式。

## 许可证

Apache-2.0 —— 见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)。
