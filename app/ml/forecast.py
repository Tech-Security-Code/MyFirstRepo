import math
from fastapi import APIRouter
from app.services.metrics import *

router = APIRouter(prefix="/api")


def train(points, today):
    import pandas as pd
    import numpy as np
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_absolute_error, mean_squared_error
    # Discard incomplete months and aggregate repeated transaction dates.
    frame = pd.DataFrame(points, columns=["day", "amount"])
    frame["amount"] = pd.to_numeric(frame.amount, errors="coerce")
    frame["day"] = pd.to_datetime(frame.day, errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna()
    cutoff = pd.Timestamp(today.replace(day=1))
    frame = frame[frame.day < cutoff]
    if frame.empty:
        return {"warning": "No completed months"}
    series = frame.set_index("day").amount.resample("MS").sum()
    series = series.reindex(pd.date_range(series.index[0], cutoff, freq="MS", inclusive="left"),
                            fill_value=0)
    y = series.to_numpy(dtype=float)
    result = {"months": series.index.strftime("%Y-%m").tolist(), "actual": y.tolist(),
              "trained": str(now()), "note": "Missing months count as zero. Estimates exclude seasonality and unexpected changes."}
    if len(y) < 8:
        return dict(result, warning="Need at least eight completed calendar months")
    x = np.arange(len(y)).reshape(-1, 1)
    split = int(len(y)*0.75)
    model = Ridge(alpha=1.0).fit(x[:split], y[:split])
    predicted = np.maximum(0, model.predict(x[split:]))
    baseline = np.full(len(predicted), y[split-1])

    def score(values):
        return {"MAE": float(mean_absolute_error(y[split:], values)),
                "RMSE": float(np.sqrt(mean_squared_error(y[split:], values)))}

    result.update(model=score(predicted), baseline=score(baseline),
                  validation=[None]*split + predicted.tolist())
    use_model = result["model"]["MAE"] < result["baseline"]["MAE"]
    model.fit(x, y)
    for offset in range(2):
        estimate = model.predict([[len(y)+offset]])[0] if use_model else y[-1]
        result["next_month" if offset else "current_month"] = round(float(max(0, estimate)), 2)
    historical = y[:split]
    result["unusual"] = [result["months"][i] for i in range(split, len(y))
                         if abs(y[i]-historical.mean()) > 3*historical.std() and historical.std()]
    result["selected"] = "Ridge" if use_model else "Last complete month"
    return result


def forecast(c, metric, product=None):
    c.allow("analytics")
    orders = {o.id:o for o in active(c)}
    if metric == "expenses":
        points = [(e.day, float(e.amount)) for e in c.query(Expense).filter_by(reversed=False)]
    elif metric == "demand":
        p = c.get(Product, product)
        points = [(local(c, orders[i.sale]), i.qty)
                  for i in c.query(OrderItem).filter_by(product=product) if i.sale in orders]
    else:
        points = [(local(c,o), float(o.subtotal-o.discount)) for o in orders.values()]
    result = train(points, c.today())
    if metric == "demand" and "next_month" in result:
        result["restock"] = max(0, int(math.ceil(result["next_month"])) + p.minimum - p.stock)
    return result


def segments(c):
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    c.allow("customers")
    data = {}
    for o in active(c):
        stats = data.setdefault(o.customer, [100000, 0, 0])
        stats[0] = min(stats[0], (c.today()-local(c,o)).days)
        stats[1] += 1
        stats[2] += float(o.subtotal-o.discount)
    if len(set(map(tuple,data.values()))) < 3:
        return {"warning": "Need three distinct customer purchase patterns"}
    x = StandardScaler().fit_transform(list(data.values()))
    labels = KMeans(n_clusters=3, random_state=42, n_init=10).fit_predict(x)
    return [{"customer": key, "cluster": int(label)+1, "days": values[0],
             "purchases": values[1], "sales": values[2]}
            for (key,values), label in zip(data.items(),labels)]


@router.post("/train/{metric}")
def retrain(metric: str, product: int = 0, c: Context = Depends(current, scope="function")):
    c.allow("analytics")
    require(metric in ("sales", "expenses", "demand", "segments"), "Unknown model", 422)
    result = segments(c) if metric == "segments" else forecast(c, metric, product)
    c.add(Prediction, metric=f"{metric}:{product}", result=result)
    return result
