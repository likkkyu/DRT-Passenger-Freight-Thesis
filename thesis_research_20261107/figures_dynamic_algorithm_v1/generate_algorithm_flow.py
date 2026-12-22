#!/usr/bin/env python3
"""Generate the Chapter 4 event-driven flexible-suffix algorithm flow figure."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon
from PIL import Image


OUTPUT_DIR = Path(__file__).resolve().parent
BASE = OUTPUT_DIR / "figure_algorithm_flow"

COLORS = {
    "navy": "#0072B2",
    "sky": "#56B4E9",
    "orange": "#E69F00",
    "green": "#009E73",
    "gray": "#7A7A7A",
    "light_gray": "#F2F2F2",
    "dark": "#222222",
    "red": "#D55E00",
}


def rounded_box(ax, xy, width, height, text, *, face, edge, fontsize=9.0, weight="normal"):
    x, y = xy
    patch = FancyBboxPatch(
        (x, y), width, height,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        linewidth=1.5,
        edgecolor=edge,
        facecolor=face,
        zorder=2,
    )
    ax.add_patch(patch)
    ax.text(
        x + width / 2,
        y + height / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight=weight,
        color=COLORS["dark"],
        linespacing=1.35,
        zorder=3,
    )
    return patch


def arrow(ax, start, end, *, color=COLORS["gray"], connectionstyle="arc3", linewidth=1.6):
    patch = FancyArrowPatch(
        start,
        end,
        arrowstyle="-|>",
        mutation_scale=12,
        linewidth=linewidth,
        color=color,
        connectionstyle=connectionstyle,
        shrinkA=3,
        shrinkB=3,
        zorder=1,
    )
    ax.add_patch(patch)
    return patch


def main() -> None:
    mpl.rcParams.update(
        {
            "font.family": ["Hiragino Sans GB", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
        }
    )

    fig, ax = plt.subplots(figsize=(165 / 25.4, 175 / 25.4), layout="constrained")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Main vertical event loop.
    main_x, main_w, main_center = 0.07, 0.49, 0.315
    rounded_box(ax, (main_x, 0.89), main_w, 0.07, "事件触发：操作完成、订单释放或答复截止", face="#EAF4FB", edge=COLORS["navy"], fontsize=8.4, weight="bold")
    rounded_box(ax, (main_x, 0.79), main_w, 0.07, "更新车辆真实状态与订单账本", face="#EAF4FB", edge=COLORS["navy"], fontsize=8.4, weight="bold")
    rounded_box(ax, (main_x, 0.69), main_w, 0.07, "冻结操作投影：得到柔性后缀起点", face="#E8F6F1", edge=COLORS["green"], fontsize=8.4, weight="bold")
    rounded_box(
        ax,
        (main_x, 0.47),
        main_w,
        0.18,
        "生成嵌套候选后缀\nD0：整趟锁定\nD1-SP：新单保序成对插入\nD2-SP：增加一对旧未取订单重插\nD2-MP：增加执行兼容替代后缀",
        face="#FFF4DF",
        edge=COLORS["orange"],
        fontsize=7.9,
        weight="bold",
    )
    rounded_box(ax, (main_x, 0.35), main_w, 0.08, "SuffixReplay：完整后缀回放", face="#FFF0E9", edge=COLORS["red"], fontsize=8.5, weight="bold")

    arrow(ax, (main_center, 0.89), (main_center, 0.86), color=COLORS["navy"])
    arrow(ax, (main_center, 0.79), (main_center, 0.76), color=COLORS["navy"])
    arrow(ax, (main_center, 0.69), (main_center, 0.65), color=COLORS["green"])
    arrow(ax, (main_center, 0.47), (main_center, 0.43), color=COLORS["orange"])

    # Side notes keep semantic detail out of the main flow.
    rounded_box(
        ax,
        (0.64, 0.67),
        0.30,
        0.15,
        "执行承诺边界\n已执行历史：固定\n当前冻结操作：固定\n柔性后缀：允许有界调整",
        face="#E8F6F1",
        edge=COLORS["green"],
        fontsize=7.7,
        weight="bold",
    )
    arrow(ax, (main_x + main_w, 0.725), (0.64, 0.745), color=COLORS["green"])

    rounded_box(
        ax,
        (0.64, 0.38),
        0.30,
        0.22,
        "候选级履约证书\n取送先后与客货容量\n在载订单原车送达\n时间窗与乘客在途\n逐趟硬4\n返场、闭场与周转",
        face="#FFF8F4",
        edge=COLORS["red"],
        fontsize=7.6,
        weight="bold",
    )
    arrow(ax, (main_x + main_w, 0.39), (0.64, 0.49), color=COLORS["red"])

    # Feasibility decision and atomic state transition.
    diamond_center = (main_center, 0.255)
    diamond = Polygon(
        [
            (diamond_center[0], 0.315),
            (0.39, diamond_center[1]),
            (diamond_center[0], 0.195),
            (0.24, diamond_center[1]),
        ],
        closed=True,
        facecolor="#FFF4DF",
        edgecolor=COLORS["orange"],
        linewidth=1.6,
        zorder=2,
    )
    ax.add_patch(diamond)
    ax.text(*diamond_center, "存在可行\n候选？", ha="center", va="center", fontsize=8.5, fontweight="bold", zorder=3)
    arrow(ax, (0.91, 0.395), (0.565, 0.285), color=COLORS["red"], connectionstyle="arc3,rad=0.10")

    arrow(ax, (main_center, 0.35), (main_center, 0.315), color=COLORS["red"])

    rounded_box(ax, (main_x, 0.10), main_w, 0.065, "确定性排序并原子提交计划与承诺账本", face="#E8F6F1", edge=COLORS["green"], fontsize=8.2, weight="bold")
    rounded_box(ax, (main_x, 0.025), main_w, 0.045, "推进至下一物理事件，重复上述流程", face="#EAF4FB", edge=COLORS["navy"], fontsize=7.9, weight="bold")
    ax.text(0.405, 0.215, "是", ha="left", va="center", fontsize=8.0, color=COLORS["green"])
    arrow(ax, (0.36, 0.205), (main_center, 0.165), color=COLORS["green"], connectionstyle="arc3,rad=0.08")
    arrow(ax, (main_center, 0.10), (main_center, 0.07), color=COLORS["navy"])

    rounded_box(
        ax,
        (0.64, 0.13),
        0.30,
        0.16,
        "无可行候选\n继续检查下一候选；\n答复截止时拒绝。\n已接受订单不撤销。",
        face="#F2F2F2",
        edge=COLORS["gray"],
        fontsize=7.8,
        weight="bold",
    )
    ax.text(0.405, 0.285, "否", ha="left", va="center", fontsize=8.0, color=COLORS["gray"])
    arrow(ax, (0.39, 0.255), (0.64, 0.21), color=COLORS["gray"])

    for suffix in ("pdf", "svg", "png"):
        kwargs = {"format": suffix, "facecolor": "white"}
        if suffix == "png":
            kwargs["dpi"] = 600
        fig.savefig(BASE.with_suffix(f".{suffix}"), **kwargs)
    plt.close(fig)

    # Matplotlib writes an alpha channel even with a white facecolor. Flatten it
    # explicitly so the thesis PNG is a genuinely opaque RGB artifact.
    png_path = BASE.with_suffix(".png")
    with Image.open(png_path) as png_image:
        png_image.convert("RGB").save(png_path, dpi=(600, 600))

    alt_text = (
        "事件驱动柔性后缀在线调度流程图。订单释放、车辆操作完成或答复截止触发事件，"
        "系统更新真实状态并将车辆投影到冻结操作完成之后。候选生成按D0、D1-SP、D2-SP和D2-MP"
        "形成嵌套邻域，所有候选经完整后缀回放检查取送、容量、时间、已取原车、逐趟硬4、返场和周转。"
        "存在可行候选时按确定性规则排序并原子提交，否则继续检查候选并在截止时拒绝，随后进入下一物理事件。"
    )
    (BASE.with_name(BASE.name + "_alt_text.txt")).write_text(alt_text + "\n", encoding="utf-8")

    manifest = {
        "figure": "Chapter 4 event-driven flexible-suffix algorithm flow",
        "audience": "Chinese master's thesis; general manuscript figure",
        "source": "thesis Chapter 3 model and Chapter 4 algorithm definitions",
        "data_transformations": "None; conceptual flow diagram",
        "uncertainty": "Not applicable",
        "outputs": [str(BASE.with_suffix(f".{suffix}").name) for suffix in ("pdf", "svg", "png")],
        "png_dpi": 600,
        "background": "opaque white",
        "font_policy": "PingFang SC with CJK fallbacks; PDF Type 42; SVG editable text",
        "accessibility": "Color is redundant with labels, boxes and flow position; alt text supplied",
        "publisher_profile": "Provisional general thesis figure; no journal compliance claimed",
        "generator": Path(__file__).name,
        "procedural_guidance": "Kassis et al. (2026), Scientific Agent Skills, DOI 10.48550/arXiv.2609.00065",
    }
    (BASE.with_name(BASE.name + "_manifest.json")).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
