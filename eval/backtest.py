"""Score both synthetic tracks and write the M2 reference and paired ablation."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from data.schema import DATA_DIR, read_config
from eval.baselines import LEVELS, naive_predictions
from eval.inputs import PROTOCOL_PATH, TRACKS, load_windows, read_protocol
from eval.report import write_reports
from eval.scoring import score_track

ROOT = DATA_DIR.parent


def _cpu_name() -> str:
    if sys.platform == "darwin":
        return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    for row in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
        key, sep, value = row.partition(":")
        if sep and key.strip() == "model name":
            return value.strip()
    return platform.processor() or platform.machine()


def _metadata(config: dict, protocol: dict, origins: list, windows: dict) -> dict:
    manifest = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    deps = {name: version(name) for name in ("numpy", "torch", "timestral", "huggingface-hub", "safetensors",
                                             "pyyaml", "matplotlib")}
    deps["python"] = platform.python_version()
    deps["timestral_revision"] = manifest["tool"]["uv"]["sources"]["timestral"]["rev"]
    inputs = [DATA_DIR / name for name in ("support_daily.csv", "revops_daily.csv", "event_calendar.csv", "config.yaml")]
    inputs.extend((PROTOCOL_PATH, ROOT / "uv.lock"))
    return {
        "protocol": {**protocol, "holdout_start": protocol["holdout_start"].isoformat(),
                     "shock_start": config["shock"]["start"].isoformat(), "shock_days": config["shock"]["days"],
                     "quantile_levels": LEVELS, "last_scored_date": str(windows["support"].dates[-1, -1])},
        "seed": config["seed"], "dependencies": deps, "checkpoints": protocol["checkpoints"],
        "data_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
        "origin_dates": [origin.isoformat() for origin in origins],
    }


def run(output_dir: Path) -> None:
    config, protocol = read_config(), read_protocol()
    windows = {track.name: load_windows(track, protocol, config["shock"]) for track in TRACKS}
    support = windows["support"]
    if support.origins != windows["revops"].origins or not np.array_equal(support.dates, windows["revops"].dates):
        raise ValueError("Both tracks must have identical origin and target dates")
    predictions = {track: naive_predictions(w.history, w.stops, protocol) for track, w in windows.items()}
    ablated, benchmarks = {}, {}
    with TemporaryDirectory(prefix="timestral-m2-") as temp:
        for method in protocol["checkpoints"]:
            print(f"Scoring {method} on {len(support.origins)} origins per track ...", flush=True)
            output = Path(temp) / method
            subprocess.run([sys.executable, "-m", "eval.benchmark", method, str(output)], cwd=ROOT, check=True)
            benchmarks[method] = json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
            with np.load(output.with_suffix(".npz")) as result:
                for track in windows:
                    predictions[track][method] = result[track]
                    if method == "timestral-28m":
                        ablated[track] = result[f"{track}_no_future"]

    def score(track: str, forecasts: dict[str, np.ndarray]) -> dict:
        w = windows[track]
        return score_track(w.track.targets, w.actuals, forecasts, w.dates, w.event_days,
                           w.shock_days, LEVELS, protocol["min_slice_n"])

    payload = {
        "metadata": _metadata(config, protocol, support.origins, windows),
        "scores": {track: score(track, predictions[track]) for track in windows},
        "ablation_scores": {track: score(track, {"timestral-28m": predictions[track]["timestral-28m"],
                                                 "timestral-28m-no-future": ablated[track]}) for track in windows},
        "benchmarks": benchmarks,
        "benchmark_environment": {
            "cpu": _cpu_name(), "platform": platform.platform(), **protocol["benchmark"], "interop_threads": 1,
            "context_shape": support.context[:1].shape, "past_shape": support.past[:1].shape,
            "known_shape": support.known[:1].shape, "horizon": protocol["horizon_days"],
            "probe_origin": support.origins[0].isoformat(),
        },
    }
    write_reports(payload, output_dir)
    print(f"Wrote baseline and ablation reports to {output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports")
    run(parser.parse_args().output_dir)


if __name__ == "__main__":
    main()
