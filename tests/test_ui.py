import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import storage as db
from streamlit.testing.v1 import AppTest

class UITests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.old=db.DB_PATH
        db.DB_PATH=Path(self.tmp.name)/"test.db"
        db.init()
    def tearDown(self):
        db.DB_PATH=self.old
        self.tmp.cleanup()
    def test_navigation_and_add_topic(self):
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),default_timeout=20).run()
        self.assertFalse(app.exception)
        app.radio[0].set_value("My topics").run()
        app.text_input[0].set_value("Mathematics")
        app.text_input[1].set_value("Fractions")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(db.topics()),1)
        app.radio[0].set_value("Study planner").run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertGreater(len(db.plans()),0)
        for page in ["Progress","Recommendations","Overview"]:
            app.radio[0].set_value(page).run()
            self.assertFalse(app.exception, page)
if __name__=="__main__": unittest.main()
