"""Shared data preparation and training for Notebooks 17a, 17b, and 20."""

import gzip
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd


KEYS = ["datetime", "node"]
FIRE = ["fire_count_24h", "fire_frp_24h"]
PANEL = "crossborder_fused_hourly_2025.csv"
COVARIATES = "crossborder_covariates_hourly_2025.csv"
PAIR_WITHOUT = "Pakistan PM2.5 only"
PAIR_WITH = "Pakistan + India PM2.5"
RESIDUAL_SWITCHING = "Switching graph + persistence skip"
RESIDUAL_WITHOUT = "Pakistan PM2.5 only + persistence skip"
RESIDUAL_WITH = "Pakistan + India PM2.5 + persistence skip"
PAKISTAN_TARGET_MODELS = {PAIR_WITHOUT, PAIR_WITH, RESIDUAL_WITHOUT, RESIDUAL_WITH}
HIDE_INDIAN_PM_MODELS = {PAIR_WITHOUT, RESIDUAL_WITHOUT}
LOOKBACK = 24
SEED_COLUMNS = ["origin_time", "target_time", "site_id", "horizon_h", "split"]


def project_root():
    for folder in (Path.cwd(), *Path.cwd().parents):
        if (folder / "data").is_dir() and (folder / "notebooks").is_dir():
            return folder
    raise FileNotFoundError("Open this notebook from DLSTG_PROJECT or its notebooks folder.")


def prepare(root, config, *, panel_path=None):
    panel = panel_path if panel_path is not None else root / "data/processed" / PANEL
    data = pd.read_csv(panel, usecols=["datetime", "site_id", "country", "lat", "lon", "pm25"],
                       dtype={"site_id": "string"})
    weather = ["u10", "v10"]
    columns = ["pm25", *weather, *FIRE]
    data["datetime"] = pd.to_datetime(data["datetime"], utc=True).dt.floor("h")
    data["country"] = data["country"].astype("string").str.strip().str.upper()
    dates = pd.to_datetime([config[k] for k in ("start", "validation_start", "test_start", "end")], utc=True)
    start, val, test, end = dates
    if not start < val < test < end:
        raise ValueError("Set start < validation_start < test_start < end.")
    if start.year != 2025 or end > pd.Timestamp("2026-01-01", tz="UTC"):
        raise ValueError("These inputs cover the 2025 experiment.")
    # Limit this fire comparison to the common years of both country archives.
    fire_dir = root / "data/crop_fires/firms"
    calendar_years = set(range(start.year, (end - pd.Timedelta(hours=1)).year + 1))
    missing = [(year, c) for year in calendar_years for c in ("India", "Pakistan")
               if not list(fire_dir.glob(f"*{year}*{c}*.csv"))]
    if missing:
        raise ValueError(f"Missing matching annual FIRMS files for {missing}. Choose the common period or add the files and rebuild Notebook 15.")
    south, north, west, east = config["bounds"]
    data = data.loc[
        data.datetime.ge(start) & data.datetime.lt(end)
        & data.country.isin(["IN", "PK"]) & data.site_id.notna()
        & data.lat.between(south, north) & data.lon.between(west, east)
    ].copy()
    data["pm25"] = pd.to_numeric(data.pm25, errors="coerce").replace([np.inf, -np.inf], np.nan)
    data.loc[data.pm25.lt(0), "pm25"] = np.nan
    data["node"] = data.country + ":" + data.site_id
    train_rows = data.loc[data.datetime.lt(val)]
    counts = train_rows.groupby("node").pm25.count()
    node_ids = counts[counts.ge(config["min_train_pm_hours"])].index.sort_values()
    station = train_rows.groupby("node").agg(
        country=("country", "first"), lat=("lat", "median"), lon=("lon", "median")
    ).reindex(node_ids)
    if not {"IN", "PK"}.issubset(station.country.unique()):
        raise ValueError("No training stations met the minimum data requirement in one or both countries.")
    data = data.loc[data.node.isin(station.index)]
    # Duplicate station-hour observations can occur when a provider changes coordinates.
    hourly_pm = data.groupby(KEYS, sort=False).pm25.mean()
    # Keep wind and fire observations at hours where a PM monitor did not report.
    cov = pd.read_csv(root / "data/processed" / COVARIATES,
                      usecols=["datetime", "country", "site_id", *weather, *FIRE],
                      dtype={"site_id": "string", "country": "string"})
    cov["datetime"] = pd.to_datetime(cov.datetime, utc=True)
    cov["node"] = cov.country + ":" + cov.site_id
    cov = cov.loc[cov.node.isin(station.index) & cov.datetime.ge(start) & cov.datetime.lt(end)]
    hourly_cov = cov.set_index(KEYS, verify_integrity=True)
    clock = pd.date_range(start, end, freq="h", inclusive="left")
    dense = np.stack([
        series.unstack("node").reindex(index=clock, columns=station.index).to_numpy(dtype=np.float32)
        for series in (hourly_pm, *(hourly_cov[name] for name in columns[1:]))
    ], axis=-1)
    origin = np.arange(LOOKBACK, len(clock) - min(config["horizons"]), dtype=np.int32)
    recent_pm = np.lib.stride_tricks.sliding_window_view(dense[:, :, 0], LOOKBACK, axis=0)[origin - LOOKBACK]
    has_history = np.isfinite(recent_pm).sum(axis=-1) >= config["min_history_pm_hours"]
    last = np.argmax(np.isfinite(recent_pm[..., ::-1]), axis=-1)
    persistence = np.take_along_axis(recent_pm[..., ::-1], last[..., None], axis=-1)[..., 0]
    weather_ok = np.isfinite(dense[origin - 1, :, 1:3]).all(axis=-1)
    fire_ok = np.isfinite(dense[origin - 1, :, 3:]).all(axis=-1)
    speed = np.linalg.norm(dense[origin - 1, :, 1:3], axis=-1)
    lat = np.radians(station.lat.to_numpy())
    lon = np.radians(station.lon.to_numpy())
    # Matrices are ordered [receiving station, source station].
    dlat, dlon = lat[:, None] - lat[None, :], lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2)**2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2)**2
    distance = 6371.0 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    bearing = np.arctan2(
        np.sin(dlon) * np.cos(lat[:, None]),
        np.cos(lat[None, :]) * np.sin(lat[:, None])
        - np.sin(lat[None, :]) * np.cos(lat[:, None]) * np.cos(dlon),
    )
    distance_weights = np.where((distance > 0) & (distance <= config["radius_km"]),
                                np.exp(-distance / config["distance_decay_km"]), 0).astype("float32")
    country = station.country.to_numpy(dtype=str)
    print("Training station counts:", station.country.value_counts().to_dict())
    print("Candidate cross-border links:", int(((distance_weights > 0) & (country[:, None] != country)).sum()))
    return dict(dense=dense, station=station, clock=clock, origin=origin, has_history=has_history,
                persistence=persistence, eligible_origin=has_history & weather_ok & fire_ok,
                speed=speed, val=val, test=test, config=config, countries=country,
                distance=distance_weights, sin_bearing=np.sin(bearing), cos_bearing=np.cos(bearing))


def samples(prepared, horizon):
    clock, origin = prepared["clock"], prepared["origin"]
    valid_range = origin + horizon < len(clock)
    actual = np.full(prepared["has_history"].shape, np.nan, dtype=np.float32)
    actual[valid_range] = prepared["dense"][origin[valid_range] + horizon, :, 0]
    ok = prepared["eligible_origin"] & np.isfinite(actual)
    t0 = clock.take(origin)
    tt = t0 + pd.Timedelta(hours=horizon)
    val, test = prepared["val"], prepared["test"]
    # Forecasts in validation/test start after the preceding model-selection cutoff.
    splits = {
        "train": np.flatnonzero(valid_range & (tt < val) & ok.any(axis=1)),
        "validation": np.flatnonzero(valid_range & (t0 >= val) & (tt < test) & ok.any(axis=1)),
        "test": np.flatnonzero(valid_range & (t0 >= test) & ok.any(axis=1)),
    }
    for name, ids in splits.items():
        counts = {country: int(ok[ids][:, prepared["countries"] == country].sum()) for country in ("IN", "PK")}
        print(f"{horizon} h {name}: {counts}")
        if min(counts.values()) == 0:
            raise ValueError(f"No eligible {horizon} h rows in {name} for one or both countries. Check dates and source coverage.")
    return actual, ok, splits


def scaling(prepared, target_country):
    train_hours = prepared["clock"] < prepared["val"]
    raw = prepared["dense"][train_hours]
    if target_country is not None:
        raw = raw[:, prepared["countries"] == target_country]
    means, scales = [], []
    for channel in range(raw.shape[-1]):
        values = raw[..., channel]
        values = values[np.isfinite(values)]
        means.append(float(values.mean()) if len(values) else 0.0)
        scales.append(max(float(values.std()), 1e-6) if len(values) else 1.0)
    return np.array(means, dtype=np.float32), np.array(scales, dtype=np.float32)


def fit_graph(prepared, actual, ok, splits, graph, seed, *, no_fire=False,
              block_border=False, target_country=None, hide_indian_pm=False, persistence_skip=False,
              epoch_log=None, prediction_splits=("validation", "test")):
    import copy
    import torch
    from torch import nn

    cfg = prepared["config"]
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    # CPU is the default for reproducibility and support across notebook kernels.
    device = torch.device(cfg.get("device", "cpu"))
    countries = prepared["countries"]
    india = countries == "IN"
    country_targets = countries == target_country if target_country else np.ones(len(countries), dtype=bool)
    pk_pair = target_country == "PK"
    cross_border = countries[:, None] != countries[None, :]
    base = prepared["distance"].copy()
    if block_border:
        base[cross_border] = 0
    cutoff = np.cos(np.radians(cfg["direction_tolerance_deg"]))
    speed_threshold = cfg["calm_threshold_ms"]
    mu, sd = scaling(prepared, target_country)
    history_offsets = np.arange(-LOOKBACK, 0)
    n_sites = len(countries)
    eye = np.eye(n_sites, dtype=np.float32)

    class TemporalGraph(nn.Module):
        def __init__(self):
            super().__init__()
            width = cfg["hidden_size"]
            self.encoder = nn.GRU(prepared["dense"].shape[-1] * 2, width, batch_first=True)
            self.head = nn.Sequential(nn.Linear(width * 2, width), nn.ReLU(), nn.Linear(width, 1))
            if persistence_skip:
                # Start with zero correction, so the initial forecast is persistence.
                nn.init.zeros_(self.head[-1].weight)
                nn.init.zeros_(self.head[-1].bias)

        def forward(self, history, adjacency, anchor=None):
            b, t, n, f = history.shape
            seq = history.transpose(1, 2).reshape(b * n, t, f)
            _, state = self.encoder(seq)
            local = state[-1].reshape(b, n, -1)
            neighbors = torch.bmm(adjacency, local)
            output = self.head(torch.cat([local, neighbors], dim=-1)).squeeze(-1)
            return output if anchor is None else anchor + output

    def batch_inputs(ids, training_context):
        offsets = prepared["origin"][ids, None] + history_offsets[None, :]
        raw = prepared["dense"][offsets]
        present = np.isfinite(raw)
        source_ok = prepared["has_history"][ids].copy()
        if target_country == "IN" and training_context:
            present[:, :, ~india, :] = False
            source_ok[:, ~india] = False
        if pk_pair:
            # Both arms use the same Indian nodes and wind/fire inputs. Source
            # availability for Indian nodes depends only on ERA5, never on PM.
            source_ok[:, india] = np.isfinite(raw[:, -1, india, 1:3]).all(axis=-1)
            if hide_indian_pm:
                present[:, :, india, 0] = False
        if no_fire:
            present[..., 3:] = False
        features = np.where(present, (raw - mu) / sd, 0).astype(np.float32)
        features = np.concatenate([features, present.astype(np.float32)], axis=-1)
        if graph == "none":
            adjacency = np.broadcast_to(eye, (len(ids), n_sites, n_sites)).copy()
        elif graph == "distance":
            adjacency = base[None, :, :] * source_ok[:, None, :]
        else:
            u, v = raw[:, -1, :, 1], raw[:, -1, :, 2]
            direction = np.arctan2(u, v)
            alignment = (np.sin(direction)[:, None, :] * prepared["sin_bearing"]
                         + np.cos(direction)[:, None, :] * prepared["cos_bearing"])
            source_wind = np.isfinite(u) & np.isfinite(v) & ((u != 0) | (v != 0))
            wind = base * np.where((alignment >= cutoff) & source_wind[:, None, :], alignment, 0)
            if graph == "switching":
                receiver_speed = prepared["speed"][ids]
                adjacency = np.where(receiver_speed[:, :, None] < speed_threshold, base, wind)
            elif graph == "wind":
                adjacency = wind
            else:
                raise ValueError(f"Unknown graph {graph!r}")
            adjacency *= source_ok[:, None, :]
        if graph != "none":
            adjacency = adjacency + eye
            adjacency /= adjacency.sum(axis=-1, keepdims=True)
        anchor = None
        if persistence_skip:
            last_pm = prepared["persistence"][ids]
            anchor_known = np.isfinite(last_pm)
            if hide_indian_pm:
                anchor_known[:, india] = False
            if target_country == "IN" and training_context:
                anchor_known[:, ~india] = False
            # Unobserved nodes fall back to the training mean in standardized units.
            normalized = np.where(anchor_known, (last_pm - mu[0]) / sd[0], 0)
            anchor = torch.as_tensor(normalized, dtype=torch.float32, device=device)
        return (torch.as_tensor(features, dtype=torch.float32, device=device),
                torch.as_tensor(adjacency, dtype=torch.float32, device=device), anchor)

    net = TemporalGraph().to(device)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["learning_rate"])
    batch_size = cfg["batch_size"]
    best, best_state, best_epoch = np.inf, None, 0
    # Every variant starts from the same randomly selected training origins at this seed.
    train = splits["train"]
    train = train[ok[train][:, country_targets].any(axis=1)]
    if not len(train):
        raise ValueError(f"No eligible training origins for {target_country or 'the joint model'}.")
    cap = cfg["max_train_origins"]
    if cap is not None and len(train) > cap:
        train = rng.choice(train, cap, replace=False)

    def predict(ids, validation=False):
        net.eval()
        with torch.no_grad():
            chunks = [net(*batch_inputs(ids[i:i + batch_size], validation)).cpu().numpy()
                      for i in range(0, len(ids), batch_size)]
        return np.maximum(np.concatenate(chunks) * sd[0] + mu[0], 0)

    val_ids = splits["validation"]
    mask_val = ok[val_ids] & country_targets[None, :]
    if not mask_val.any():
        raise ValueError(f"No eligible validation targets for {target_country or 'the joint model'}.")
    def log_epoch(epoch, train_mae, validation_mae):
        if epoch_log is not None:
            epoch_log.append(dict(epoch=epoch, train_mae=train_mae, validation_mae=validation_mae))
            print(f"Epoch {epoch:02d} | train MAE {train_mae:.2f} | validation MAE {validation_mae:.2f}",
                  flush=True)

    if persistence_skip:
        # Keep persistence itself eligible for selection (epoch 0).
        prediction = predict(val_ids, validation=True)
        best = float(np.abs(prediction[mask_val] - actual[val_ids][mask_val]).mean())
        best_state = copy.deepcopy(net.state_dict())
        if epoch_log is not None:
            mask = ok[train] & country_targets[None, :]
            anchor_error = np.abs(prepared["persistence"][train][mask] - actual[train][mask])
            log_epoch(0, float(anchor_error.mean()), best)
    for epoch in range(1, cfg["epochs"] + 1):
        net.train()
        order = rng.permutation(train)
        train_error_sum = 0.0
        train_count = 0
        for start in range(0, len(order), batch_size):
            ids = order[start:start + batch_size]
            mask = ok[ids] & country_targets[None, :]
            if not mask.any():
                continue
            output = net(*batch_inputs(ids, True))
            y = torch.as_tensor((actual[ids][mask] - mu[0]) / sd[0], dtype=torch.float32, device=device)
            selected = output[torch.as_tensor(mask, device=device)]
            loss = nn.functional.l1_loss(selected, y)
            if epoch_log is not None:
                with torch.no_grad():
                    forecast = torch.clamp_min(selected.detach() * sd[0] + mu[0], 0)
                    train_error_sum += float((forecast - (y * sd[0] + mu[0])).abs().sum().item())
                    train_count += y.numel()
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1)
            optimizer.step()
        prediction = predict(val_ids, validation=True)
        score = float(np.abs(prediction[mask_val] - actual[val_ids][mask_val]).mean())
        if epoch_log is not None:
            log_epoch(epoch, train_error_sum / train_count, score)
        if score < best:
            best, best_epoch = score, epoch
            best_state = copy.deepcopy(net.state_dict())
        if epoch - best_epoch >= cfg["patience"]:
            break
    if best_state is None:
        raise RuntimeError("Training produced no finite validation score.")
    net.load_state_dict(best_state)
    return {name: predict(splits[name], validation=(name == "validation"))
            for name in prediction_splits}, best, best_epoch


def fit_baselines(prepared, actual, ok, splits, seed):
    from sklearn.ensemble import HistGradientBoostingRegressor

    features = prepared["dense"][prepared["origin"] - 1, :, 1:]
    p = prepared["persistence"]
    previous_day = prepared["dense"][prepared["origin"] - LOOKBACK, :, 0]
    previous_day = np.where(np.isfinite(previous_day), previous_day, p)
    x = np.concatenate([p[..., None], previous_day[..., None], features], axis=-1)
    train = splits["train"]
    estimator = HistGradientBoostingRegressor(max_iter=100, early_stopping=False,
                                               min_samples_leaf=20, random_state=seed)
    estimator.fit(x[train][ok[train]], actual[train][ok[train]])
    output = {}
    for split in ("validation", "test"):
        ids = splits[split]
        tree = np.maximum(estimator.predict(x[ids].reshape(-1, x.shape[-1])), 0).reshape(len(ids), -1)
        output[split] = {"Persistence": p[ids], "Previous day": previous_day[ids], "HistGradientBoosting": tree}
    return {m: {s: output[s][m] for s in output} for m in output["test"]}


def prediction_table(p, actual, ok, splits, predictions, model, seed, horizon, run_id, best_epoch=None):
    station = p["station"]
    frames = []
    for name, pred in predictions.items():
        ids = splits[name]
        mask = ok[ids]
        if model in PAKISTAN_TARGET_MODELS:
            mask = mask & (p["countries"][None, :] == "PK")
        elif model == "India-trained switching" and name == "validation":
            mask = mask & (p["countries"][None, :] == "IN")
        ri, j = np.where(mask)
        i = ids[ri]
        origin = p["clock"].take(p["origin"][i])
        if not np.isfinite(pred[ri, j]).all():
            raise ValueError(f"Non-finite predictions in {model}, horizon {horizon}, {name}.")
        frames.append(pd.DataFrame({
            "run_id": run_id, "model": model, "seed": seed, "split": name, "horizon_h": horizon,
            "origin_time": origin, "target_time": origin + pd.Timedelta(hours=horizon),
            "site_id": station.index.to_numpy()[j], "country": p["countries"][j],
            "lat": station.lat.to_numpy()[j], "lon": station.lon.to_numpy()[j],
            "regime": np.where(p["speed"][i, j] < p["config"]["calm_threshold_ms"], "calm", "windy"),
            "wind_u": p["dense"][p["origin"][i] - 1, j, 1],
            "wind_v": p["dense"][p["origin"][i] - 1, j, 2],
            "actual": actual[i, j], "prediction": pred[ri, j], "best_epoch": best_epoch,
        }))
    return pd.concat(frames, ignore_index=True)


def artifact_folder(root):
    return root / "data/processed/experiments/crossborder_2025"


def input_version(root):
    versions = {}
    for name in (PANEL, COVARIATES):
        path = root / "data/processed" / name
        if not path.is_file():
            raise FileNotFoundError(f"Complete Notebook 15 first. Missing {path}.")
        info = path.stat()
        versions[name] = {"bytes": info.st_size, "mtime_ns": info.st_mtime_ns}
    return versions


def train_experiment(root, config, phase):
    if phase not in ("core", "ablations", "residual"):
        raise ValueError(f"Unknown training phase: {phase}")
    out = artifact_folder(root)
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / "protocol.json"
    source = input_version(root)
    if phase == "core":
        run_id = uuid4().hex
        models = {"GRU": "none", "Distance graph": "distance",
                  "Wind graph": "wind", "Switching graph": "switching"}
    else:
        if not manifest.is_file() or not (out / "core_predictions.csv.gz").is_file():
            raise FileNotFoundError("Complete Notebook 17a first.")
        protocol = json.loads(manifest.read_text())
        if protocol["source"] != source:
            raise ValueError("The fused file changed. Rerun 17a to share the same data with 17b.")
        config, run_id = protocol["config"], protocol["run_id"]
        models = {
            PAIR_WITHOUT: "switching",
            PAIR_WITH: "switching",
            "Switching without fires": "switching",
            "Switching without cross-border edges": "switching",
        }
        if config["run_india_transfer"]:
            models["India-trained switching"] = "switching"
        if phase == "residual":
            models = dict.fromkeys((RESIDUAL_SWITCHING, RESIDUAL_WITHOUT, RESIDUAL_WITH), "switching")
    p = prepare(root, config)
    destination = out / f"{phase}_predictions.csv.gz"
    staging = out / f".{phase}_{uuid4().hex}.csv.gz"
    wrote_header = False
    try:
        with gzip.open(staging, "wt", encoding="utf-8", newline="") as stream:
            for horizon in config["horizons"]:
                actual, ok, splits = samples(p, horizon)
                for seed in config["seeds"]:
                    if phase == "core":
                        for model, preds in fit_baselines(p, actual, ok, splits, seed).items():
                            table = prediction_table(p, actual, ok, splits, preds, model, seed, horizon, run_id)
                            table.to_csv(stream, header=not wrote_header, index=False)
                            wrote_header = True
                    for model, graph in models.items():
                        preds, score, epoch = fit_graph(
                            p, actual, ok, splits, graph, seed,
                            no_fire=model == "Switching without fires",
                            block_border=model == "Switching without cross-border edges",
                            target_country=("PK" if model in PAKISTAN_TARGET_MODELS
                                            else "IN" if model == "India-trained switching" else None),
                            hide_indian_pm=model in HIDE_INDIAN_PM_MODELS,
                            persistence_skip=phase == "residual",
                        )
                        table = prediction_table(p, actual, ok, splits, preds, model, seed, horizon, run_id, epoch)
                        table.to_csv(stream, header=not wrote_header, index=False)
                        wrote_header = True
                        print(f"{horizon} h / seed {seed} / {model}: validation MAE {score:.2f} (epoch {epoch})", flush=True)
        if input_version(root) != source:
            raise RuntimeError("The fused file changed during training. Rerun with a stable input.")
        staging.replace(destination)
        if phase == "core":
            protocol = {"run_id": run_id, "source": source, "config": config}
            train_pm = p["dense"][p["clock"] < p["val"], :, 0]
            protocol["spike_threshold"] = {
                c: float(np.nanquantile(train_pm[:, p["countries"] == c], 0.9)) for c in ("IN", "PK")
            }
            protocol["stations"] = p["station"].country.value_counts().to_dict()
            tmp = out / f".protocol_{run_id}.json"
            tmp.write_text(json.dumps(protocol, indent=2), encoding="utf-8")
            tmp.replace(manifest)
        print("Saved:", destination)
    finally:
        staging.unlink(missing_ok=True)


def load_predictions(root, phase, *, models=None, split=None):
    out = artifact_folder(root)
    with (out / "protocol.json").open(encoding="utf-8") as stream:
        protocol = json.load(stream)
    file = out / f"{phase}_predictions.csv.gz"
    if not file.exists():
        nb = {"core": "17a", "ablations": "17b", "residual": "20"}[phase]
        raise FileNotFoundError(f"Finish Notebook {nb} to produce {file.name}.")
    read_args = dict(dtype={"run_id": "string"}, parse_dates=["origin_time", "target_time"])
    if models is None and split is None:
        pred = pd.read_csv(file, **read_args)
    else:
        parts = []
        with pd.read_csv(file, chunksize=150_000, **read_args) as chunks:
            for chunk in chunks:
                if models is not None:
                    chunk = chunk.loc[chunk.model.isin(models)]
                if split is not None:
                    chunk = chunk.loc[chunk.split.eq(split)]
                if not chunk.empty:
                    parts.append(chunk)
        if not parts:
            raise ValueError(f"No requested prediction rows in {file.name}.")
        pred = pd.concat(parts, ignore_index=True)
    if set(pred.run_id) != {protocol["run_id"]}:
        raise ValueError(f"{file.name} and the saved 17a protocol are from different runs.")
    if pred.duplicated(["model", "seed", *SEED_COLUMNS]).any():
        raise ValueError(f"Duplicate forecast rows in {file.name}.")
    pred["error"] = pred.prediction - pred.actual
    pred["AE"] = pred.error.abs()
    pred["SE"] = pred.error.pow(2)
    pred["spike"] = pred.actual.ge(pred.country.map(protocol["spike_threshold"]))
    return pred, protocol


def metric_table(pred, subsets=()):
    group = ["model", "horizon_h", "seed", *subsets]
    result = pred.groupby(group, observed=True, as_index=False).agg(
        n=("actual", "size"), stations=("site_id", "nunique"),
        MAE=("AE", "mean"), MSE=("SE", "mean"), bias=("error", "mean"),
    )
    result["RMSE"] = result.pop("MSE").pow(0.5)
    return result


def seed_summary(metrics, subsets=()):
    group = ["model", "horizon_h", *subsets]
    return metrics.groupby(group, observed=True, as_index=False).agg(
        MAE=("MAE", "mean"), RMSE=("RMSE", "mean"), MAE_sd=("MAE", "std"),
        RMSE_sd=("RMSE", "std"), seed_count=("seed", "nunique"),
        n_per_seed=("n", "min"), stations=("stations", "max"),
    )


def paired_gains(reference, candidate, label, subsets=()):
    keys = ["seed", *SEED_COLUMNS]
    joined = reference[keys + [*subsets, "actual", "AE"]].merge(
        candidate[keys + ["actual", "AE"]], on=keys, how="outer",
        suffixes=("_ref", "_new"), validate="one_to_one", indicator=True,
    )
    if joined.empty or not joined["_merge"].eq("both").all():
        raise ValueError(f"{label}: both models must score the exact same rows.")
    if not np.allclose(joined.actual_ref, joined.actual_new):
        raise ValueError(f"{label}: actual PM2.5 values differ across prediction files.")
    joined["gain"] = joined.AE_ref - joined.AE_new
    result = joined.groupby(["horizon_h", "seed", *subsets], observed=True, as_index=False).agg(
        gain=("gain", "mean"), n=("gain", "size")
    )
    result.insert(0, "comparison", label)
    return result
