"""Network night deliveries, Monday through Sunday. No future input to a fold."""
import numpy as np
import pandas as pd
from economics import ROOT,OUT,CLEAN,START,END,period

SEED=20261122
MODELS=["Last weekday","Two-week weekday mean"]

def history(d):
    active,night=period(d.placed_ist)
    dates=pd.date_range(START,END,inclusive="left")
    daily=d.placed_ist.dt.normalize()
    # A date with no daytime data is a possible missing feed. Do not impute it.
    if not dates.isin(daily[active & ~night]).all():
        raise ValueError("Missing daily coverage")
    return daily[active & night].value_counts().reindex(dates,fill_value=0).to_numpy().reshape(8,7)

def predict(train,model,horizon=4):
    assert len(train)>=2
    point=train[-(MODELS.index(model)+1):].mean(axis=0).sum()
    # Student-t innovations, scaled to the RMS of training week changes.
    scale=np.mean(np.diff(train.sum(axis=1).astype(float))**2)**.5
    rng=np.random.default_rng(SEED)
    shocks=rng.standard_t(5,(20000,horizon))*scale*np.sqrt(3/5)
    paths=np.maximum(0,point+shocks)
    def interval(values,center):
        a,b,c,d=np.quantile(values,[.025,.10,.90,.975])
        return dict(forecast=center,lo95=a,lo80=b,hi80=c,hi95=d)
    return [interval(col,point) for col in paths.T]+[interval(paths.sum(axis=1),point*horizon)]

def backtest(hist):
    rows=[]
    for cut in range(2,len(hist)):
        origin=START+pd.Timedelta(weeks=cut)
        for model in MODELS:
            length=min(4,len(hist)-cut)
            estimates=predict(hist[:cut],model,length)
            for h in range(1,length+1):
                rows.append(dict(model=model,cutoff=origin-pd.Timedelta(days=1),origin=origin,
                                 horizon=h,week=origin+pd.Timedelta(weeks=h-1),
                                 actual=hist[cut+h-1].sum(),**estimates[h-1]))
    return pd.DataFrame(rows)

def score(bt):
    rows=[]
    for model,g in bt.groupby("model"):
        for h,x in [("Overall",g),*g.groupby("horizon")]:
            err=x.forecast-x.actual
            row=dict(model=model,horizon=h,origins=x.origin.nunique(),weeks=len(x),
                     mae=err.abs().mean(),bias=err.mean(),
                     wape=100*err.abs().sum()/x.actual.sum() if x.actual.sum() else np.nan)
            for level in ["80","95"]:
                row["coverage"+level]=100*x.actual.between(x["lo"+level],x["hi"+level]).mean()
                row["width"+level]=(x["hi"+level]-x["lo"+level]).mean()
            rows.append(row)
    return pd.DataFrame(rows)

def main():
    hist=history(pd.read_parquet(CLEAN/"deliveries.parquet",columns=["placed_ist"]))
    assert hist.sum()==29343
    bt=backtest(hist)
    scores=score(bt)
    print(scores.round(2).to_string(index=False))
    # Use the fixed seasonal baseline unless pooled MAE improves by at least 5%.
    mae=scores[scores.horizon=="Overall"].set_index("model").mae
    model=MODELS[1] if mae.iloc[0]>0 and mae[MODELS[1]]<.95*mae[MODELS[0]] else MODELS[0]
    future=pd.DataFrame(predict(hist,model))
    future.insert(0,"week",list(pd.date_range(END,periods=4,freq="7D").strftime("%Y-%m-%d"))+["Total"])
    future["model"]=model
    print(future.round(2).to_string(index=False))
    for name,table in [("forecast_backtest",bt),("forecast_scores",scores),("forecast",future)]:
        table.to_csv(OUT/(name+".csv"),index=False)
        if name!="forecast_backtest":
            table.to_csv(ROOT/"dashboard/data"/(name+".csv"),index=False)

if __name__=="__main__":
    main()
