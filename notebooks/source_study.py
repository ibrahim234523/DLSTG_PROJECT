"""Shared data preparation, models and paired scoring for notebooks 25–31."""
from pathlib import Path
from contextlib import contextmanager
import hashlib
import json
import os
import sys
import tempfile

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neighbors import BallTree
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = next((p for p in [HERE, *HERE.parents, Path.home() / "Desktop" / "DLSTG_PROJECT"]
             if (p / "notebooks/crossborder_training.py").is_file() and (p / "data/processed").exists()), None)
if ROOT is None:
    raise FileNotFoundError("Extract the whole folder inside DLSTG_PROJECT or put DLSTG_PROJECT on the Desktop.")
sys.path.insert(0, str(ROOT / "notebooks"))
from crossborder_training import prepare, samples

DATA = ROOT / "data/processed"
QC = DATA / "experiments/crossborder_2025_tuning"
PROTOCOL = QC / "21_protocol.json"
PANEL = QC / "21_qc_panel_2025.csv"
FIRES = [ROOT / f"data/crop_fires/firms/viirs-snpp_2025_{c}.csv" for c in ("India", "Pakistan")]
OUT = HERE / "results"
SEEDS = (7, 21, 42)
REPEATS = (101, 202, 303)
HORIZONS = (24, 48, 72)
FOLDS = {
    "main": ("2025-10-01", "2025-11-01", "2026-01-01"),
    "September": ("2025-08-01", "2025-09-01", "2025-10-01"),
    "October": ("2025-09-01", "2025-10-01", "2025-11-01"),
}
SPLITS = ("train", "validation", "test")
BATCH = 32
EPOCHS = 25
PATIENCE = 7
RATE = 0.0003
CAP = 1800


@contextmanager
def atomic(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        yield tmp
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(frame, name):
    with atomic(OUT / name) as tmp:
        frame.to_csv(tmp, index=False)


def fingerprint():
    digest = hashlib.sha256(Path(__file__).read_bytes())
    for path in [PROTOCOL, PANEL, DATA / "crossborder_covariates_hourly_2025.csv",
                 ROOT / "notebooks/crossborder_training.py", *FIRES]:
        stat = path.stat()
        digest.update(f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}".encode())
    digest.update(str((SEEDS, REPEATS, EPOCHS, CAP)).encode())
    return digest.hexdigest()[:16]


def vegetation(p):
    """At bin t use detections in [t-24h,t) and station wind at t. Forecast inputs end at t0-1."""
    station = p["station"]
    clock = p["clock"]
    coords = np.radians(station[["lat", "lon"]].to_numpy())
    tree = BallTree(coords, metric="haversine")
    shape = (len(clock), len(station))
    result = np.zeros((*shape, 7), dtype=np.float32)
    # One extra day makes the first history complete.
    start = clock[0] - pd.Timedelta(days=1)
    span = len(clock) + 24
    records = []
    for path in FIRES:
        f = pd.read_csv(path, dtype={"acq_time": str}, usecols=[
            "type","confidence","acq_date","acq_time","latitude","longitude","frp"])
        times = pd.to_datetime(f.acq_date + f.acq_time.str.zfill(4), format="%Y-%m-%d%H%M", utc=True)
        keep = times.between(start, clock[-1] + pd.Timedelta(hours=1), inclusive="left")
        valid = keep & f.type.eq(0) & f.confidence.isin(["n","h"]) & f.frp.ge(0)
        records.append(dict(source=path.name, total=int(keep.sum()), retained=int(valid.sum())))
        f = f.loc[valid]
        bins = ((times[valid] - start) // pd.Timedelta(hours=1)).to_numpy()
        power = f.frp.to_numpy()
        points = np.radians(f[["latitude","longitude"]].to_numpy())
        # Chunk the spatial join to keep memory bounded on a laptop.
        for begin in range(0, len(f), 6000):
            chunk = points[begin:begin+6000]
            group, distance = tree.query_radius(chunk, r=200/6371, return_distance=True)
            ids = np.repeat(np.arange(len(chunk)), [len(g) for g in group])
            if not len(ids):
                continue
            nodes = np.concatenate(group)
            km = 6371 * np.concatenate(distance)
            hours = bins[begin + ids]
            frp = power[begin + ids]
            for k, radius in enumerate((50, 100, 200)):
                use = km <= radius
                indices = (hours[use], nodes[use])
                for j, values in enumerate((1, frp[use])):
                    hist = np.zeros((span, shape[1]), dtype=np.float64)
                    np.add.at(hist, indices, values)
                    cum = np.vstack([np.zeros(shape[1]), hist.cumsum(axis=0)])
                    result[..., 2*k+j] += cum[24:-1] - cum[:-25]
            # Project fire-to-receiver direction onto the receiver wind, within 200 km.
            lat, lon = chunk[ids].T
            dest_lat, dest_lon = coords[nodes].T
            dx = np.sin(dest_lon-lon)*np.cos(dest_lat)
            dy = np.cos(lat)*np.sin(dest_lat)-np.sin(lat)*np.cos(dest_lat)*np.cos(dest_lon-lon)
            length = np.maximum(np.hypot(dx,dy), 1e-10)
            weight = frp*np.exp(-km/100) / length
            for lag in range(1, 25):
                t = hours + lag - 24
                sel = (t >= 0) & (t < len(clock))
                ti, ni = t[sel], nodes[sel]
                u,v = p["dense"][ti,ni,1:3].T
                projection = (u*dx[sel] + v*dy[sel])/np.maximum(np.hypot(u,v), 1e-6)
                strength = weight[sel]*np.maximum(np.nan_to_num(projection),0)
                np.add.at(result[...,6], (ti,ni), strength)
    return result, records


def panel(fold="main"):
    val, test, end = FOLDS[fold]
    cfg = json.loads(PROTOCOL.read_text())["config"]
    cfg.update(validation_start=val, test_start=test, end=end, horizons=list(HORIZONS))
    p = prepare(ROOT, cfg, panel_path=PANEL)
    p["fold"] = fold
    p["version"] = fingerprint()
    cache = OUT / "cache" / f"fire_{fold}_{p['version']}.npz"
    if not cache.exists():
        fire, records = vegetation(p)
        with atomic(cache) as tmp, tmp.open("wb") as stream:
            np.savez_compressed(stream, features=fire, records=json.dumps(records))
    with np.load(cache) as z:
        fire = z["features"]
        save(pd.DataFrame(json.loads(str(z["records"]))), f"fire_inventory_{fold}.csv")
    if not np.isfinite(fire).all() or (fire < -0.001).any():
        raise ValueError("Invalid fire features")
    p["fire"] = np.maximum(fire,0)
    p["dense"][...,3:5] = p["fire"][...,:2]
    p["eligible_origin"] = p["has_history"] & np.isfinite(p["dense"][p["origin"]-1,:,1:]).all(-1)
    p["pk"] = np.flatnonzero(p["countries"]=="PK")
    p["india"] = np.flatnonzero(p["countries"]=="IN")
    return p


class Study:
    """One horizon with common Pakistani targets. Each row is an origin and a station."""
    def __init__(self, p, horizon):
        self.p, self.h = p, horizon
        self.pk, self.india = p["pk"], p["india"]
        self.clock, self.origin = p["clock"], p["origin"]
        y, ok, splits = samples(p, horizon)
        self.y, self.ok = y[:,self.pk], ok[:,self.pk]
        self.ids = {s: ids[self.ok[ids].any(1)] for s, ids in splits.items()}
        self.anchor = p["persistence"][:, self.pk]
        self.key = f"{p['fold']}_{horizon}h"
        self.rows = {}
        start, val, test = self.clock[0], p["val"], p["test"]
        end = self.clock[-1]+pd.Timedelta(hours=1)
        for split, low, high in zip(SPLITS, [start,val,test], [val,test,end]):
            ids = self.ids[split]
            i,j = np.where(self.ok[ids])
            i = ids[i]
            if len(i)==0:
                raise ValueError(f"Empty {split} split in {self.key}")
            self.rows[split] = (i,j)
            origins = self.clock[self.origin[i]]
            targets = self.clock[self.origin[i]+horizon]
            assert origins.min() >= low and targets.max() < high
            assert (targets-origins == pd.Timedelta(hours=horizon)).all()
            assert np.isfinite(self.y[i,j]).all() and np.isfinite(self.anchor[i,j]).all()
            assert (self.origin[i] >= 24).all()
        for a,b in zip(SPLITS,SPLITS[1:]):
            assert self.origin[self.ids[a][-1]] + horizon < self.origin[self.ids[b][0]]
        train = p["dense"][self.clock<val][:,self.pk,0]
        self.median = float(np.nanmedian(train))
        self.high = float(np.nanquantile(train,.9))

    def train_ids(self, seed):
        available = self.ids["train"]
        if len(available) <= CAP:
            return available.copy()
        return np.random.default_rng(seed).choice(available, CAP, replace=False)

    def audit(self):
        records = []
        for split in SPLITS:
            plans = [("all",0,self.ids[split])]
            if split=="train":
                plans += [("GRU",s,self.train_ids(s)) for s in SEEDS]
            for family,seed,ids in plans:
                mask = self.ok[ids]
                t = self.origin[ids]
                assert np.unique(ids).size==len(ids)
                assert np.isin(ids,self.ids[split]).all()
                records.append(dict(fold=self.p["fold"], hours=self.h, split=split,
                    selection=family, seed=seed, origins=len(t), stations=int(mask.any(0).sum()),
                    forecasts=int(mask.sum()), first_origin=self.clock[t.min()],
                    last_target=self.clock[t.max()+self.h], first_input=self.clock[t.min()-24],
                    last_input=self.clock[t.max()-1]))
        return pd.DataFrame(records)

    def metadata(self, split):
        i,j = self.rows[split]
        nodes = self.p["station"].iloc[self.pk[j]]
        return pd.DataFrame(dict(site_id=nodes.index, origin_time=self.clock[self.origin[i]],
            target_time=self.clock[self.origin[i]+self.h], actual=self.y[i,j], latest=self.anchor[i,j],
            lat=nodes.lat.to_numpy(), lon=nodes.lon.to_numpy(), wind=self.p["speed"][i,self.pk[j]]))


def audit_all():
    tables = []
    for fold in FOLDS:
        p = panel(fold)
        for h in HORIZONS if fold=="main" else (24,):
            tables.append(Study(p,h).audit())
    table = pd.concat(tables,ignore_index=True)
    save(table, "split_audit.csv")
    return table


# Each variant always sees local history, availability and time of day.
# Flags D, I, W and F select domestic peers, Indian peers, wind and vegetation fires.
VARIANTS = dict(A="", B="D", C="DI", D="DW", E="DF", F="DIW", G="DIF", H="DWF", I="DIWF")
PAIRS = [("A","B"),("B","C"),("B","D"),("B","E"),("D","F"),("E","G"),
         ("H","I"),("F","I"),("G","I"),("Persistence","I")]


def row_mean(values):
    n = np.isfinite(values).sum(-1)
    return np.divide(np.nansum(values,axis=-1), n, out=np.full(n.shape,np.nan,np.float32), where=n>0)


def summarize_history(x):
    present = np.isfinite(x)
    age = np.argmax(present[...,::-1],axis=-1)+1
    latest = np.take_along_axis(x, (24-age)[...,None], axis=-1)[...,0]
    recent = row_mean(x[...,-6:])
    trend = recent-row_mean(x[...,-12:-6])
    return np.stack([latest,recent,trend,row_mean(x),np.where(present.any(-1),age,25)],-1).astype("f")


class Features:
    def __init__(self, study):
        self.study = study
        p = study.p
        self.hist = np.lib.stride_tricks.sliding_window_view(p["dense"][...,0],24,axis=0)
        self.history = summarize_history(self.hist[:len(study.origin)])
        self.weights = p["distance"][study.pk]
        self.angles = 2*np.pi*study.clock[study.origin].hour.to_numpy()/24
        self.nearby = {region:self.neighbors(stations) for region,stations in
                       [("D",study.pk),("I",study.india)]}

    def neighbors(self, stations, retain=None, shift=0, permutation=None, direction=0, ids=None):
        s = self.study
        if ids is None:
            ids = np.arange(len(s.origin))
        past = ids - shift
        if past.min()<0:
            raise ValueError("Shift would access data before the study")
        weights = self.weights[:,stations].copy()
        if permutation is not None:
            weights = weights[:,permutation]
        if retain is not None:
            weights *= retain
        valid = s.p["has_history"][past][:,stations]
        features = self.history[past][:,stations]
        if direction:
            # Receiver wind projected onto the bearing from each source.
            u,v = s.p["dense"][s.origin[ids]-1][:,s.pk,1:3].transpose(2,0,1)
            angle = np.arctan2(u,v)
            bearing = np.ix_(s.pk, stations)
            cosine = (np.sin(angle)[...,None]*s.p["sin_bearing"][bearing]
                      +np.cos(angle)[...,None]*s.p["cos_bearing"][bearing])
            weights = weights[None]*np.maximum(direction*np.nan_to_num(cosine),0)
        def average(v):
            return v @ weights.T if weights.ndim==2 else np.einsum("ij,ikj->ik",v,weights)
        means = []
        for channel in (0,2):
            x = features[...,channel]
            keep = valid & np.isfinite(x)
            den = average(keep.astype("f"))
            num = average(np.where(keep,x,0))
            means.append(np.divide(num,den,out=np.full_like(num,np.nan),where=den>0))
        return np.stack(means,axis=-1)

    def design(self, flags, split, *, local=None, domestic=None, india=None, radius=50, upwind=False):
        s = self.study
        i,j = s.rows[split]
        ids = s.ids[split]
        pos = np.searchsorted(ids,i)
        node = s.pk[j]
        pieces = [self.history[i,node] if local is None else local,
                  np.column_stack([np.sin(self.angles[i]), np.cos(self.angles[i])]).astype("f")]
        if "D" in flags:
            pieces.append(self.nearby["D"][i,j] if domestic is None else domestic[pos,j])
        if "I" in flags:
            pieces.append(self.nearby["I"][i,j] if india is None else india[pos,j])
        if "W" in flags:
            pieces.append(s.p["dense"][s.origin[i]-1,node,1:3])
        if "F" in flags:
            start = 2*(50,100,200).index(radius)
            pieces.append(s.p["fire"][s.origin[i]-1,node,start:start+2])
        if upwind:
            pieces.append(s.p["fire"][s.origin[i]-1,node,6:7])
        return np.column_stack(pieces)

    def fit(self, flags, seed, **kwargs):
        s = self.study
        i,j = s.rows["train"]
        model = HistGradientBoostingRegressor(loss="absolute_error", learning_rate=.1,
            max_iter=120, max_leaf_nodes=15, early_stopping=False, random_state=seed)
        x = self.design(flags,"train",**kwargs)
        with threadpool_limits(limits=3):
            model.fit(x, s.y[i,j]-s.anchor[i,j])
        return model

    def predict(self, model, flags, split, **kwargs):
        x = self.design(flags,split,**kwargs)
        # A 24-hour local outage removes the anchor. Fall back to a domestic peer
        # mean, then the training median, identically in the two India arms.
        anchor = x[:,0].copy()
        if "D" in flags:
            anchor = np.where(np.isfinite(anchor),anchor,x[:,7])
        anchor = np.where(np.isfinite(anchor),anchor,self.study.median)
        x[:,0] = anchor
        with threadpool_limits(limits=3):
            return np.maximum(anchor+model.predict(x),0).astype("f")


def scores(y,pred):
    diff = pred.astype(float) - y
    return dict(n=len(y), mae=np.abs(diff).mean(), rmse=np.sqrt(np.mean(diff**2)), bias=diff.mean())


def result_path(s, name, seed):
    return OUT / "predictions" / f"{s.p['version']}_{s.key}_{name}_{seed}.npz"


def store_run(s, name, seed, values):
    for split in ("validation","test"):
        y = s.y[s.rows[split]]
        if values[split].shape != y.shape or not np.isfinite(values[split]).all():
            raise ValueError(f"Invalid forecast alignment for {name} {split}")
    with atomic(result_path(s,name,seed)) as tmp, tmp.open("wb") as stream:
        np.savez_compressed(stream, **values)


def get_run(s, name, seed):
    path = result_path(s,name,seed)
    if not path.exists():
        raise FileNotFoundError(f"Missing {name} ({s.key}, seed {seed}). Run earlier notebooks first.")
    with np.load(path) as data:
        return dict(data)


def fit_trees(s, names):
    features = Features(s)
    for seed in SEEDS:
        for name in ["Persistence","Calibrated",*names]:
            if result_path(s,name,seed).exists():
                continue
            flags = VARIANTS.get(name, "DIWF")
            opts = dict(radius={"100km":100,"200km":200}.get(name,50), upwind=name=="Upwind")
            predictions = {}
            if name in ("Persistence","Calibrated"):
                val = s.rows["validation"]
                offset = np.median(s.y[val]-s.anchor[val]) if name=="Calibrated" else 0
                for split in ("validation","test"):
                    predictions[split] = np.maximum(s.anchor[s.rows[split]]+offset,0)
            else:
                model = features.fit(flags,seed,**opts)
                for split in ("validation","test"):
                    predictions[split] = features.predict(model,flags,split,**opts)
            store_run(s,name,seed,predictions)
            print(s.key,seed,name,flush=True)


def evaluate(s, names, pairs, prefix):
    """Paired differences use the same ordered rows. Bootstrap whole target weeks."""
    rows, gains, weekly, intervals = [], [], [], []
    for split in ("validation","test"):
        meta = s.metadata(split)
        y = meta.actual.to_numpy()
        weeks = meta.target_time.dt.normalize()-pd.to_timedelta(meta.target_time.dt.weekday,unit="D")
        areas = {"PK":np.ones(len(y),bool),
                 "Lahore":(meta.lat.between(31.35,31.68)&meta.lon.between(74.15,74.58)).to_numpy(),
                 "High":y>=s.high, "Other":y<s.high,
                 "Rise":y-meta.latest.to_numpy()>=50, "Fall":y-meta.latest.to_numpy()<=-50}
        for seed in SEEDS:
            predictions = {name:get_run(s,name,seed)[split] for name in names}
            for area, mask in areas.items():
                if not mask.any():
                    continue
                info = dict(fold=s.p["fold"],hours=s.h,split=split,area=area,seed=seed)
                for name,pred in predictions.items():
                    rows.append(dict(**info, model=name, **scores(y[mask],pred[mask])))
                for ref,cand in pairs:
                    gain = np.abs(y[mask]-predictions[ref][mask])-np.abs(y[mask]-predictions[cand][mask])
                    gains.append(dict(**info,reference=ref,candidate=cand,n=len(gain),gain=gain.mean()))
                    if area=="PK" and split=="test":
                        by_week = pd.Series(gain).groupby(weeks[mask].to_numpy()).agg(["sum","size"])
                        for week, vals in by_week.iterrows():
                            weekly.append(dict(**info,reference=ref,candidate=cand,week=week,
                                               total=vals["sum"],n=int(vals["size"])))
    groups = ["reference","candidate"]
    week_table = pd.DataFrame(weekly).groupby(groups+["week"],as_index=False)[["total","n"]].mean()
    for (ref,cand),group in week_table.groupby(groups):
        rng = np.random.default_rng(24)
        indices = rng.integers(len(group),size=(10000,len(group)))
        draws = group.total.to_numpy()[indices].sum(1)/group.n.to_numpy()[indices].sum(1)
        lo,hi = np.quantile(draws,[.025,.975])
        intervals.append(dict(reference=ref,candidate=cand,weeks=len(group),
            gain=group.total.sum()/group.n.sum(),low=lo,high=hi))
    for suffix, table in [("scores",pd.DataFrame(rows)),("gains",pd.DataFrame(gains)),
                          ("weeks",week_table),("intervals",pd.DataFrame(intervals))]:
        save(table, f"{prefix}_{s.key}_{suffix}.csv")
    return pd.DataFrame(intervals).round(4)


GRAPH_NAMES = ["Pooled","Separate","Gated","Masked"]
GRAPH_PAIRS = [("Pooled","Separate"),("Separate","Gated"),("Masked","Gated"),
               ("Persistence","Gated"),("Calibrated","Gated")]
LAG_NAMES = ["MatchedNow","TravelLag"]


def graph_inputs(s, name):
    p = s.p
    raw = p["dense"].copy()
    raw[...,3:] = np.log1p(raw[...,3:])
    train = raw[s.clock<p["val"]][:,s.pk]
    mean = np.nanmean(train,axis=(0,1),dtype=np.float64).astype("f")
    scale = np.nanstd(train,axis=(0,1),dtype=np.float64).clip(1e-6).astype("f")
    if name=="Masked":
        raw[:,s.india,0] = np.nan
    x = np.concatenate([np.nan_to_num((raw-mean)/scale),np.isfinite(raw)],axis=-1)
    return x.astype("f"),float(scale[0])


def graph_edges(s, ids, timing=False):
    p = s.p
    cfg = p["config"]
    u,v = p["dense"][s.origin[ids]-1,:,1:3].transpose(2,0,1)
    speed = np.hypot(u,v)
    direction = np.arctan2(u,v)
    alignment = (np.sin(direction)[:,None,:]*p["sin_bearing"][s.pk]
                 + np.cos(direction)[:,None,:]*p["cos_bearing"][s.pk])
    base = p["distance"][s.pk]
    eligible = p["has_history"][ids].copy()
    eligible[:,s.india] = np.isfinite(speed[:,s.india])
    aligned = ((alignment >= np.cos(np.deg2rad(cfg["direction_tolerance_deg"])))
               & (speed[:,None,:]>0))
    flow = base*np.where(aligned,alignment,0)
    calm = speed[:,s.pk,None]<cfg["calm_threshold_ms"]
    weights = np.where(calm,base,flow)*eligible[:,None,:]
    domestic = weights[:,:,s.pk] + np.eye(len(s.pk),dtype="f")
    external = weights[:,:,s.india]
    age = None
    if timing:
        # For an arrival at origin+h, emission time is origin+h-travel. Only
        # source states ending at ages 1..24 are observable in our input.
        dist = -cfg["distance_decay_km"]*np.log(base[:,s.india].clip(1e-10))
        along = speed[:,None,s.india]*alignment[:,:,s.india]
        travel = dist[None]/(3.6*np.maximum(np.nan_to_num(along),.01))
        age = np.rint(travel).astype(int)-s.h
        use = (~calm) & (along>0) & (age>=1) & (age<=24) & (external>0)
        age = age.clip(1,24)
        observed = np.isfinite(p["dense"][s.origin[ids,None,None]-age,s.india[None,None,:],0])
        external = external*use*observed
    return domestic.astype("f"),external.astype("f"),age


def train_graph(s, name, seed):
    import copy
    import torch
    from torch import nn
    torch.manual_seed(seed)
    torch.set_num_threads(min(4,torch.get_num_threads()))
    x, scale = graph_inputs(s,name)
    width = s.p["config"]["hidden_size"]
    timed = name in LAG_NAMES
    pk,ind = torch.as_tensor(s.pk),torch.as_tensor(s.india)

    class Network(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = nn.GRU(10,width,batch_first=True)
            self.gate = nn.Linear(3*width+4,1)
            self.head = nn.Sequential(nn.Linear(3*width,width),nn.ReLU(),nn.Linear(width,1))
            nn.init.zeros_(self.head[-1].weight)
            nn.init.zeros_(self.head[-1].bias)

        def forward(self, hist, d, e, age):
            b,t,n,c = hist.shape
            seq = hist.transpose(1,2).reshape(b*n,t,c)
            states,_ = self.encoder(seq)
            states = states.reshape(b,n,t,width)
            local,foreign = states[:,pk,-1],states[:,ind,-1]
            total = e.sum(-1,keepdim=True)
            home_total = d.sum(-1,keepdim=True)
            home = torch.bmm(d,local)
            if name=="TravelLag":
                # Sparse gather avoids a batch × station × station × hidden tensor.
                a,r,k = torch.where(e>0)
                delayed = states[a,ind[k],24-age[a,r,k]]
                away = torch.zeros_like(home).index_put((a,r),e[a,r,k,None]*delayed,accumulate=True)
            else:
                away = torch.bmm(e,foreign)
            if name=="Pooled":
                home = (home+away)/(home_total+total)
                away = torch.zeros_like(home)
            else:
                home = home/home_total
                away = away/total.clamp_min(1e-8)
            gate = (total>0).float()
            if name not in ("Pooled","Separate"):
                z = torch.cat([local,home,away,hist[:,-1,pk,1:5]],-1)
                gate = gate*torch.sigmoid(self.gate(z))
            correction = self.head(torch.cat([local,home,gate*away],-1)).squeeze(-1)
            return correction,gate.squeeze(-1),(total>0).squeeze(-1)

    net = Network()
    optimizer = torch.optim.Adam(net.parameters(),lr=RATE)
    def batch(ids):
        t = s.origin[ids,None] + np.arange(-24,0)
        d,e,age = graph_edges(s,ids,timed)
        return net(torch.from_numpy(x[t]),torch.from_numpy(d),torch.from_numpy(e),
                   None if age is None else torch.from_numpy(age))

    @torch.no_grad()
    def predict(split):
        net.eval()
        parts = []
        indices = s.ids[split]
        for k in range(0,len(indices),BATCH):
            ids = indices[k:k+BATCH]
            delta,gate,available = batch(ids)
            val = np.maximum(s.anchor[ids]+scale*delta.numpy(),0)
            parts.append(np.stack([val,gate.numpy(),available.numpy()],axis=-1)[s.ok[ids]])
        return np.concatenate(parts)

    train = s.train_ids(seed)
    val = s.rows["validation"]
    best = np.abs(s.anchor[val]-s.y[val]).mean()
    best_epoch, state = 0, copy.deepcopy(net.state_dict())
    log = [(0,float("nan"),float(best))]
    rng = np.random.default_rng(seed)
    for epoch in range(1,EPOCHS+1):
        net.train()
        order = rng.permutation(train)
        total, count = 0.,0
        for k in range(0,len(order),BATCH):
            ids = order[k:k+BATCH]
            mask = s.ok[ids]
            y = torch.from_numpy(((s.y[ids]-s.anchor[ids])[mask])/scale)
            delta,_,_ = batch(ids)
            loss = (delta[torch.from_numpy(mask)]-y).abs().mean()
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),1)
            optimizer.step()
            total += loss.item()*scale*len(y)
            count += len(y)
        score = np.abs(predict("validation")[:,0]-s.y[val]).mean()
        if not np.isfinite(score):
            raise ValueError("Nonfinite validation error")
        log.append((epoch,total/count,float(score)))
        print(f"{s.key} {name} seed {seed} epoch {epoch} | validation {score:.4f}",flush=True)
        if score<best:
            best,best_epoch,state = score,epoch,copy.deepcopy(net.state_dict())
        if epoch-best_epoch>=PATIENCE:
            break
    net.load_state_dict(state)
    result = dict(epoch=best_epoch,log=np.asarray(log), origins=np.sort(s.origin[train]))
    for split in ("validation","test"):
        pred,gate,active = predict(split).T
        result.update({split:pred,split+"_gate":gate,split+"_active":active})
    return result


def fit_graphs(s,names,prefix):
    records = []
    for seed in SEEDS:
        for name in names:
            if not result_path(s,name,seed).exists():
                store_run(s,name,seed,train_graph(s,name,seed))
            run = get_run(s,name,seed)
            assert np.array_equal(run["origins"], np.sort(s.origin[s.train_ids(seed)]))
            for epoch,train,val in run["log"]:
                records.append(dict(model=name,seed=seed,epoch=int(epoch),train_mae=train,
                    validation_mae=val,selected=epoch==int(run["epoch"]),
                    train_rows=s.ok[s.train_ids(seed)].sum(),active_share=run["test_active"].mean()))
    frame = pd.DataFrame(records)
    save(frame,f"{prefix}_{s.key}_epochs.csv")
    return frame[frame.selected]


def frozen_models(features, seed):
    """Refit the exact source-ablation trees without serializing Python objects."""
    models = {}
    for name in ("H","I"):
        flags = VARIANTS[name]
        models[name] = features.fit(flags,seed)
        pred = features.predict(models[name],flags,"test")
        np.testing.assert_allclose(pred,get_run(features.study,name,seed)["test"],rtol=1e-5,atol=.001)
    return models


def outages(s):
    f = Features(s)
    ids = s.ids["test"]
    i,j = s.rows["test"]
    y = s.y[i,j]
    records = []
    for seed in SEEDS:
        models = frozen_models(f,seed)
        def compare(kind,level,repeat,**kwargs):
            without,with_india = [f.predict(models[name],VARIANTS[name],"test",**kwargs)
                                  for name in ("H","I")]
            base,full = scores(y,without),scores(y,with_india)
            records.append(dict(seed=seed,scenario=kind,level=level,mask_seed=repeat,n=len(y),
                without=base["mae"],with_india=full["mae"],gain=base["mae"]-full["mae"],
                rmse_without=base["rmse"],rmse_with=full["rmse"]))
        for repeat in REPEATS:
            order = np.random.default_rng(repeat).permutation(len(s.pk))
            for pct in (100,75,50,25,0):
                keep = np.zeros(len(s.pk),bool)
                keep[order[:round(len(order)*pct/100)]] = True
                summary = f.neighbors(s.pk,retain=keep,ids=ids)
                compare("network",pct,repeat,domestic=summary)
        compare("local",0,0)
        for hours in (6,12,24):
            history = f.hist[i,s.pk[j]].copy()
            history[:,-hours:] = np.nan
            local = summarize_history(history)
            if hours==24:
                assert np.isnan(local[:,0]).all()
            compare("local",hours,0,local=local)
        print("Finished outage tests",seed,flush=True)
    frame = pd.DataFrame(records)
    save(frame,"27_outages.csv")
    return frame.groupby(["scenario","level"])[["without","with_india","gain"]].mean()


def controls(s):
    f = Features(s)
    ids = s.ids["test"]
    y = s.y[s.rows["test"]]
    records = []
    for seed in SEEDS:
        models = frozen_models(f,seed)
        def compare(group,name,reference,pred,repeat=0):
            ref = scores(y,reference)
            cand = scores(y,pred)
            records.append(dict(group=group,control=name,seed=seed,repeat=repeat,
                reference_mae=ref["mae"],gain=ref["mae"]-cand["mae"],**cand))
        actual = get_run(s,"I",seed)["test"]
        compare("frozen","India removed",get_run(s,"H",seed)["test"],actual)
        shifted = f.neighbors(s.india,shift=168,ids=ids)
        compare("frozen","Seven days earlier",f.predict(models["I"],"DIWF","test",india=shifted),actual)
        for repeat in REPEATS:
            order = np.random.default_rng(repeat).permutation(len(s.india))
            shuffled = f.neighbors(s.india,permutation=order,ids=ids)
            compare("frozen","Shuffled coordinates",f.predict(models["I"],"DIWF","test",india=shuffled),
                    actual,repeat)
        # Wind reversal needs a directional model. Flip only the bearing weights.
        direction = f.neighbors(s.india,direction=1,ids=s.ids["train"])
        directed = f.fit("DIWF",seed,india=direction)
        forecasts = []
        for sign in (1,-1):
            summary = f.neighbors(s.india,direction=sign,ids=ids)
            forecasts.append(f.predict(directed,"DIWF","test",india=summary))
        compare("directional","Reversed wind",forecasts[1],forecasts[0])
        # Reserve the same number of PK nodes as Indian nodes and remove them
        # from the common base before adding either group. No target self-edge.
        for repeat in REPEATS:
            reserve = np.random.default_rng(repeat).choice(s.pk,len(s.india),replace=False)
            common = np.setdiff1d(s.pk,reserve)
            base = {split:f.neighbors(common,ids=s.ids[split]) for split in ("train","test")}
            def fit_extra(stations):
                options = {split:dict(domestic=base[split],india=f.neighbors(stations,ids=s.ids[split]))
                           for split in ("train","test")}
                model = f.fit("DIWF",seed,**options["train"])
                return f.predict(model,"DIWF","test",**options["test"])
            compare("equal network size","Domestic reserve",fit_extra(reserve),fit_extra(s.india),repeat)
        print("Finished negative controls",seed,flush=True)
    frame = pd.DataFrame(records)
    save(frame,"28_controls.csv")
    return frame.groupby(["group","control"])[["reference_mae","mae","gain"]].mean()


def graph_diagnostics(s):
    meta = s.metadata("test")
    shares = []
    ids = s.ids["test"]
    for k in range(0,len(ids),BATCH):
        block = ids[k:k+BATCH]
        d,e,_ = graph_edges(s,block)
        shares.append((e.sum(-1)/(d.sum(-1)+e.sum(-1)))[s.ok[block]])
    meta["india_weight"] = np.concatenate(shares)
    gate, change, gains = [],[],[]
    for seed in SEEDS:
        run = get_run(s,"Gated",seed)
        masked = get_run(s,"Masked",seed)["test"]
        gate.append(np.where(run["test_active"]>0,run["test_gate"],np.nan))
        change.append(np.abs(masked-run["test"]))
        gains.append(np.abs(meta.actual.to_numpy()-masked)-np.abs(meta.actual.to_numpy()-run["test"]))
    meta["gate"] = pd.DataFrame(np.stack(gate,axis=1)).mean(axis=1)
    meta["abs_change"] = np.mean(change,axis=0)
    meta["gain"] = np.mean(gains,axis=0)
    meta["regime"] = np.where(meta.wind<2,"calm","windy")
    summary = meta.groupby(["site_id","regime"],as_index=False).agg(
        lat=("lat","first"),lon=("lon","first"),n=("actual","size"),active=("gate","count"),
        gate=("gate","mean"),india_weight=("india_weight","mean"),
        gain=("gain","mean"),abs_change=("abs_change","mean"))
    save(summary,"26_station_diagnostics.csv")
    return meta.groupby("regime")[["india_weight","gate","abs_change","gain"]].mean()


def time_checks():
    results = []
    for fold in FOLDS:
        p = panel(fold)
        for h in HORIZONS if fold=="main" else (24,):
            s = Study(p,h)
            names = ["Persistence","Calibrated","H","I"]
            pairs = [("H","I"),("Persistence","I")]
            fit_trees(s, ["H","I"])
            if fold=="main":
                fit_graphs(s,["Masked","Gated"],"29")
                names += ["Masked","Gated"]
                pairs += GRAPH_PAIRS[2:]
            evaluate(s,names,pairs,"29")
            scores_df = pd.read_csv(OUT/f"29_{s.key}_scores.csv")
            scores_df["cutoff"] = s.high
            results.append(scores_df)
    result = pd.concat(results,ignore_index=True)
    save(result,"29_robustness.csv")
    return result.query("split=='test' and area=='PK'").groupby(
        ["fold","hours","model"])[["mae","rmse"]].mean()


def transport(s):
    chosen = ["Gated",*LAG_NAMES]
    pairs = [("MatchedNow","TravelLag"),("Gated","TravelLag"),("Persistence","TravelLag")]
    fit_graphs(s,LAG_NAMES,"30")
    for seed in SEEDS:
        a,b = [get_run(s,name,seed) for name in LAG_NAMES]
        np.testing.assert_array_equal(a["test_active"], b["test_active"])
    table = evaluate(s,["Persistence",*chosen],pairs,"30")
    rows = []
    for seed in SEEDS:
        a,b = [get_run(s,name,seed) for name in LAG_NAMES]
        y = s.y[s.rows["test"]]
        for active in (True,False):
            select = a["test_active"].astype(bool)==active
            if select.any():
                rows.append(dict(seed=seed,active=active,n=int(select.sum()),share=select.mean(),
                    gain=(np.abs(y[select]-a["test"][select])-np.abs(y[select]-b["test"][select])).mean()))
    save(pd.DataFrame(rows),"30_edge_support.csv")
    return table

