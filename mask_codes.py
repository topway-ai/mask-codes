#!/usr/bin/env python3
"""给竖屏手机录屏里弹出的登录验证码自动打码，全程在本机运行。

用法：python3 mask_codes.py 录屏.mp4
"""
import argparse
import base64
import json
import struct
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

TOP = 0.18  # 检查和打码的范围：画面顶部 18%，通知横幅在这里弹出
GAP = 0.2  # 每隔多少秒看一张

STATE = "这是手机屏幕顶部的截图。"
QUESTION = {
    "type": "choice",
    "instructions": "这张图里有什么类型的通知？根据文字内容分类，不要仅凭数字的位数判断。",
    "criteria": {
        "login": "用于登录或身份验证的验证码",
        "other": "其他通知，例如取件码、会议号或订单号",
        "none": "没有通知",
    },
}


def frame_rate(video):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=r_frame_rate", "-of", "csv=p=0", str(video)],
        check=True, capture_output=True, text=True,
    ).stdout
    return min(Fraction(out.strip().strip(",")), Fraction(60))


def extract(video, rate, step, folder):
    """每 step 帧截一张屏幕顶部，返回图片路径。"""
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-vf",
         f"fps={rate},select='not(mod(n,{step}))',crop=iw:trunc(ih*{TOP}/2)*2:0:0,scale=544:-2",
         "-fps_mode", "passthrough", f"{folder}/%06d.png"],
        check=True,
    )
    shots = sorted(Path(folder).glob("*.png"))
    width, height = struct.unpack(">II", shots[0].read_bytes()[16:24])
    if height < width * TOP:
        sys.exit("这是横屏视频，目前只支持竖屏手机录屏。")
    return shots


def classify(shots, repo):
    """逐张问模型，返回每张截图是不是登录验证码。"""
    worker = subprocess.Popen(
        [str(repo / "run.sh"), "--worker"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    )
    if not worker.stdout.readline():
        sys.exit("模型没有启动，原因见上面的输出。")
    found = []
    for index, shot in enumerate(shots, 1):
        image = "data:image/png;base64," + base64.b64encode(shot.read_bytes()).decode()
        request = {"images": [image], "state": STATE, "questions": {"alert": QUESTION}}
        worker.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        worker.stdin.flush()
        reply = json.loads(worker.stdout.readline())
        if "error" in reply:
            sys.exit(f"模型报错：{reply['error']}")
        found.append(reply["answers"]["alert"]["choice"] == "login")
        print(f"\r已检查 {index}/{len(shots)} 张", end="", flush=True)
    print()
    worker.stdin.close()
    worker.wait()
    return found


def spans(found, step):
    """验证码所在的帧区间，前后各多遮一个间隔。"""
    result = []
    for index, hit in enumerate(found):
        if not hit:
            continue
        start, end = max(0, (index - 1) * step), (index + 1) * step
        if result and start <= result[-1][1] + 1:
            result[-1][1] = end
        else:
            result.append([start, end])
    return result


def mask(video, output, rate, ranges):
    when = "+".join(f"between(n,{start},{end})" for start, end in ranges)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-filter_complex",
         f"[0:v:0]fps={rate},split[full][copy];"
         f"[copy]crop=iw:trunc(ih*{TOP}/2)*2:0:0,pixelize=w=54:h=54[blocks];"
         f"[full][blocks]overlay=0:0:enable='{when}'[out]",
         "-map", "[out]", "-map", "0:a?", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-movflags", "+faststart", str(output)],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description="给竖屏手机录屏里弹出的登录验证码自动打码")
    parser.add_argument("video", type=Path, help="录屏文件")
    parser.add_argument("-o", "--output", type=Path, help="输出文件，默认在原文件名后加“-打码”")
    parser.add_argument("--model", type=Path, default=Path("SenseNova-Decision"),
                        help="SenseNova-Decision 仓库所在文件夹，默认是当前目录下的 SenseNova-Decision")
    args = parser.parse_args()

    if not args.video.is_file():
        sys.exit(f"找不到录屏：{args.video}")
    if not (args.model / "run.sh").is_file():
        sys.exit(f"找不到模型仓库：{args.model}，用 --model 指定它的位置")
    output = args.output or args.video.with_name(args.video.stem + "-打码.mp4")
    if output.resolve() == args.video.resolve():
        sys.exit("输出文件不能和原录屏同名。")

    began = time.time()
    rate = frame_rate(args.video)
    step = max(1, round(rate * Fraction(str(GAP))))
    with tempfile.TemporaryDirectory() as folder:
        found = classify(extract(args.video, rate, step, folder), args.model.resolve())
    ranges = spans(found, step)
    if not ranges:
        print("没有发现登录验证码，没有生成新文件。")
        return
    mask(args.video, output, rate, ranges)
    for start, end in ranges:
        print(f"已打码：{float(start / rate):.1f} 秒到 {float(end / rate):.1f} 秒")
    print(f"新文件：{output}")
    print(f"用时 {int(time.time() - began)} 秒。发布前请自己再看一遍。")


if __name__ == "__main__":
    main()
