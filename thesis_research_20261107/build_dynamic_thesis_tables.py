"""Build thesis-ready dynamic result tables from verified JSON artifacts."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "tables_dynamic_thesis_v1"
FORMAL = HERE / "dynamic_factorial_confirmation_analysis_v1.json"
OPERATIONAL = HERE / "dynamic_operational_metrics_v1.json"

ARM_KEYS = {"D0-E": "d0e", "D1-E": "d1e", "D2-MP-E": "d2e",
            "D1-W": "d1w", "D2-MP-W": "d2w"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(value, digits=3):
    if value is None:
        return "NA"
    return f"{value:.{digits}f}"


def ci_text(mean, interval, digits=3):
    return f"{fmt(mean, digits)} [{fmt(interval[0], digits)}, {fmt(interval[1], digits)}]"


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path, title, rows, notes):
    headers = list(rows[0])
    lines = [f"# {title}", "", "| " + " | ".join(headers) + " |",
             "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
    lines.extend(["", notes, ""])
    path.write_text("\n".join(lines))


def main():
    OUTPUT.mkdir(exist_ok=True)
    formal = json.loads(FORMAL.read_text())
    operational = json.loads(OPERATIONAL.read_text())
    stratum = formal["strata"]["cap5_window45"]
    op_means = {(item["arm"], item["cap"], item["answer_window"]): item["means"]
                for item in operational["arm_layer_means"]}

    table1 = []
    for display, key in ARM_KEYS.items():
        archived_arm = display.replace("D2-MP", "D2")
        op = op_means[(archived_arm, 5, 45.0)]
        table1.append({
            "方法": display,
            "完成单": fmt(stratum["mean_completed"][key]),
            "乘客": fmt(stratum["mean_passenger_completed"][key]),
            "货物": fmt(stratum["mean_cargo_completed"][key]),
            "车次": fmt(stratum["mean_trips"][key]),
            "总距离": fmt(op["total_distance"]),
            "空驶占比/%": fmt(100 * op["empty_share"], 2),
            "单位完成距离": fmt(op["distance_per_completed"]),
            "总迟到/min": fmt(op["total_delivery_lateness"]),
            "接受答复/min": fmt(op["mean_accepted_response"]),
            "算法时间/s": fmt(stratum["mean_algorithm_seconds"][key]),
            "最大单次决策/s": fmt(stratum["max_decision_seconds"][key], 5),
        })
    write_csv(OUTPUT / "table_6_1_primary_layer.csv", table1)
    write_markdown(
        OUTPUT / "table_6_1_primary_layer.md",
        "表6-1 5辆车、45分钟答复窗口下的正式主层结果（32例均值）",
        table1,
        "注：距离为WTC实例原始距离单位；迟到按送达实际到达超过窗口上界计算；W表示MDW出发时机策略。",
    )

    main_contrast = stratum["contrasts"]["d2e_minus_d1e"]
    secondary = stratum["secondary_contrasts"]["d2e_minus_d1e"]
    op_contrast = next(item for item in operational["paired_comparisons"]
                       if item["comparison"] == "D2-E_minus_D1-E"
                       and item["cap"] == 5 and item["answer_window"] == 45.0)

    table2 = []

    def add_formal(label, outcome, unit):
        table2.append({"指标": label,
                       "D2-MP−D1均值差[95%区间]": ci_text(
                           outcome["mean"], outcome["bootstrap_95_ci"]),
                       "正/零/负": f"{outcome['wins']}/{outcome['ties']}/{outcome['losses']}",
                       "单位": unit})

    def add_operational(label, key, unit, scale=1.0, digits=3):
        outcome = op_contrast["outcomes"][key]
        mean = scale * outcome["mean_difference"]
        interval = [scale * value for value in outcome["pointwise_95_percent_interval"]]
        counts = outcome["positive_zero_negative"]
        table2.append({"指标": label,
                       "D2-MP−D1均值差[95%区间]": ci_text(mean, interval, digits),
                       "正/零/负": "/".join(map(str, counts)),
                       "单位": unit})

    add_formal("完成量", main_contrast, "单")
    add_formal("乘客完成", secondary["passenger_completed"], "单")
    add_formal("货物完成", secondary["cargo_completed"], "单")
    add_formal("车次数", secondary["trips"], "趟")
    add_operational("总距离", "total_distance", "实例距离单位")
    add_operational("空驶距离", "empty_distance", "实例距离单位")
    add_operational("空驶占比", "empty_share", "百分点", scale=100, digits=2)
    add_operational("单位完成距离", "distance_per_completed", "距离单位/单")
    add_operational("车辆活动时间", "vehicle_active_time", "min")
    add_operational("在途接入订单", "enroute_acceptances", "单")
    add_operational("总送达迟到", "total_delivery_lateness", "min")
    add_operational("接受答复时间", "mean_accepted_response", "min")
    write_csv(OUTPUT / "table_6_2_primary_contrast.csv", table2)
    write_markdown(
        OUTPUT / "table_6_2_primary_contrast.md",
        "表6-2 主层D2-MP相对D1的实例级配对差",
        table2,
        "注：n=32。完成量、客货分项和车次沿用正式确认分析；运营指标为预先冻结的只读日志分析。区间均为10,000次实例级百分位自助95%区间；除完成量首要对比外均为未校正描述性区间。",
    )

    op_layers = {(item["cap"], item["answer_window"]): item
                 for item in operational["paired_comparisons"]
                 if item["comparison"] == "D2-E_minus_D1-E"}
    table3 = []
    for cap, window in ((5, 15), (5, 45), (6, 15), (6, 45)):
        formal_layer = formal["strata"][f"cap{cap}_window{window}"]["contrasts"]["d2e_minus_d1e"]
        op = op_layers[(cap, float(window))]["outcomes"]
        table3.append({
            "车辆": cap,
            "答复窗/min": window,
            "完成量差": fmt(formal_layer["mean"]),
            "完成量95%区间": f"[{fmt(formal_layer['bootstrap_95_ci'][0])}, {fmt(formal_layer['bootstrap_95_ci'][1])}]",
            "总距离差": fmt(op["total_distance"]["mean_difference"]),
            "空驶距离差": fmt(op["empty_distance"]["mean_difference"]),
            "单位完成距离差": fmt(op["distance_per_completed"]["mean_difference"]),
            "总迟到差/min": fmt(op["total_delivery_lateness"]["mean_difference"]),
            "接受答复差/min": fmt(op["mean_accepted_response"]["mean_difference"]),
        })
    write_csv(OUTPUT / "table_6_3_four_layers.csv", table3)
    write_markdown(
        OUTPUT / "table_6_3_four_layers.md",
        "表6-3 四个车队×答复窗口层的D2-MP−D1差值",
        table3,
        "注：每层32个共同实例；完成量区间为正式确认结果，其余仅列均值差，完整点态区间见运营指标附录。",
    )

    manifest = {
        "inputs": {FORMAL.name: sha256(FORMAL), OPERATIONAL.name: sha256(OPERATIONAL)},
        "outputs": {path.name: sha256(path) for path in sorted(OUTPUT.glob("table_*"))
                    if path.suffix in {".csv", ".md"}},
        "scope": "deterministic formatting of verified thesis result tables",
    }
    manifest_path = OUTPUT / "table_bundle_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "output": str(OUTPUT),
                      "tables": 3, "manifest_sha256": sha256(manifest_path)}, indent=2))


if __name__ == "__main__":
    main()
