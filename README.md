# AI-LCEDA

**面向嘉立创EDA的AI硬件自主开发智能体**

> 从一句产品构想出发，自主完成需求拆解、器件选型、原理图、PCB、BOM、制造文件生成与增量改版，并重新执行电气、可制造性和关键指标验证。

`#嘉立创EDA AI生态热身赛`

## 项目目标

用户只需要描述产品需求，例如：

> 做一块 USB-C 供电的 ESP32-S3 环境采集板，带温湿度传感器和 RS485，尺寸 60×40mm，四层板，BOM 成本控制在 80 元以内。

AI-LCEDA 的最终目标是在嘉立创 EDA 专业版中生成原生可编辑工程，并交付：

- `.eprj3` 原生工程
- 原理图和 PCB
- BOM 与可采购器件信息
- Gerber、钻孔、贴片坐标等制造文件
- ERC、DRC、DFM、电源预算及成本检查报告
- 用户追加需求后的增量改版、差异记录和复验结果

## 当前阶段

项目目前处于**立项与工程骨架阶段**。本仓库先建立真实、连续的开发记录，不将尚未运行的能力描述成已经完成。

| 能力 | 当前状态 |
| --- | --- |
| 赛事题目与项目范围 | 已确定 |
| 多模型抽象与嘉立创 EDA CLI 集成设计 | 已完成架构设计 |
| 环境诊断 CLI | 已实现 |
| 本地 Web 工作台与项目登记 | 已实现 |
| DeepSeek 客户端与 BuildPlan 规划器 | 已实现，待本地配置 API Key 后实测 |
| 嘉立创 EDA CLI 安全适配器 | 已实现，真实环境检测通过 |
| 项目状态机、规格与计划落盘 | 已实现 |
| 555 呼吸灯参考模块与确定性网表 | 已实现 |
| 真实 `.eprj3` 原理图与客户端 DRC | 已实现，0 错误 |
| 40×25mm 双层 PCB 与客户端自动布线 | 已实现，嘉立创 DRC 0 违规 |
| PCB 2D / 3D 真实预览 | 已实现 |
| BOM、Gerber、坐标等制造文件 | 开发中 |
| 三个端到端验收案例 | 已定义，待接入真实运行 |
| 自动生成原生 `.eprj3` | 开发中 |
| 锁定约束增量改版 | 开发中 |

## 核心技术原则

1. **原生可编辑**：交付嘉立创 EDA `.eprj3` 工程，不只生成图片、网表或不可维护的脚本文本。
2. **确定执行**：模型负责规划、解释和修改决策；嘉立创 EDA CLI、规则引擎和验证工具负责真实操作与判定。
3. **约束可锁定**：主控型号、板框、安装孔、接口位置、层叠、器件禁用项等必须可机器校验。
4. **事务式改版**：每次修改先生成变更集和影响分析，再局部执行，并保留回滚点。
5. **结果可核验**：ERC、DRC、DFM、BOM 可采购性和制造文件必须由真实工具重新验证。
6. **模型可替换**：首个模型使用 DeepSeek；其他厂商只有在同一作品版本、同一组样例实际验证通过后才计入兼容清单。

## 系统架构

```text
自然语言需求
     │
     ▼
需求与约束解析
     │
     ▼
AI-LCEDA 编排智能体
  ├─ 方案与器件选型
  ├─ 锁定约束与影响分析
  ├─ 嘉立创 EDA 操作规划
  ├─ 失败诊断与修复循环
  └─ 验证门禁
     │
     ▼
嘉立创 EDA 专业版 CLI / .eprj3
  ├─ 原理图 Source API
  ├─ PCB 画布接口
  ├─ ERC / DRC / DFM
  └─ BOM / Gerber / STEP 导出
     │
     ▼
可复现工程包与验证报告
```

详细设计见 [docs/architecture.md](docs/architecture.md)。

## 模型策略

项目采用统一的模型提供者接口，但第一阶段只接入 DeepSeek API，优先验证真实工程闭环：

- 云端 API：DeepSeek
- 结果校验：确定性规则、嘉立创 EDA CLI 和可复现测试
- 后续扩展：Qwen、GLM、OpenAI、Anthropic、Google Gemini、Mistral 等
- 本地模型：嵌入式检索、OCR 或开源视觉模型按需要增加

模型名称、版本、测试样例和运行命令将以实际验证结果为准。没有真实运行记录的厂商不会写成“已接入”。

## 开发环境

- Python 3.11+
- Git
- 嘉立创 EDA 专业版桌面客户端，要求 CLI 版本 4.1.70+
- DeepSeek API Key
- 官方 `easyeda-cli-skill`

复制 `.env.example` 为 `.env`，在自己的本地环境中填写密钥。`.env` 已被 Git 忽略。

运行环境诊断：

```powershell
python -m ai_lceda doctor
python -m ai_lceda doctor --json
```

启动本地 Web 工作台：

```powershell
python -m ai_lceda start
```

默认打开 `http://127.0.0.1:8765/`。首页优先播放本地生成的 12 秒 AI 芯片/电路主题循环视频，播放失败时回退到 Canvas 流体与电路脉冲背景。视频可通过 `python scripts/generate_hero_media.py` 重新生成。点击“开始硬件开发”进入制作工作台。工作台目前支持查看环境状态、一句话创建本地项目、保存需求记录和浏览项目；它不会在模型或 EDA 尚未执行时伪造生成结果。

运行当前单元测试：

```powershell
python -m unittest discover -s tests -v
```

检查嘉立创 EDA CLI 桥接：

```powershell
python -m ai_lceda eda-doctor --json
```

对本地项目运行 DeepSeek 规划并生成 `spec.json`、`build-plan.json`：

```powershell
python -m ai_lceda plan <项目ID>
```

对生成结果做电气完整性审阅和修复，并保留 `.previous.json`：

```powershell
python -m ai_lceda review <项目ID>
```

555 呼吸灯原理图交付：

```text
designs/555_breather.design.json
artifacts/555_breather/555_breather.eprj3
artifacts/555_breather/sch/555_Breather/P1.esch2
artifacts/555_breather/pcb/PCB1.epcb2
artifacts/555_breather-build-report.json
artifacts/555_breather-client-drc.json
artifacts/555_breather-previews/pcb.png
artifacts/555_breather-3d.png
```

当前板采用 2 层、40×25mm，完成 26 个封装布局、171 段走线和 9 个过孔。GND
回流由显式铜线完成，未保留未填充的覆铜边框；正式投板前仍应复核电源载流、热和装配。

## 目标验收案例

赛事要求至少提供三个可运行案例。规划中的端到端案例见
[docs/target-acceptance.md](docs/target-acceptance.md)：

1. Type-C 充电、锂电池供电的 555 呼吸灯板
2. ESP32-S3 环境采集控制板
3. 在锁定既有约束的前提下追加 RS485 的增量改版

这些案例只有在真实运行并产出可核验文件后，才会标记为通过。

## 目录结构

```text
ai_lceda/                 环境诊断与后续智能体实现
  integrations/           DeepSeek API 与嘉立创 EDA CLI 适配层
  web/                    本地 Web 工作台静态页面
scripts/                  视频与开发辅助脚本
docs/                     架构、验收标准与开发记录
tests/                    单元测试和后续端到端测试入口
.env.example              本地配置模板
README.md                 中文项目说明
```

后续计划增加：

```text
artifacts/                真实生成的 .eprj3、BOM、制造包与报告
examples/                 三个展示案例的输入与预期结果
integrations/             DeepSeek 与嘉立创 EDA CLI 适配器
```
