"""Run one checkpoint in isolation: fixed CPU timing probe, then rolling inference."""

import argparse
import json
import resource
import statistics
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import torch
from huggingface_hub import snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError
from timestral import TimestralForecaster

from data.schema import read_config
from eval.baselines import LEVELS
from eval.inputs import TRACKS, Windows, load_windows, read_protocol

_FILES = ("config.json", "model.safetensors")


def evaluate(forecaster: TimestralForecaster, windows: Windows, horizon: int, *, known: bool = True) -> np.ndarray:
    return np.concatenate([
        forecaster.forecast(windows.context[i:i + 1], prediction_length=horizon,
                            past_covariates=windows.past[i:i + 1],
                            known_covariates=windows.known[i:i + 1] if known else None).quantiles.numpy()
        for i in range(len(windows.origins))
    ])


def run_checkpoint(method: str, output: Path) -> None:
    protocol = read_protocol()
    checkpoint = protocol["checkpoints"][method]
    timing = protocol["benchmark"]
    torch.set_num_threads(timing["threads"])
    torch.set_num_interop_threads(1)
    hub = {"repo_id": checkpoint["id"], "revision": checkpoint["revision"], "allow_patterns": _FILES}
    start = perf_counter()
    try:
        path = Path(snapshot_download(**hub, local_files_only=True))
        for name in _FILES:
            if not (path / name).is_file():
                raise LocalEntryNotFoundError(f"Checkpoint snapshot is missing {name}")
        was_cached = True
    except LocalEntryNotFoundError:
        path = Path(snapshot_download(**hub))
        was_cached = False
    cache_fetch_s = perf_counter() - start
    weights_bytes = (path / "model.safetensors").stat().st_size
    start = perf_counter()
    forecaster = TimestralForecaster.from_pretrained(path, device="cpu")
    cached_load_ms = (perf_counter() - start) * 1000
    if forecaster.quantile_levels != LEVELS:
        raise ValueError(f"{method} quantiles do not match the scoring protocol")

    shock = read_config()["shock"]
    support, revops = (load_windows(track, protocol, shock) for track in TRACKS)
    horizon = protocol["horizon_days"]
    inputs = {"context": support.context[:1], "past_covariates": support.past[:1],
              "known_covariates": support.known[:1], "prediction_length": horizon}
    for _ in range(timing["warmups"]):
        forecaster.forecast(**inputs)
    samples = []
    for _ in range(timing["repetitions"]):
        start = perf_counter()
        forecaster.forecast(**inputs)
        samples.append((perf_counter() - start) * 1000)
    # Darwin reports bytes; Linux reports KiB. Record before the rolling evaluation.
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    output.with_suffix(".json").write_text(json.dumps({
        "weights_bytes": weights_bytes, "warm_median_ms": statistics.median(samples),
        "warm_samples_ms": samples, "peak_rss_bytes": rss, "cache_fetch_s": cache_fetch_s,
        "checkpoint_was_cached": was_cached, "cached_load_ms": cached_load_ms,
    }), encoding="utf-8")
    results = {windows.track.name: evaluate(forecaster, windows, horizon) for windows in (support, revops)}
    if method == "timestral-28m":
        results.update({f"{windows.track.name}_no_future": evaluate(forecaster, windows, horizon, known=False)
                        for windows in (support, revops)})
    np.savez(output.with_suffix(".npz"), **results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=tuple(read_protocol()["checkpoints"]))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run_checkpoint(args.method, args.output)


if __name__ == "__main__":
    main()
