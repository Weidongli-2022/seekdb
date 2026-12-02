# -*- coding: utf-8 -*-
"""生成学习报告插图：fig1 SQL链路 / fig2 混合检索 / fig3 AI列版本校验时序 / fig4 三角权衡实测散点"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import matplotlib.font_manager as fm

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DengXian"]
plt.rcParams["axes.unicode_minus"] = False

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
os.makedirs(OUT, exist_ok=True)

BLUE = "#2563eb"
LBLUE = "#dbeafe"
ORANGE = "#ea580c"
LORANGE = "#ffedd5"
GREEN = "#059669"
LGREEN = "#d1fae5"
GREY = "#475569"
LGREY = "#e2e8f0"
PURPLE = "#7c3aed"
LPURPLE = "#ede9fe"


def box(ax, x, y, w, h, text, fc, ec, fs=9, weight="normal", tc="#0f172a"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                                fc=fc, ec=ec, lw=1.2, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            color=tc, zorder=3, weight=weight, linespacing=1.5)


def arrow(ax, x1, y1, x2, y2, color=GREY, style="-|>", lw=1.3, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, color=color,
                                 lw=lw, linestyle=ls, mutation_scale=13,
                                 connectionstyle="arc3,rad=%s" % rad, zorder=1))


# ---------------------------------------------------------------- fig1
def fig1():
    fig, ax = plt.subplots(figsize=(11, 6.2), dpi=170)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.5, 0.965, "图 1  一条 SQL 从提交到返回：解析、优化、执行与持久化路径",
            ha="center", va="top", fontsize=13, weight="bold", color="#0f172a")

    # 通用原理区
    ax.add_patch(FancyBboxPatch((0.02, 0.50), 0.96, 0.40, boxstyle="round,pad=0.01",
                                fc="#f8fafc", ec=LGREY, lw=1.0, zorder=0))
    ax.text(0.035, 0.878, "通用原理（任何关系数据库都成立）", fontsize=9.5,
            color=GREY, weight="bold", va="top")

    steps = ["客户端\n协议解析", "语法解析\n语法树", "查询优化器\n执行计划", "执行器\n拉取/过滤", "结果集\n返回"]
    w, gap = 0.165, 0.032
    x = 0.045
    for i, s in enumerate(steps):
        box(ax, x, 0.58, w, 0.16, s, LBLUE, BLUE, fs=9)
        if i < len(steps) - 1:
            arrow(ax, x + w, 0.66, x + w + gap, 0.66)
        x += w + gap

    ax.text(0.035, 0.525, "优化器的三个决策：走哪条访问路径 · JOIN 顺序 · 是否下推谓词",
            fontsize=8.5, color=GREY, va="top")

    # seekdb 实际机制区
    ax.add_patch(FancyBboxPatch((0.02, 0.09), 0.96, 0.36, boxstyle="round,pad=0.01",
                                fc="#fffbeb", ec="#fcd34d", lw=1.0, zorder=0))
    ax.text(0.035, 0.425, "seekdb 的具体实现（可查证：官方仓库 README、发行说明与题面）",
            fontsize=9.5, color="#92400e", weight="bold", va="top")

    boxes = [
        (0.045, "写入路径\n事务增量", ORANGE, LORANGE),
        (0.225, "Redo Log\n（WAL：先落日志）", ORANGE, LORANGE),
        (0.405, "Active MemTable\n（内存表）", GREEN, LGREEN),
        (0.585, "SSTable\n（冻结转储）", GREEN, LGREEN),
        (0.765, "后台 Compaction\n合并 / 回收空间", GREEN, LGREEN),
    ]
    for x, t, ec, fc in boxes:
        box(ax, x, 0.235, 0.16, 0.135, t, fc, ec, fs=8.2)
    arrow(ax, 0.205, 0.3025, 0.225, 0.3025, ORANGE)
    arrow(ax, 0.385, 0.3025, 0.405, 0.3025, ORANGE)
    arrow(ax, 0.565, 0.3025, 0.585, 0.3025, GREEN)
    arrow(ax, 0.745, 0.3025, 0.765, 0.3025, GREEN)

    box(ax, 0.045, 0.125, 0.88, 0.075,
        "读路径：按事务快照同时读取 MemTable 与多个 SSTable，由 MVCC 版本判定可见性（多路归并）",
        "#f1f5f9", LGREY, fs=8.6)
    arrow(ax, 0.49, 0.235, 0.49, 0.20, GREY)

    ax.text(0.045, 0.055,
            "关键区分：数据「尚未整理进 SSTable」不等于「已提交数据会丢失」——提交点在日志落盘，不在数据文件归并。",
            fontsize=8.6, color="#0f172a")
    fig.savefig(os.path.join(OUT, "fig1-sql-pipeline.png"), bbox_inches="tight",
                facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- fig2
def fig2():
    fig, ax = plt.subplots(figsize=(11, 6.4), dpi=170)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.5, 0.965, "图 2  图文混合检索：多路召回、标量过滤与融合",
            ha="center", va="top", fontsize=13, weight="bold", color="#0f172a")

    box(ax, 0.03, 0.78, 0.16, 0.11, "商品表\n结构化 + 文本 + 图像", LGREY, GREY, fs=9)

    # 三路召回
    routes = [
        (0.255, 0.845, "文本向量通道\nText Embedding", BLUE, LBLUE),
        (0.255, 0.690, "图像向量通道\nImage Embedding", BLUE, LBLUE),
        (0.255, 0.535, "全文通道\nBM25 词项匹配", PURPLE, LPURPLE),
    ]
    for x, y, t, ec, fc in routes:
        box(ax, x, y, 0.175, 0.085, t, fc, ec, fs=8.6)
        arrow(ax, 0.19, 0.835, x, y + 0.042, GREY)

    box(ax, 0.47, 0.685, 0.165, 0.155,
        "标量过滤下推\n价格 < 500\n分类 = 背包\n状态 = 在售",
        LORANGE, ORANGE, fs=8.6)
    for x, y, t, ec, fc in routes:
        arrow(ax, 0.43, y + 0.042, 0.47, 0.7625, ORANGE)

    box(ax, 0.675, 0.715, 0.135, 0.095, "候选集\nTop-K 合并", LGREEN, GREEN, fs=9)
    for x, y, t, ec, fc in routes:
        arrow(ax, 0.635, 0.7625, 0.675, 0.7625, GREY, rad=0.0)

    box(ax, 0.845, 0.715, 0.125, 0.095, "融合排序\nRRF / 加权", LGREEN, GREEN, fs=9)
    arrow(ax, 0.81, 0.7625, 0.845, 0.7625, GREEN)

    box(ax, 0.675, 0.545, 0.295, 0.085, "最终结果：业务字段 + 分数 + 证据来源（原文 / 图片）",
        "#f1f5f9", GREY, fs=8.6)
    arrow(ax, 0.9075, 0.715, 0.9075, 0.63, GREEN)

    # 空间对齐约束
    ax.add_patch(FancyBboxPatch((0.235, 0.30), 0.40, 0.145, boxstyle="round,pad=0.01",
                                fc="#fef2f2", ec="#fca5a5", lw=1.1, zorder=0))
    ax.text(0.255, 0.425, "跨模态的硬约束：向量空间必须对齐", fontsize=9,
            color="#991b1b", weight="bold", va="top")
    ax.text(0.255, 0.385,
            "· 图像模型与文本模型各自训练，任意两个模型的向量不可直接比较\n"
            "· 需要同一多模态对齐模型，或把两侧映射到同一空间后才可跨模检索",
            fontsize=8.4, color="#0f172a", va="top", linespacing=1.6)

    # 融合说明
    ax.add_patch(FancyBboxPatch((0.655, 0.30), 0.315, 0.145, boxstyle="round,pad=0.01",
                                fc="#f0fdf4", ec="#86efac", lw=1.1, zorder=0))
    ax.text(0.675, 0.425, "为什么要融合而不是直接相加分数", fontsize=9,
            color="#166534", weight="bold", va="top")
    ax.text(0.675, 0.385,
            "· 向量距离、BM25 分数、重排分数量纲不同，直接相加没有稳定含义\n"
            "· RRF 只看名次：RRF(d) = Σ 1 / (k + rank(d))，是稳健基线",
            fontsize=8.4, color="#0f172a", va="top", linespacing=1.6)

    ax.text(0.03, 0.22,
            "查询样例：「找一款适合通勤、价格低于 500 元的黑色背包」",
            fontsize=9.2, color="#0f172a", weight="bold")
    ax.text(0.03, 0.175,
            "语义向量回答「像不像通勤背包」，全文回答「500 / 黑色」这类精确词，标量过滤回答「买不买得起、看不看得见」，三者缺一不可。",
            fontsize=8.6, color=GREY)
    ax.text(0.03, 0.11,
            "顺序纪律：先过滤 → 再召回 → 缩小候选 → 最后才调用昂贵的重排/生成模型；",
            fontsize=8.6, color="#0f172a")
    ax.text(0.03, 0.065,
            "「先召回再过滤」在权限场景不只是性能问题，还可能让无权数据进入中间结果与日志。",
            fontsize=8.6, color="#991b1b")
    fig.savefig(os.path.join(OUT, "fig2-hybrid-retrieval.png"), bbox_inches="tight",
                facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- fig3
def fig3():
    fig, ax = plt.subplots(figsize=(11, 6.6), dpi=170)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.5, 0.965, "图 3  AI 列的两次事务与版本校验：为什么迟到结果不能覆盖新数据",
            ha="center", va="top", fontsize=13, weight="bold", color="#0f172a")

    # 时间轴
    ax.plot([0.05, 0.95], [0.80, 0.80], color=GREY, lw=1.4)
    for i, lab in enumerate(["t0", "t1", "t2", "t3", "t4", "t5"]):
        x = 0.05 + i * 0.18
        ax.plot([x], [0.80], marker="o", ms=7, color=BLUE, zorder=3)
        ax.text(x, 0.835, lab, ha="center", fontsize=8.6, color=GREY)

    # 泳道
    lanes = [("业务事务 T1", 0.645, ORANGE, LORANGE),
             ("异步执行", 0.475, BLUE, LBLUE),
             ("结果事务 T2", 0.305, GREEN, LGREEN)]
    for name, y, ec, fc in lanes:
        ax.add_patch(FancyBboxPatch((0.02, y - 0.055), 0.96, 0.11,
                                    boxstyle="round,pad=0.008", fc=fc, ec=ec,
                                    lw=0.9, zorder=0))
        ax.text(0.035, y + 0.033, name, fontsize=9, color=ec, weight="bold",
                va="center", zorder=2)

    # T1
    box(ax, 0.055, 0.585, 0.17, 0.085, "UPDATE 正文\nA → B", LORANGE, ORANGE, fs=8.4)
    arrow(ax, 0.055, 0.80, 0.14, 0.670, ORANGE)
    box(ax, 0.245, 0.585, 0.20, 0.085, "失效旧结果\n写入待生成任务\n（同一事务）", LORANGE, ORANGE, fs=8.2)
    arrow(ax, 0.225, 0.6275, 0.245, 0.6275, ORANGE)
    box(ax, 0.465, 0.585, 0.155, 0.085, "T1 COMMIT\n版本记为 v2", LORANGE, ORANGE, fs=8.4)
    arrow(ax, 0.445, 0.6275, 0.465, 0.6275, ORANGE)

    # 异步
    box(ax, 0.055, 0.415, 0.17, 0.085, "请求 R1\n（对应版本 v1）", LBLUE, BLUE, fs=8.4)
    arrow(ax, 0.14, 0.585, 0.14, 0.500, BLUE)
    box(ax, 0.245, 0.415, 0.20, 0.085, "请求 R2\n（对应版本 v2）", LBLUE, BLUE, fs=8.4)
    arrow(ax, 0.5425, 0.585, 0.345, 0.500, BLUE)
    box(ax, 0.465, 0.415, 0.155, 0.085, "R2 先返回\n结果携带 v2", LBLUE, BLUE, fs=8.4)
    arrow(ax, 0.445, 0.4575, 0.465, 0.4575, BLUE)
    box(ax, 0.675, 0.415, 0.19, 0.085, "R1 后返回\n结果携带 v1（已过期）", "#fee2e2", "#dc2626", fs=8.4)
    arrow(ax, 0.225, 0.4575, 0.675, 0.4575, "#dc2626", ls="--", rad=-0.18)

    # T2
    box(ax, 0.245, 0.245, 0.24, 0.085, "T2：再次校验源数据版本\nv2 == 当前版本 → 发布", LGREEN, GREEN, fs=8.2)
    arrow(ax, 0.5425, 0.415, 0.365, 0.330, GREEN)
    box(ax, 0.545, 0.245, 0.20, 0.085, "结果 + 索引\n原子发布", LGREEN, GREEN, fs=8.4)
    arrow(ax, 0.485, 0.2875, 0.545, 0.2875, GREEN)
    box(ax, 0.795, 0.245, 0.175, 0.085, "R1 被丢弃\n不写回、不改索引", "#fee2e2", "#dc2626", fs=8.2)
    arrow(ax, 0.77, 0.4575, 0.8825, 0.330, "#dc2626", ls="--")

    ax.text(0.03, 0.175,
            "不变式：任何可见的 AI 结果，都必须对应当前源数据的一个确定版本；版本的先后由数据决定，不由 HTTP 返回顺序决定。",
            fontsize=9, color="#0f172a", weight="bold")
    ax.text(0.03, 0.115,
            "· 迟到结果被丢弃，靠的是「结果事务提交前重新比对版本」，而不是靠模型端保证返回顺序。\n"
            "· 模型接口允许被重复调用（至少一次语义），但最终可见值必须唯一且确定。\n"
            "· 事务回滚时任务与失效动作一并回滚，因此回滚不会触发该事务对应的模型请求。",
            fontsize=8.5, color=GREY, va="top", linespacing=1.65)
    ax.text(0.03, 0.045,
            "注：本图为按官方赛题三《AI 列》题面语义整理的机制示意，不含任何未公开的实现细节。",
            fontsize=8.2, color="#94a3b8")
    fig.savefig(os.path.join(OUT, "fig3-ai-column-version.png"), bbox_inches="tight",
                facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- fig4
def fig4():
    here = os.path.dirname(os.path.abspath(__file__))
    res_dir = os.path.join(here, "..", "bench", "bench", "results")
    order = ["ivf_flat", "hnsw_default", "hnsw_efc512", "hnsw_sq", "hnsw_bq", "ivf_pq_m16"]
    labels = {
        "ivf_flat": "IVF-FLAT（精确）",
        "hnsw_default": "HNSW 默认",
        "hnsw_efc512": "HNSW ef_c=512",
        "hnsw_sq": "HNSW-SQ（标量量化）",
        "hnsw_bq": "HNSW-BQ（二值量化）",
        "ivf_pq_m16": "IVF-PQ m=16",
    }
    colors = {
        "ivf_flat": "#059669", "hnsw_default": "#2563eb", "hnsw_efc512": "#7c3aed",
        "hnsw_sq": "#0891b2", "hnsw_bq": "#ea580c", "ivf_pq_m16": "#dc2626",
    }
    data = {}
    for tag in order:
        p = os.path.join(res_dir, tag + ".json")
        if os.path.exists(p):
            data[tag] = json.load(open(p, encoding="utf-8"))

    # 每个点的标注偏移，避免相互重叠
    off = {
        "ivf_flat": (8, 2), "hnsw_default": (8, -12), "hnsw_efc512": (-6, 10),
        "hnsw_sq": (-24, 10), "hnsw_bq": (-30, 8), "ivf_pq_m16": (8, -4),
    }

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.9), dpi=170)
    fig.suptitle("图 4  同一份底库上六种索引的取舍：召回、吞吐与尾延迟不可兼得（本地实测）",
                 fontsize=13, weight="bold", y=0.995, color="#0f172a")

    # panel 1: recall vs qps
    ax = axes[0]
    for tag, d in data.items():
        ax.scatter(d["recall_at_10"], d["qps"] / 1000.0, s=120,
                   c=colors[tag], edgecolors="white", linewidths=1.2, zorder=3)
        ax.annotate(labels[tag], (d["recall_at_10"], d["qps"] / 1000.0),
                    textcoords="offset points", xytext=off[tag], fontsize=8, color="#334155")
    ax.set_xlabel("Recall@10", fontsize=9.5)
    ax.set_ylabel("吞吐 QPS（千次/秒）", fontsize=9.5)
    ax.set_title("召回与吞吐：没有同时最优", fontsize=10, weight="bold", color="#0f172a")
    ax.grid(alpha=0.25, ls="--")
    ax.set_xlim(-0.03, 1.08)

    # panel 2: recall vs p99
    ax = axes[1]
    for tag, d in data.items():
        ax.scatter(d["recall_at_10"], d["p99_ms"], s=120, c=colors[tag],
                   edgecolors="white", linewidths=1.2, zorder=3)
        ax.annotate(labels[tag], (d["recall_at_10"], d["p99_ms"]),
                    textcoords="offset points", xytext=off[tag], fontsize=8, color="#334155")
    ax.set_xlabel("Recall@10", fontsize=9.5)
    ax.set_ylabel("P99 延迟（毫秒）", fontsize=9.5)
    ax.set_title("召回与尾延迟：反向拉扯", fontsize=10, weight="bold", color="#0f172a")
    ax.grid(alpha=0.25, ls="--")
    ax.set_xlim(-0.03, 1.08)

    # panel 3: build time vs recall
    ax = axes[2]
    for tag, d in data.items():
        ax.scatter(d["build_sec"], d["recall_at_10"], s=120, c=colors[tag],
                   edgecolors="white", linewidths=1.2, zorder=3)
        ax.annotate(labels[tag], (d["build_sec"], d["recall_at_10"]),
                    textcoords="offset points", xytext=off[tag], fontsize=8, color="#334155")
    ax.set_xlabel("索引构建耗时（秒）", fontsize=9.5)
    ax.set_ylabel("Recall@10", fontsize=9.5)
    ax.set_title("构建成本与召回：把时间花在图上", fontsize=10, weight="bold", color="#0f172a")
    ax.grid(alpha=0.25, ls="--")

    fig.text(0.012, 0.012,
             "数据来源：本队本地实测（2026-11-03）。规模 105,000 × 768 维，k = 10，查询 100 条，"
             "单机 seekdb，单次运行未控并发。绝对数值仅用于观察趋势，不可外推到其他规模或硬件。",
             fontsize=8.2, color="#64748b")
    fig.tight_layout(rect=[0, 0.035, 1, 0.96])
    fig.savefig(os.path.join(OUT, "fig4-tradeoff-scatter.png"), bbox_inches="tight",
                facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    fig1(); fig2(); fig3(); fig4()
    for f in sorted(os.listdir(OUT)):
        print("generated:", f, os.path.getsize(os.path.join(OUT, f)))
