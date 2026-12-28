"""Scheduling and transparent, adaptive mastery estimates."""
from datetime import date, timedelta
from collections import defaultdict
import math

def estimate_mastery(topics, logs, as_of=None):
    """Predict next quiz score from prior scores and study activity.

    Train a pooled ridge regression only when there are at least 8
    sequential scored examples across topics. Never use future scores.
    """
    as_of = as_of or date.today()
    by_topic = defaultdict(list)
    for log in sorted(logs, key=lambda x: (x["day"], x["id"])):
        if log["day"] <= as_of.isoformat():
            by_topic[log["topic_id"]].append(log)
    X, y = [], []
    def features(history, day):
        scores = [r["score"] for r in history if r["score"] is not None]
        recent = scores[-3:]
        return [sum(recent)/len(recent) if recent else 50.,
                min(240, sum(r["minutes"] for r in history[-5:]))/2.4,
                min(30, (day-date.fromisoformat(history[-1]["day"])).days)/30*100 if history else 100.,
                min(10,len(scores))*10]
    for rows in by_topic.values():
        history = []
        for entry in rows:
            if history and entry["score"] is not None:
                X.append(features(history, date.fromisoformat(entry["day"])))
                y.append(entry["score"])
            history.append(entry)
    model = None
    if len(y) >= 8 and len(set(y)) > 1:
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        model = make_pipeline(StandardScaler(), Ridge(alpha=10.0))
        model.fit(X, y)
    results = {}
    for t in topics:
        history = by_topic[t["id"]]
        scores = [r["score"] for r in history if r["score"] is not None]
        base = sum(scores[-3:])/len(scores[-3:]) if scores else 50.
        # Conservative blend: actual recent performance outweighs model.
        prediction = float(model.predict([features(history, as_of)])[0]) if model is not None and scores else base
        score = round(max(0, min(100, .65*base + .35*prediction)),1)
        results[t["id"]] = {"mastery":score, "assessed":bool(scores),
                           "method":"Adaptive ML estimate" if model is not None and scores else ("Recent quiz average" if scores else "Unassessed (planning default)"),
                           "last_day":history[-1]["day"] if history else None}
    return results, len(y), model is not None

def recommend(topics, logs, as_of=None):
    as_of = as_of or date.today()
    estimates, samples, trained = estimate_mastery(topics, logs, as_of)
    output = []
    for t in topics:
        e = estimates[t["id"]]
        due = date.fromisoformat(t["exam_date"]) if t["exam_date"] else None
        days = (due-as_of).days if due else None
        urgent = max(0, 1-max(0,days)/21) if days is not None and days >= 0 else 0
        elapsed = (as_of-date.fromisoformat(e["last_day"])).days if e["last_day"] else 14
        review = min(1, max(0,elapsed)/10)
        priority=round(100*(.48*(1-e["mastery"]/100)+.25*urgent+.17*(t["difficulty"]-1)/4+.10*review),1)
        reasons = ["Needs an initial quiz" if not e["assessed"] else f"Estimated mastery {e['mastery']:.0f}%"]
        if days is not None and 0 <= days <= 21: reasons.append(f"Exam in {days} day(s)")
        if elapsed >= 7: reasons.append("Review due")
        if t["difficulty"] >= 4: reasons.append("High difficulty")
        if days is not None and days < 0: reasons.append("Exam date passed; update if needed")
        output.append({**t, **e, "priority":priority, "reason":" · ".join(reasons), "action":"Practice + short quiz" if e["mastery"] < 70 or not e["assessed"] else "Active recall + revision"})
    return sorted(output,key=lambda r:(-r["priority"],r["id"])), samples, trained

def make_schedule(topics, logs, start, days, daily_minutes, weekdays=None, completed=None):
    if not 1 <= days <= 30 or not 15 <= daily_minutes <= 480:
        raise ValueError("Choose 1–30 days and 15–480 minutes per day.")
    if weekdays is None: weekdays=set(range(7))
    if not weekdays or not topics: return []
    counts=defaultdict(int)
    completed = completed or []
    result=[]
    for i in range(days):
        day=start+timedelta(days=i)
        if day.weekday() not in weekdays: continue
        ranked,_,_=recommend(topics,logs,day)
        existing=[r for r in completed if r["day"]==day.isoformat()]
        remaining=max(0,daily_minutes-sum(r["minutes"] for r in existing))
        slot=1
        today=defaultdict(int)
        for r in existing:
            counts[r["topic_id"]]+=1; today[r["topic_id"]]+=1
        while remaining >= 15:
            topic=max(ranked,key=lambda t:(t["priority"]+12-8*counts[t["id"]]-28*today[t["id"]],-t["id"]))
            minutes=min(45,remaining)
            if 0 < remaining-minutes < 15: minutes=remaining
            result.append({"day":day.isoformat(),"slot":slot,"topic_id":topic["id"],"minutes":minutes,"action":topic["action"]})
            remaining-=minutes; slot+=1
            counts[topic["id"]]+=1; today[topic["id"]]+=1
    return result
