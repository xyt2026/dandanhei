# 蛋蛋黑桌宠（2D 版）

<p align="center">
  <img src="assets/rabbit.png" width="230" alt="蛋蛋黑">
</p>

一只住在 Windows 桌面上的 2D 小桌宠：用贴图与帧动画实现蹦跳、转圈、比心、打盹等动作，会陪你专注、提醒你休息，还能打开「小窝」换装、喂小饼干和查看陪伴记录。

> 公开版说明：本仓库已移除全部台词 / 语录文本与预渲染气泡图，程序内相关文本以「……」占位。想要自己的台词，可以在 `data/lines.txt` 中每行写一句，程序会自动读取。

## 功能特性

- 18 套换装：3 套 2D 帧动画造型 + 14 套纯贴图造型 + 1 套蛋仔派对联动造型，支持自动换装
- 桌面互动：摸摸头、喂小饼干、拖动并吸附屏幕边缘或任务栏、点击窗口时气泡会跟着避让
- 专注计时：25 分钟专注模式，到点提醒休息
- 轻量心情：平静、开心、害羞、认真、好奇、困倦，会影响主动动作与状态
- 主动互动：偶尔主动冒泡、递小饼干、在桌面蹦跳巡游
- 小窝窗口：查看陪伴天数与互动统计、换装、设置各项开关
- Codex 本地联动（可选）：只读本机 Codex 会话日志来判断任务状态，不联网、不记录提示词与回复

## 运行

环境：Windows 10 / 11，Python 3.12

```bash
pip install -r requirements.txt
python main.py
```

运行后桌宠会出现在桌面右下角，右键桌宠可以打开菜单。

## 打包为 exe

```bash
pip install pyinstaller
py -3.12 -m PyInstaller --noconfirm 蛋蛋黑桌宠.spec
```

打包产物在 `dist/蛋蛋黑桌宠/`，需要把 `assets/` 放到 `dist/蛋蛋黑桌宠/_internal/assets/`、`data/` 放到 `dist/蛋蛋黑桌宠/_internal/data/` 下（PyInstaller 不会自动复制这两个目录）。

## 目录结构

```
dandanhei/
├─ main.py                桌宠主窗口：状态机、动画、气泡、右键菜单
├─ pet_core.py            台词本读取与陪伴数据
├─ home_window.py         「蛋蛋黑的小窝」窗口
├─ offline.py             本地 Codex 状态联动
├─ make_cookie_assets.py  小饼干相关素材生成脚本
├─ egg.ico                程序图标
├─ 蛋蛋黑桌宠.spec        PyInstaller 打包配置
├─ assets/                角色素材、动作帧、贴图换装、粒子与小饼干素材
└─ data/                  台词与回忆文本目录（公开版为空，可自行添加）
```

## 自行添加台词

在 `data/` 下新建以下文件（UTF-8 编码）：

- `lines.txt`：每行一句日常气泡台词
- `memories.txt`：每行 `标题|内容`，会显示在小窝的回忆录里
- `special_days.txt`：每行 `月-日|内容`，到那天启动时会显示

## 说明

- 角色形象与素材版权归作者所有，仅供学习交流。
- 仓库内的动作帧图片已压缩为 420 像素高度、调色板 PNG，程序运行时本来就是按 420 像素高度缩放显示，效果一致。
- 小窝里的陪伴数据存在程序同目录的 `egg_state.json`，升级时注意保留。
