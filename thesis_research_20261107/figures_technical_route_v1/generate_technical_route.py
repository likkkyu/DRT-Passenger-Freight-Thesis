#!/usr/bin/env python3
"""Generate the original grayscale technical-route figure for Chapter 1."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image


OUTPUT_DIR = Path(__file__).resolve().parent
BASE = OUTPUT_DIR / "figure_technical_route"

BLACK = "#111111"
GRAY_1 = "#F7F7F7"
GRAY_2 = "#ECECEC"
GRAY_3 = "#D8D8D8"
GRAY_4 = "#6A6A6A"


def box(
    ax,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    fill: str = "#FFFFFF",
    linewidth: float = 1.15,
    fontsize: float = 8.0,
    weight: str = "normal",
    rounded: bool = True,
    linestyle: str = "-",
):
    style = "round,pad=0.008,rounding_size=0.012" if rounded else "square,pad=0"
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=style,
        facecolor=fill,
        edgecolor=BLACK,
        linewidth=linewidth,
        linestyle=linestyle,
        zorder=2,
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight=weight,
        color=BLACK,
        linespacing=1.28,
        zorder=3,
    )
    return patch


def arrow(ax, start, end, *, linewidth: float = 1.15, style: str = "-|>", dashed: bool = False):
    patch = FancyArrowPatch(
        start,
        end,
        arrowstyle=style,
        mutation_scale=10,
        linewidth=linewidth,
        color=BLACK,
        linestyle="--" if dashed else "-",
        shrinkA=2,
        shrinkB=2,
        zorder=1,
    )
    ax.add_patch(patch)
    return patch


def stage_label(ax, y: float, text: str):
    ax.text(
        0.018,
        y,
        text,
        ha="center",
        va="center",
        rotation=90,
        fontsize=7.2,
        fontweight="bold",
        color=BLACK,
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update(
        {
            "font.family": ["Hiragino Sans GB", "PingFang SC", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
        }
    )

    fig, ax = plt.subplots(figsize=(170 / 25.4, 150 / 25.4), layout="constrained")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Research question and three inputs.
    stage_label(ax, 0.875, "研究问题")
    box(
        ax,
        0.065,
        0.83,
        0.89,
        0.09,
        "预约公交如何在保护乘客服务的条件下共享运力并节约牵引用电？",
        fill=GRAY_2,
        linewidth=1.45,
        fontsize=9.2,
        weight="bold",
    )

    stage_label(ax, 0.72, "问题界定")
    xs = [0.065, 0.365, 0.665]
    input_texts = [
        "运行基础\n区域预约与客货双舱\n有限实体车队与多车次",
        "动态信息\n订单释放与答复截止\n事件驱动的真实执行状态",
        "承诺边界\n已执行历史与冻结操作固定\n其后保留柔性后缀",
    ]
    for x, text in zip(xs, input_texts):
        box(ax, x, 0.66, 0.27, 0.12, text, fill=GRAY_1, fontsize=7.6, weight="bold")
        arrow(ax, (x + 0.135, 0.83), (x + 0.135, 0.78))

    # Model stage.
    stage_label(ax, 0.555, "数学模型")
    box(
        ax,
        0.065,
        0.54,
        0.89,
        0.075,
        "第3章　客货选择性取送、载荷能耗与服务承诺",
        fill=GRAY_3,
        linewidth=1.35,
        fontsize=8.7,
        weight="bold",
    )
    model_texts = [
        "状态表达\n订单状态、车辆位置\n时刻、载荷与承诺账本",
        "物理可行性\n取送先后、双容量、乘客在途\n已取原车、逐趟硬4",
        "运营连续性\n闭场返场、5分钟周转\n具名车辆车次不重叠",
    ]
    for x, text in zip(xs, model_texts):
        box(ax, x, 0.425, 0.27, 0.085, text, fill="#FFFFFF", fontsize=7.05)
        arrow(ax, (x + 0.135, 0.66), (x + 0.135, 0.615))
        arrow(ax, (x + 0.135, 0.54), (x + 0.135, 0.51))

    # Method stage: nested neighborhoods and shared certificate.
    stage_label(ax, 0.345, "调度方法")
    box(
        ax,
        0.065,
        0.35,
        0.89,
        0.05,
        "第4章　出车前学习构造与出车后在线更新",
        fill=GRAY_2,
        linewidth=1.25,
        fontsize=8.5,
        weight="bold",
    )
    method_xs = [0.065, 0.285, 0.505, 0.725]
    method_texts = [
        "神经构造\n可行动作排序",
        "路线改进\n固定订单节能",
        "执行投影\n冻结当前操作",
        "活动车次\n保序插入与重排",
    ]
    for idx, (x, text) in enumerate(zip(method_xs, method_texts)):
        fill = GRAY_1 if idx % 2 == 0 else "#FFFFFF"
        box(ax, x, 0.255, 0.19, 0.075, text, fill=fill, fontsize=7.2, weight="bold")
        if idx < len(method_xs) - 1:
            arrow(ax, (x + 0.19, 0.2925), (method_xs[idx + 1], 0.2925))
    box(
        ax,
        0.205,
        0.195,
        0.61,
        0.038,
        "核验整趟履约、相同服务集合与乘客承诺",
        fill="#FFFFFF",
        linewidth=1.0,
        fontsize=7.3,
        weight="bold",
    )
    arrow(ax, (0.50, 0.425), (0.50, 0.40))
    for x in method_xs:
        arrow(ax, (x + 0.095, 0.255), (0.50, 0.233), dashed=True)

    # Evidence stage.
    stage_label(ax, 0.115, "证据链")
    exp_xs = [0.065, 0.285, 0.505, 0.725]
    exp_texts = [
        "学习贡献\n同动作空间对照\n同总时限强基线",
        "共享节能\n固定订单集合\n128例道路场景",
        "公交服务\n仅载客参照\n逐人上车承诺",
        "边界验证\n随机交通、承诺预算\n局部精确与信息参照",
    ]
    for x, text in zip(exp_xs, exp_texts):
        box(ax, x, 0.075, 0.19, 0.085, text, fill=GRAY_1, fontsize=6.85)
    arrow(ax, (0.50, 0.195), (0.50, 0.16))

    # Final inference.
    box(
        ax,
        0.12,
        0.006,
        0.78,
        0.045,
        "第6章　学习贡献、共享节能、乘客服务代价与在途调整边界",
        fill=GRAY_3,
        linewidth=1.35,
        fontsize=7.6,
        weight="bold",
    )
    for x in exp_xs:
        arrow(ax, (x + 0.095, 0.075), (0.50, 0.051), dashed=True)

    for suffix in ("pdf", "svg", "png"):
        kwargs = {"format": suffix, "facecolor": "white"}
        if suffix == "png":
            kwargs["dpi"] = 600
        fig.savefig(BASE.with_suffix(f".{suffix}"), **kwargs)
    plt.close(fig)

    png_path = BASE.with_suffix(".png")
    with Image.open(png_path) as png_image:
        png_image.convert("RGB").save(png_path, dpi=(600, 600))

    alt_text = "预约公交的低碳调度研究路线：神经构造、共享节能、乘客承诺与执行阶段的后缀更新。"
    (OUTPUT_DIR / "figure_technical_route_alt_text.txt").write_text(alt_text + "\n", encoding="utf-8")

    manifest = {
        "figure": "Chapter 1 technical route of the thesis",
        "status": "original synthesis; no external figure copied or traced",
        "audience": "Chinese master's thesis",
        "source": "authoritative Chapters 1, 3, 4, 5 and 6 plus verified experiment archive",
        "conceptual_precedents": [
            "event-triggered rolling-horizon structure in dynamic vehicle-routing research",
            "problem-model-method-evidence organization common in doctoral and master's theses",
        ],
        "data_transformations": "None; conceptual research-route diagram",
        "outputs": [f"figure_technical_route.{suffix}" for suffix in ("pdf", "svg", "png")],
        "png_dpi": 600,
        "background": "opaque white",
        "color_policy": "grayscale only; meaning encoded by labels, position and arrows",
        "font_policy": "CJK sans-serif fallbacks; PDF Type 42; SVG editable text",
        "accessibility": "no color dependency; alt text supplied",
        "publisher_profile": "general academic thesis; school-specific figure rules pending",
        "generator": Path(__file__).name,
    }
    (OUTPUT_DIR / "figure_technical_route_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
