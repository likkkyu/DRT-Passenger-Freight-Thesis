"""Build deterministic Chapter 3 tables from the verified threshold study."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE_DIR = HERE / "threshold_confirmation_v1"
SUMMARY = SOURCE_DIR / "summary.json"
VERIFICATION = SOURCE_DIR / "verification.json"
PROTOCOL = SOURCE_DIR / "protocol.json"
ROWS = SOURCE_DIR / "rows.jsonl"
OUTPUT = HERE / "tables_static_thesis_v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(value: float, digits: int = 2) -> str:
    quantum = Decimal(1).scaleb(-digits)
    rounded = Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP)
    return f"{rounded:.{digits}f}"


def write_markdown(path: Path, title: str, rows: list[dict], note: str) -> None:
    if not rows:
        raise ValueError("cannot write an empty table")
    headers = list(rows[0])
    lines = [
        f"# {title}",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        if list(row) != headers:
            raise ValueError("table rows have inconsistent columns")
        lines.append("| " + " | ".join(str(row[key]) for key in headers) + " |")
    lines.extend(["", note, ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def load_verified_summary() -> tuple[dict, dict, dict]:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    verification = json.loads(VERIFICATION.read_text(encoding="utf-8"))
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))

    if summary.get("status") != "completed" or verification.get("status") != "passed":
        raise RuntimeError("threshold study is not verified")
    if summary.get("independently_audited") != 512:
        raise RuntimeError("summary does not record all audited plans")
    if verification.get("audited_plans") != 512:
        raise RuntimeError("unexpected audited-plan count")
    if summary.get("rows_sha256") != sha256(ROWS):
        raise RuntimeError("summary rows hash does not match rows.jsonl")
    if verification.get("rows_sha256") != sha256(ROWS):
        raise RuntimeError("verification rows hash does not match rows.jsonl")
    if summary.get("scenario_sha256") != verification.get("scenario_sha256"):
        raise RuntimeError("summary and verification scenario hashes differ")
    if summary.get("protocol_sha256") != sha256(PROTOCOL):
        raise RuntimeError("summary protocol hash does not match protocol.json")
    if protocol.get("cases") != 32 or protocol.get("caps") != [5, 6]:
        raise RuntimeError("unexpected threshold protocol")
    if protocol.get("minima") != [1, 2, 4, 6]:
        raise RuntimeError("unexpected dispatch thresholds")
    if protocol.get("turnaround_minutes") != 5:
        raise RuntimeError("unexpected turnaround setting")
    return summary, verification, protocol


def main() -> None:
    summary, verification, protocol = load_verified_summary()
    rows = sorted(summary["summary"], key=lambda item: (item["cap"], item["minimum"]))
    if len(rows) != 8 or any(item["cases"] != 32 for item in rows):
        raise RuntimeError("threshold summary does not contain the expected eight strata")

    OUTPUT.mkdir(exist_ok=True)

    coverage = []
    operations = []
    for item in rows:
        coverage.append({
            "实体车上限": item["cap"],
            "每趟最低单量": item["minimum"],
            "固定池最优订单/例": fmt(item["pool_only_mean_completed"]),
            "重组完成订单/例": fmt(item["completed"]),
            "出车趟/例": fmt(item["trips"]),
            "至少完成45单": f"{item['cases_reaching_90_percent']}/32",
        })
        operations.append({
            "实体车上限": item["cap"],
            "每趟最低单量": item["minimum"],
            "乘客完成/例": fmt(item["passenger_completed"]),
            "货物完成/例": fmt(item["cargo_completed"]),
            "乘客服务率/%": fmt(100 * item["passenger_service_rate"]),
            "货物服务率/%": fmt(100 * item["cargo_service_rate"]),
            "使用车辆/例": fmt(item["vehicles"]),
            "单趟订单量": fmt(item["fleet_trip_weighted_mean_load"]),
            "空驶距离/例": fmt(item["empty_km"]),
            "货物迟到/min": fmt(item["cargo_lateness_minutes"]),
        })

    write_markdown(
        OUTPUT / "table_3_1_threshold_coverage.md",
        "表3-1 有限车队下逐趟最低单量的覆盖与派遣结果",
        coverage,
        "注：32个共同N50实例，场站周转5分钟；固定池列是给定共同候选池内的精确最优，重组列是每个门槛独立限时搜索所得可行结果。45/50仅为描述性情景阈值。",
    )
    write_markdown(
        OUTPUT / "table_3_2_threshold_operations.md",
        "表3-2 逐趟最低单量实验的客货服务与运营指标",
        operations,
        "注：距离为WTC实例原始距离单位，不解释为公里。不同门槛可能服务不同订单集合，空驶和迟到须与完成量共同解读。货物迟到为每实例总量。",
    )

    outputs = sorted(OUTPUT.glob("table_*.md"))
    manifest = {
        "inputs": {
            str(path.relative_to(HERE)): sha256(path)
            for path in (SUMMARY, VERIFICATION, PROTOCOL, ROWS)
        },
        "outputs": {path.name: sha256(path) for path in outputs},
        "protocol": {
            "cases": protocol["cases"],
            "caps": protocol["caps"],
            "minima": protocol["minima"],
            "turnaround_minutes": protocol["turnaround_minutes"],
        },
        "verification": {
            "audited_plans": verification["audited_plans"],
            "nested_fixed_pool": verification["nested_fixed_pool"],
            "summary_recomputed": verification["summary_recomputed"],
        },
        "scope": "deterministic formatting of verified Chapter 3 result tables",
    }
    manifest_path = OUTPUT / "table_bundle_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "passed": True,
        "output": str(OUTPUT),
        "tables": len(outputs),
        "manifest_sha256": sha256(manifest_path),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
