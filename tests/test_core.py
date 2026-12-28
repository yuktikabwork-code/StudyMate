import unittest
from datetime import date,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
import storage as db
from planner import recommend,make_schedule

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.old=db.DB_PATH
        db.DB_PATH=Path(self.tmp.name)/"test.db"
        db.init()
        db.add_topic("Math","Algebra",5,"2027-01-05")
        db.add_topic("Science","Cells",2,None)
        self.topics=db.topics()
        self.day=date(2026,12,28)
        self.id=self.topics[0]["id"]
    def tearDown(self):
        db.DB_PATH=self.old
        self.tmp.cleanup()
    def test_cold_start_and_priority(self):
        ranked,n,trained=recommend(self.topics,[],self.day)
        self.assertEqual(ranked[0]["id"],self.id)
        self.assertFalse(trained)
        self.assertFalse(ranked[0]["assessed"])
    def test_ml_with_history(self):
        for i in range(10):
            db.record(self.id,(self.day-timedelta(days=10-i)).isoformat(),30,40+i*5)
        ranked,n,trained=recommend(self.topics,db.logs(),self.day)
        self.assertEqual(n,9)
        self.assertTrue(trained)
        r=next(x for x in ranked if x["id"]==self.id)
        self.assertIn("ML",r["method"])
        self.assertTrue(0<=r["mastery"]<=100)
    def test_schedule_budget_and_weekdays(self):
        rows=make_schedule(self.topics,[],self.day,7,95,{0,2,4})
        days=set(r["day"] for r in rows)
        self.assertEqual(len(days),3)
        for d in days:
            self.assertLessEqual(sum(r["minutes"] for r in rows if r["day"]==d),95)
            self.assertIn(date.fromisoformat(d).weekday(),{0,2,4})
        self.assertEqual({r["topic_id"] for r in rows}, {t["id"] for t in self.topics})
    def test_completion_and_regeneration(self):
        rows=make_schedule(self.topics,[],self.day,1,90)
        db.replace_plan(rows,str(self.day),str(self.day))
        p=db.plans()[0]
        self.assertTrue(db.complete(p["id"],str(self.day),40,75,"done"))
        self.assertFalse(db.complete(p["id"],str(self.day),40,75))
        rows=make_schedule(self.topics,db.logs(),self.day,1,90,completed=[p for p in db.plans() if p["completed"]])
        db.replace_plan(rows,str(self.day),str(self.day))
        self.assertEqual(sum(p["minutes"] for p in db.plans()),90)
        self.assertEqual(len(db.logs()),1)
        db.delete_log(db.logs()[0]["id"])
        self.assertEqual(sum(p["completed"] for p in db.plans()),0)
    def test_topic_edit_delete(self):
        db.update_topic(self.id,"Math","Geometry",2,None)
        self.assertEqual(db.topics()[0]["name"],"Geometry")
        db.record(self.id,str(self.day),20)
        db.delete_topic(self.id)
        self.assertEqual(len(db.logs()),0)
    def test_no_future_data(self):
        db.record(self.id,str(self.day+timedelta(days=1)),20,100)
        ranked,_,_=recommend(self.topics,db.logs(),self.day)
        self.assertFalse(next(x for x in ranked if x["id"]==self.id)["assessed"])
if __name__=="__main__": unittest.main()
