"""演示适配器：真实模型接入前的占位实现，输出结构、进度回调与落盘方式与正式模型一致。"""
from app.engine.base import ModelAdapter, ModelContext, RunResult, SnapshotData


class DemoAdapter(ModelAdapter):
    code = "demo"
    disaster_type = "*"

    def run(self, ctx: ModelContext, progress) -> RunResult:
        step_minutes = int(ctx.params.get("step_minutes", 30))
        steps = int(ctx.params.get("steps", 12))
        magnitude = float(ctx.params.get("magnitude", 6.5))
        base_km = max(5.0, (magnitude - 3.0) * 12.0)

        run_rel = ctx.storage.run_dir(ctx.run_id)
        center = ctx.meta.get("center", [116.4, 39.9])
        snapshots: list[SnapshotData] = []

        for i in range(steps):
            progress(f"推演第 {i + 1}/{steps} 步", int((i + 1) / steps * 90))
            ratio = (i + 1) / steps
            radius = round(base_km * ratio, 2)
            indicators = {
                "影响半径_km": radius,
                "受影响人口": int(120000 * ratio ** 1.4),
                "损坏房屋_栋": int(2600 * ratio ** 1.6),
                "受阻道路_公里": round(28 * ratio, 1),
            }
            sim_time = f"T+{i * step_minutes}min"
            rel = f"{run_rel}/step_{i:04d}.json"
            ctx.storage.save_json(
                rel,
                {
                    "step": i,
                    "sim_time": sim_time,
                    "center": center,
                    "radius_km": radius,
                    "indicators": indicators,
                },
            )
            snapshots.append(
                SnapshotData(
                    step_index=i,
                    sim_time=sim_time,
                    files={"result": ctx.storage.url(rel)},
                    indicators=indicators,
                )
            )

        progress("生成汇总", 96)
        return RunResult(
            snapshots=snapshots,
            files={"duration_min": steps * step_minutes, "center": center},
        )
