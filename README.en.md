# EVEING MV Studio

English | [中文](README.md)

A Codex skill for planning and producing music videos for girl groups, boy groups, other artist groups, nightclub openings, and DJ / MC appearances. Use it for the full workflow or individual stages: asset intake, music analysis, storyboarding, video generation, editing, graphics and review.

This is an instruction package for a skill-compatible assistant, not a standalone video generator. It does not install ComfyUI, MiniMax H3, Python dependencies or face models. Available capabilities depend on your tools, hardware, models and permissions.

## Ask Codex to install

Copy and send this prompt to your Codex:

```text
Please install the EVEING MV Studio skill from:
https://github.com/eveing-stack/eveing-mv-studio

First read the repository README and SKILL.md and determine my Codex skills
folder. Install the complete skill in an eveing-mv-studio folder there.
If that folder already exists, inspect it and tell me before changing it;
do not overwrite it without my permission. Verify the installed folder and
SKILL.md, then explain how to invoke it in a new session. Do not automatically
start video generation. Check the script dependencies and install missing
ones in an isolated virtual environment. Explain the YuNet and SFace license
considerations first; if authorization is uncertain, wait for my confirmation.
Then obtain the models from the official OpenCV Zoo, verify their SHA-256
hashes and place them in assets/face/. Do not modify an existing ComfyUI or
another project's Python environment.
```

After installation, start a new Codex session and try:

```text
Use $eveing-mv-studio to review my materials and storyboard a group music
video. Do not generate video yet.
```

## Manual installation

Copy the complete repository folder to the skills directory and name it `eveing-mv-studio`:

- Windows: `%USERPROFILE%\.codex\skills\eveing-mv-studio`
- macOS / Linux: `~/.codex/skills/eveing-mv-studio`
- If `CODEX_HOME` is set, use `skills/eveing-mv-studio` under that directory.

Start a new Codex session. In supported interfaces, select the skill by typing `$`, or mention `$eveing-mv-studio` in your request. Codex may also select it automatically for a matching task. See the [usage guide](USAGE.en.md) and [OpenAI skills documentation](https://learn.chatgpt.com/docs/build-skills).

## Quick start

```text
Use $eveing-mv-studio to review the artist photos, music and reference video
in this project and create a 40-second vertical opening-video storyboard.
Do not generate video or upload the assets yet.
```

For a finished video, specify source and output paths, duration, aspect ratio, available tools and budget. Include the cast, music segment and upload restrictions when relevant. Supplying assets does not itself authorize public release, additional charges or external uploads.

## Dependencies and model sizes

The following are approximate download sizes in decimal MB; installed disk usage is larger and depends on the platform, versions and caches:

| Item | Example download size |
|---|---:|
| Five Python dependency wheels, Windows x64 / Python 3.12 | 136.8 MB |
| Optional YuNet face detection model | 0.23 MB |
| Optional SFace face recognition model | 38.70 MB |
| Wheels and both models together | 175.7 MB |

The wheel example uses NumPy 2.3.5, Pillow 13.0.0, PyAV 19.1.0, opencv-python-headless 5.1.0.95 and imageio-ffmpeg 0.8.2. It excludes Python itself, caches, ComfyUI, MiniMax H3 and video generation models. Check actual requirements for the current environment before installing.

See [third-party information](THIRD_PARTY.md) for model sources, hashes and license considerations. SFace authorization, especially commercial use, remains subject to upstream questions; review the terms and decide before use. Manual comparison is available without the models. Screening is not proof of identity or a guarantee of likeness.

## Requirements and limitations

Planning can use whatever tools are available. The original environment recorded Python 3.12, NumPy 2.3.5, Pillow 13.0.0, PyAV 19.1.0, opencv-python-headless 5.1.0.95 and imageio-ffmpeg 0.8.2. The open-source copy has not been fully compatibility-tested. The detailed production references and Windows PowerShell examples are currently in Chinese.

Video generation requires a separately configured, compatible ComfyUI installation, MiniMax H3 model and nodes; the included JSON is an example, not a compatibility guarantee. Face-screening ONNX weights are not bundled. See [third-party components](THIRD_PARTY.md); manual visual comparison remains available without the models. Verify likeness, music rights and actual venue playback for each project.

## Files and license

`SKILL.md` is the entry point, `references/` contains workflow guides, `scripts/` contains helpers, `assets/` contains the workflow example and third-party license texts, and `agents/` contains interface metadata.

Original project content is provided under the [MIT license](LICENSE); third-party components are subject to their own terms. See [THIRD_PARTY.md](THIRD_PARTY.md).