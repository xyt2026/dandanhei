import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
S = 256
OUT = 128


def make_cookie(bites=0):
    rng = random.Random(42)
    # 1. 饼干基础形状（用圆和花边圆做圆润波浪边），全部按 256 画完再缩到 128
    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    cx, cy = S // 2, S // 2
    md.ellipse([cx - 92, cy - 92, cx + 92, cy + 92], fill=255)
    for i in range(14):
        a = 2 * math.pi * i / 14
        bx = cx + math.cos(a) * 84
        by = cy + math.sin(a) * 84
        md.ellipse([bx - 17, by - 17, bx + 17, by + 17], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.6))
    mask = mask.point(lambda v: 255 if v > 128 else 0)
    mask = mask.filter(ImageFilter.GaussianBlur(0.7))

    # 2. 径向渐变上色：边缘偏烤黄，中间偏奶香
    yy, xx = np.mgrid[0:S, 0:S]
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / 100.0
    dist = np.clip(dist, 0, 1)
    edge = np.array([214, 154, 82], dtype=np.float32)
    mid = np.array([244, 198, 124], dtype=np.float32)
    core = np.array([250, 218, 154], dtype=np.float32)
    rgb = edge[None, None, :] * dist[..., None] + mid[None, None, :] * (1 - dist[..., None])
    # 中心再提亮
    core_w = np.clip(1.0 - dist / 0.55, 0, 1) ** 2
    rgb = rgb * (1 - core_w[..., None] * 0.75) + core[None, None, :] * (core_w[..., None] * 0.75)
    # 烤边稍微深一点
    rim = np.clip((dist - 0.80) / 0.20, 0, 1)
    rgb = rgb * (1 - rim[..., None] * 0.22) + np.array([176, 112, 56])[None, None, :] * (rim[..., None] * 0.22)
    # 细碎颗粒质感
    noise = np.random.default_rng(7).normal(0, 3.2, (S, S, 1))
    rgb = np.clip(rgb + noise, 0, 255).astype(np.uint8)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    img.paste(Image.fromarray(rgb, "RGB"), (0, 0), mask)

    d = ImageDraw.Draw(img, "RGBA")
    # 高光
    d.arc([cx - 78, cy - 78, cx + 78, cy + 78], 200, 250, fill=(255, 244, 224, 110), width=7)
    # 巧克力豆（位置固定，避免每一口乱跳）
    chips = [(-34, -30), (8, -40), (38, -12), (-42, 12), (-6, 4), (30, 24),
             (-20, 40), (10, 46), (46, 38), (-4, 68), (-52, 54), (52, 64)]
    for (dx, dy) in chips:
        # 右下阴影
        d.ellipse([cx + dx - 9, cy + dy - 7, cx + dx + 15, cy + dy + 17], fill=(120, 70, 38, 80))
        d.ellipse([cx + dx - 12, cy + dy - 12, cx + dx + 12, cy + dy + 12], fill=(108, 62, 38, 255))
        d.ellipse([cx + dx - 6, cy + dy - 8, cx + dx + 3, cy + dy - 2], fill=(168, 108, 72, 255))

    # 3. 咬痕：从右上边缘一口一口咬，不是中间挖洞
    bite_circles = [
        (cx + 66, cy - 66, 40),
        (cx + 92, cy - 22, 37),
        (cx + 76, cy + 34, 35),
    ]
    if bites > 0:
        # 咬口边缘沾一点深色烤边，看起来像真的咬断
        for (bx, by, br) in bite_circles[:bites]:
            d.ellipse([bx - br - 7, by - br - 7, bx + br + 7, by + br + 7], fill=(200, 138, 68, 255))
        mask2 = mask.copy()
        md2 = ImageDraw.Draw(mask2)
        for (bx, by, br) in bite_circles[:bites]:
            md2.ellipse([bx - br, by - br, bx + br, by + br], fill=0)
        # 用新的 mask 重新抠透明
        alpha = np.array(img.split()[3], dtype=np.uint8)
        m2 = np.array(mask2, dtype=np.uint8)
        alpha = np.minimum(alpha, m2)
        img.putalpha(Image.fromarray(alpha, "L"))
        # 咬口里外撒一点小碎屑
        dd = ImageDraw.Draw(img, "RGBA")
        for i in range(bites * 3):
            ang = rng.uniform(0, 2 * math.pi)
            rr = rng.uniform(10, 30)
            px = cx + 80 + math.cos(ang) * rr
            py = cy - 30 + math.sin(ang) * rr
            if not (0 <= px < S and 0 <= py < S):
                continue
            r = rng.uniform(1.5, 3.2)
            dd.ellipse([px - r, py - r, px + r, py + r], fill=(222, 166, 92, 220))

    # 缩到 128，边缘保持平滑
    img = img.resize((OUT, OUT), Image.LANCZOS)
    return img


def main():
    for i in range(4):
        make_cookie(i).save(os.path.join(ASSETS, f"cookie_{i}.png"))
    # 碎屑粒子：暖金色小脆渣，透明底
    crumb = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(crumb)
    d.ellipse([6, 8, 22, 24], fill=(236, 184, 106, 255))
    d.ellipse([10, 9, 18, 16], fill=(252, 222, 160, 255))
    d.point([(12, 18), (16, 20)], fill=(180, 120, 60, 255))
    crumb.save(os.path.join(ASSETS, "crumb.png"))
    # 对比预览图（白底，方便检查有没有黑边）
    sheet = Image.new("RGB", (OUT * 4 + 50, OUT + 30), (255, 250, 245))
    for i in range(4):
        c = Image.open(os.path.join(ASSETS, f"cookie_{i}.png"))
        sheet.paste(c, (10 + i * (OUT + 10), 12), c)
    sheet.save(os.path.join(HERE, "cookie_preview.png"))
    print("cookies ok")


if __name__ == "__main__":
    main()