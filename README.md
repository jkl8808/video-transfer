# VideoTransfer

一个基于 **PySide6 + FFmpeg** 的跨平台视频转码工作台。

> GitHub: <https://github.com/jkl8808/video-transfer>
> 下载：<https://github.com/jkl8808/video-transfer/releases>由原来的 Windows 版 `VideoTransfer.py` / `configeditor.py` 重写而来，界面、队列、进度反馈和安全性都做了升级，可在 **Windows / Linux / macOS** 上运行。

![转码页](docs/transcode.png)

## 功能

- **视频选择**：自动扫描监控目录，按修改时间排序，显示缩略图、分辨率、时长、大小与音轨数。
- **批量队列**：勾选多个视频依次转码，单个失败不影响其他任务。
- **流程配置**：可视化编辑编码器（Intel QSV / NVIDIA NVENC / CPU x264 / x265）、分辨率、画质、预设、音轨与混音。
- **实时进度**：进度条、速度、剩余时间，日志可在独立窗口查看。
- **安全清理**：默认**不删除**源文件；勾选后也只删除本次转码成功的文件，不再清空整个文件夹。
- **跨平台通知**：Windows 气泡、Linux `notify-send`、macOS 通知中心。
- **快捷方式**：一键为每个流程生成桌面启动图标（`.lnk` / `.desktop` / `.command`）；单个视频直接转码，多个视频弹小选择框。
- **主题**：默认浅色，可在设置里切换深色（重启程序生效），Windows 标题栏会跟随主题。
- **旧配置迁移**：直接使用旧版 `config.json`，启动时自动转换编码器名称、分辨率与路径。

| 输出流程 | 设置 |
| --- | --- |
| ![流程配置](docs/profiles.png) | ![设置](docs/settings.png) |

## Windows 免安装版（exe）

如果不想装 Python，直接下载 Release 里的 **`VideoTransfer-win64.zip`**，解压后使用 **`VideoTransfer.exe`**：

1. 把整个文件夹放到一个**可写**的目录（不要放在 `C:\Program Files`）。
2. 双击 `VideoTransfer.exe`。
3. 首次启动会在 exe 旁边生成 `config.json` 和 `video-transfer.log`。
4. 电脑上仍需有 **FFmpeg**；没有的话在「设置 → FFmpeg 工具」里选择 `ffmpeg.exe` 的路径。

> 单文件 exe 首次启动需要解压，可能需要几秒钟；部分杀毒软件会对 PyInstaller 打包的程序误报，添加信任即可。
> 系统要求：Windows 10/11 64 位（Windows Server 2022 也可以运行）。

## 安装（源码运行）

需要 **Python 3.10+**，以及 **FFmpeg**（`ffprobe` 可选，没有时会自动从 `ffmpeg -i` 解析信息）。

### Windows（推荐）

1. 安装 Python 3.10 或更高版本，安装时勾选 **Add Python to PATH**。
2. 双击项目里的 **`run.bat`**。首次运行会自动创建 `.venv` 并安装 PySide6，之后直接启动。
3. 如果启动失败，双击 **`debug.bat`**，它会把完整报错留在窗口里，方便排查。

> 不要直接双击 `main.py`，也不要把 Linux/macOS 的 `.venv` 一起拷到 Windows；`run.bat` 检测到不匹配的 `.venv` 会自动删除重建。

手动安装（与 `run.bat` 等价）：

```powershell
cd C:\path\to\video-transfer
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

安装 FFmpeg：

- **Windows**：`winget install Gyan.FFmpeg`，或下载后把 `bin` 目录加入 `PATH`
- **macOS**：`brew install ffmpeg`
- **Linux**：`sudo apt install ffmpeg`（或其他发行版对应命令）

如果 FFmpeg 不在 `PATH` 中，在「设置 → FFmpeg 工具」里填写可执行文件的完整路径即可。

## 运行

```bash
python main.py
```

也可以使用脚本：

```bash
./run.sh          # Linux / macOS
run.bat           # Windows（首次自动安装依赖）
debug.bat         # Windows 调试模式，保留报错窗口
```

启动时直接选中某个流程（快捷方式用的就是这个参数）：

```bash
python main.py --profile "1080p低画质"
```

## Windows 常见问题

| 现象 | 处理 |
| --- | --- |
| `ModuleNotFoundError: No module named 'PySide6'` | 依赖没装。双击 `run.bat`，或执行上面的手动安装命令 |
| 双击 `run.bat` 窗口一闪就没 | 用 `debug.bat` 启动，查看完整报错 |
| `DLL load failed while importing QtCore` | 安装 [Microsoft Visual C++ 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe) |
| 无法创建虚拟环境 | 确认 Python 3.10+ 已安装、安装时勾选了 PATH，且当前目录可写 |
| 界面能开但 FFmpeg 显示红点 | 在「设置」里填写 `ffmpeg.exe` 的完整路径，或把 FFmpeg 加入 PATH |

PySide6 需要 **Windows 10 或更高版本**（64 位）。

## 使用

1. 在「设置」里选择监控目录、输出目录，确认 FFmpeg 路径检测为绿色。
2. 回到「转码」页，勾选要处理的视频，在右侧选择输出流程。
3. 点「开始转码」。输出文件命名为 `原文件名_流程名.扩展名`，重名时自动追加 `(1)`。
4. 「完成后删除源文件」默认关闭；开启后会再次确认，并且只删除成功的任务。

## 桌面快捷方式（一键转码）

在「设置」页点「创建桌面快捷方式」，会为每个流程生成一个图标，启动参数是：

```text
VideoTransfer.exe --profile "流程名" --quick
```

双击快捷方式后：

- **监控目录只有 1 个视频**：不打开主界面，直接弹一个紧凑的进度窗开始转码，完成后发系统通知。
- **有多个视频**：弹出一个独立的小选择框（缩略图 + 单选 + 删除勾选 + 开始按钮），选完即转码。
- **没有视频**：提示监控目录为空。

| 多视频选择框 | 紧凑进度窗 |
| --- | --- |
| ![快捷模式选择](docs/quick-select.png) | ![快捷模式进度](docs/quick-progress.png) |

「设置 → 快捷方式启动时，成功转码后删除源文件」控制是否自动清理；默认开启，但**只删除本次成功处理的文件**，失败/取消的会保留。旧版生成的 `.lnk` 指向旧的 `VideoTransfer.py`，需要在设置页重新生成。

## 从旧版迁移

把旧的 `config.json` 覆盖到本目录，启动时会自动迁移：

- `Intel QSV (HEVC/H.265)` 之类的编码器标签 → 内部编码器 ID
- `1080p (1920x1080)` 之类的分辨率标签 → `1080p`
- 非当前系统的 Windows 路径（如 `C:/Users/...`）会回退到默认的 `~/Videos`
- 旧版 `ffmpeg_args` 由界面参数重新生成，`extra_args` 可手动追加

旧的 `Run_track1.lnk` 等快捷方式不再需要，在「设置」中重新生成即可。

## 流程字段

| 字段 | 说明 |
| --- | --- |
| `video` | 是否输出视频轨；关闭则只导出音频 |
| `encoder` | `qsv_h264` / `qsv_hevc` / `nvenc_h264` / `nvenc_hevc` / `libx264` / `libx265` |
| `resolution` | `source` / `1080p` / `2k` / `4k` / `720p`，只缩小不放大 |
| `quality` | 15–35，数值越小画质越高（QSV 的 global_quality / NVENC 的 cq / CPU 的 crf） |
| `preset` | `veryfast` / `fast` / `medium` / `slow`（NVENC 会自动映射为 p1–p6） |
| `audio_tracks` | 需要保留的音轨序号（从 1 开始） |
| `merge_audio` | 多选音轨时是否用 `amix` 混成一条 |
| `ext` | 输出扩展名，如 `mp4` / `m4a` / `mkv` |
| `extra_args` | 追加到 FFmpeg 命令的高级参数 |

## 硬件编码

- **Intel QSV**：需要 Intel 核显与驱动；Linux 上还需要可用的 VA-API/QSV 运行时。
- **NVIDIA NVENC**：需要 NVIDIA 显卡与驱动。
- 没有对应硬件时，请在流程里把编码器改成 **CPU 软压**。仓库自带一个「CPU 软压 1080p」流程作为通用方案。

> 纯音频提取流程使用 `-c:a copy`，要求源音轨是 AAC 等 m4a 兼容编码；如果是 Opus 等编码，请改用 AAC 重新编码。

## 开发

```bash
pip install imageio-ffmpeg      # 仅测试需要，提供便携版 ffmpeg
python -m unittest discover -s tests -v
```

`dev/make_demo.sh` 会生成一组演示视频；`dev/screenshot.py` 和 `dev/screenshot_quick.py` 使用 Qt 的 offscreen 模式渲染界面截图（见 `docs/`）。

### 打包 Windows exe

在 Windows 上双击 `build_exe.bat`，会生成 `dist\VideoTransfer.exe` 并自动跑一次启动自检。

手动命令：

```bat
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name VideoTransfer --icon app.ico --paths . main.py
```

> 本项目提供的 exe 使用 **PySide6 6.8.3（Qt 6.8 LTS）** 打包。如果要在 Windows Server 2022 上自行打包，请先把依赖降到 6.8.3（仅 Python 3.12/3.13 提供该版本）：
> `.venv\Scripts\python.exe -m pip install --force-reinstall PySide6-Essentials==6.8.3`

自检命令（退出码 0 表示能正常启动）：

```bat
VideoTransfer.exe --smoke-test
```

目录结构：

```
video-transfer/
├── main.py                # 启动入口
├── config.json            # 流程与路径配置（首次启动自动生成）
├── app.ico                # Windows 图标
├── run.bat / debug.bat    # Windows 启动 / 调试
├── build_exe.bat          # Windows 打包 exe
├── app/
│   ├── config.py          # 默认值、迁移、读写
│   ├── media.py           # 探测、缩略图、命令拼装、转码线程
│   ├── theme.py           # 深色主题与图标
│   ├── widgets.py         # 卡片、缩略图、视频行、进度卡
│   ├── main_window.py     # 主窗口与侧边栏
│   ├── shortcuts.py       # 跨平台快捷方式
│   ├── notifications.py   # 跨平台通知
│   └── pages/             # 转码 / 流程 / 设置
├── tests/                 # 单元测试与界面端到端测试
└── dev/                   # 演示视频与截图脚本
```

## 与旧版的区别

- 保留「桌面快捷方式 + 预设」的一键流程；单个视频直接转码，多个视频弹出和旧版类似的小选择框。
- 旧版转码成功后会删除监控目录里的**所有**视频；新版只删除本次成功处理的文件。
- 旧版 `test.py` 的进度窗口只是原型；新版已接入真实进度、速度与剩余时间。
- 旧版依赖 `powershell`、`CREATE_NO_WINDOW` 和 `.lnk`，只能在 Windows 运行；新版全部做了平台判断。
- 配置编辑器与转码器合并为一个程序，不再需要单独的 `configeditor.py`。
