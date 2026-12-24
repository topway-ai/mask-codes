# 录屏验证码自动打码

手机录屏里弹出登录验证码时，这个脚本会自动用纯黑块把它遮住。模型在你自己的电脑上跑，录屏不会上传。

同样是 6 位数的快递取件码，实测没有被遮，因为判断的是通知内容，不是数字位数。判断用的是商汤开源的 4B 模型 [SenseNova Decision](https://github.com/OpenSenseNova/SenseNova-Decision)。

## 需要什么

- 苹果芯片的 Mac，16 GB 内存可以跑
- 约 10 GB 硬盘空间，模型文件占 9.1 GB
- [Homebrew](https://brew.sh/zh-cn/) 和苹果命令行开发工具（`xcode-select --install`）

## 安装

```sh
brew install ffmpeg uv
git clone https://github.com/topway-ai/mask-codes.git
cd mask-codes
git clone --depth 1 https://github.com/OpenSenseNova/SenseNova-Decision.git
cd SenseNova-Decision
uv venv --python 3.12
uv pip install -r requirements.txt
curl -L -o model_gguf/model.gguf https://huggingface.co/sensenova/SenseNova-Decision-4B-GGUF/resolve/main/model.gguf
cd ..
```

## 使用

在 `mask-codes` 文件夹里运行：

```sh
python3 mask_codes.py 录屏.mp4
```

打好码的视频会存成 `录屏-打码.mp4`，原文件不动。第一次运行要先编译几分钟。

模型仓库放在别处时，加上 `--model 文件夹路径`。

## 它怎么工作

1. 每 0.2 秒截一张屏幕顶部。
2. 模型判断这张图里是登录验证码、其他通知，还是没有通知。
3. 判断为登录验证码的时间段，把屏幕顶部 18% 用纯黑块盖住，前后各多遮 0.2 秒。

早先的版本用的是马赛克。实测 GPT-6.3 Astra 拿到一张同款短信的截图后，能从马赛克视频里还原出完整的 6 位验证码，所以改成了纯黑块。用过旧版的请更新，旧版打过码的视频也别再公开。

## 要注意

- 只支持竖屏手机录屏，只检查屏幕顶部。短信页面里、锁屏中间的验证码遮不到。
- 出现时间短于 0.2 秒的验证码可能漏掉。
- 速度慢，M1 MacBook Air 处理 23 秒的录屏，两遍分别用了 6 分钟和 9 分钟。
- 目前只在 iPhone 模拟器的录屏上测过。发布前请自己再看一遍。

## 许可

脚本用 MIT 许可。模型是商汤的，用 Apache-2.0 许可，要单独下载。
