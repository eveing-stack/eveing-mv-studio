# EVEING MV Studio

[English](README.en.md) | 中文

一个面向 Codex 的 MV 制作 Skill，适合女团、男团、其他艺人组合、酒吧开场片和 DJ / MC 出场片。它支持素材整理、音乐分析、分镜、镜头制作、剪辑包装及验收，也可只执行其中一部分。

它是供 Codex 等支持 Skill 的助手读取的工作流程，不是独立的成片软件。安装不会自动安装 ComfyUI、MiniMax H3、Python 依赖或人脸模型。实际能力取决于可用工具、模型、算力与授权。

## 让 Codex 帮你安装

复制下面这段话，发送给你的 Codex：

```text
请帮我安装 EVEING MV Studio Skill：
https://github.com/eveing-stack/eveing-mv-studio

请先查看仓库的 README 和 SKILL.md，确认我的 Codex 技能目录；
然后把完整的 Skill 安装到该目录下的 eveing-mv-studio 文件夹。
如果同名目录已存在，请先检查并告诉我，未经我同意不要覆盖。
安装完成后检查目录和 SKILL.md，并告诉我如何在新会话中调用。
请检查运行脚本所需依赖，在独立虚拟环境中安装缺失的依赖；
从 OpenCV Zoo 官方来源下载 YuNet 和 SFace 人脸模型，核对 SHA-256，
放入技能目录 assets/face/。请先说明模型许可及商业使用限制；
如授权不明确，说明情况并等我确认后再下载。不要启动视频生成，
也不要修改已有 ComfyUI 或其他项目的 Python 环境。
```

安装完成后，启动新的 Codex 会话，发送例如：

```text
使用 $eveing-mv-studio，先查看我的素材，帮我规划一支男团或女团 MV 的分镜，暂时不要生成视频。
```

## 手动安装到 Codex

将本目录完整复制到技能目录，并命名为 `eveing-mv-studio`：

- Windows：`%USERPROFILE%\.codex\skills\eveing-mv-studio`
- macOS / Linux：`~/.codex/skills/eveing-mv-studio`
- 设置了 `CODEX_HOME` 时，使用该目录下的 `skills/eveing-mv-studio`。

安装后启动新的 Codex 会话。在支持的界面输入 `$` 选择 Skill，或直接在请求中写 `$eveing-mv-studio`。匹配任务时 Codex 也可能自动选择。参见 [使用规范](USAGE.md) 和 [OpenAI 技能说明](https://learn.chatgpt.com/docs/build-skills)。

## 快速开始

```text
使用 $eveing-mv-studio，先检查项目中的成员照片、音乐和参考视频，
给我制作一份 40 秒的男团开场片分镜，先不要生成视频。
```

制作成片时请说明素材与输出路径、画幅、时长、工具及预算；如有音乐截段、成员名单或上传限制，也请说明。提供素材本身不自动授权公开发布、额外付费或上传外部服务。

## 依赖与模型占用

本技能包很小，但脚本依赖和可选人脸模型需要另外下载：

| 内容 | 参考下载大小 | 说明 |
|---|---:|---|
| Python 脚本依赖 | 约 136.8 MB | Windows 64 位、Python 3.12、下列原环境版本的 wheel 合计；不含 Python 本体。 |
| YuNet 人脸检测模型 | 约 0.23 MB | 可选，用于本地人脸检测。 |
| SFace 人脸识别模型 | 约 38.70 MB | 可选，用于本地相似度筛查。 |
| 依赖和两个人脸模型合计 | 约 175.7 MB | 首次下载参考值；不含缓存、解压文件、Python、ComfyUI 和视频生成模型。 |

依赖版本参考：NumPy 2.3.5、Pillow 13.0.0、PyAV 19.1.0、opencv-python-headless 5.1.0.95、imageio-ffmpeg 0.8.2。包的版本、操作系统、架构及已有缓存会影响实际下载量；安装解压后的磁盘占用通常更大，Codex 应在安装前按当前环境检查。表中 MB 按十进制计算。技能的详细参考脚本主要面向 Windows，本开源副本尚未完整测试所有环境。

人脸模型来源、准确大小与校验值见 [第三方说明](THIRD_PARTY.md)。SFace 的权重授权仍存在上游讨论，尤其是商业使用；请先核实并自行决定是否使用。不使用模型时可进行人工对照。人脸筛查不能证明身份或保证生成结果与本人完全一致。

ComfyUI、MiniMax H3 视频生成模型及其节点不包含在上述数字中，大小随具体版本变化，需另行核对。安装依赖和人脸模型不等于已经配置好视频生成环境。

## 环境与限制

基础规划可按实际工具开展。原环境记录的脚本依赖组合为 Python 3.12、NumPy 2.3.5、Pillow 13.0.0、PyAV 19.1.0、opencv-python-headless 5.1.0.95、imageio-ffmpeg 0.8.2；本开源副本尚未完成完整兼容性测试。参考 [建档与分镜](references/directing.md) 配置独立环境。

生成视频需要自行配置兼容的 ComfyUI、MiniMax H3、节点及模型。附带的 JSON 是示例，不保证兼容所有安装，见 [H3 指南](references/h3.md)。自动人脸筛查的 ONNX 模型不随本仓库分发，见 [第三方说明](THIRD_PARTY.md)；不配置时可以人工对照。

文档中的命令主要针对 Windows PowerShell，其他系统需自行适配。人物相似度、音乐授权和现场屏幕播放需要针对实际项目核验。

## 目录

`SKILL.md` 是入口；`references/` 是制作指南；`scripts/` 是辅助脚本；`assets/` 保存工作流模板和第三方许可文件；`agents/` 提供界面信息。

本项目自有内容采用 MIT 许可证；第三方内容遵循各自条款。见 [LICENSE](LICENSE) 和 [第三方说明](THIRD_PARTY.md)。
