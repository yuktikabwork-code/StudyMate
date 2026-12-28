from datetime import date, timedelta
import sqlite3
import pandas as pd
import streamlit as st
import storage as db
from planner import recommend, make_schedule

st.set_page_config(page_title="StudyMate AI", page_icon="📚", layout="wide")
db.init()
st.markdown("""
<style>
.block-container{max-width:1160px;padding-top:2rem;padding-bottom:3rem}
[data-testid="stSidebar"]{background:#151B32}
[data-testid="stSidebar"] *{color:#F0F1FB}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:7px 0}
[data-testid="stMetric"]{background:white;border:1px solid #E4E7F1;border-radius:16px;padding:18px}
[data-testid="stMetricLabel"]{color:#626C83}
[data-testid="stMetricValue"]{font-size:2rem;color:#252D49}
.hero{background:linear-gradient(115deg,#292457,#5750A7);border-radius:20px;padding:28px 30px;color:white;margin-bottom:20px}
.hero h1{font-size:2.2rem;margin:0;color:white;padding:0}
.hero p{color:#E2E0F8;margin:8px 0 0;font-size:1rem}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px;background:white}
</style>
""",unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## 📚 StudyMate AI")
    st.caption("Your personal learning workspace")
    page=st.radio("Navigation",["Overview","My topics","Study planner","Progress","Recommendations"],label_visibility="collapsed")
    st.divider()
    st.caption("Local workspace · No API key required")

topics=db.topics()
logs=db.logs()
plans=db.plans()
today=date.today()
ranked,samples,trained=recommend(topics,logs,today)
topic_map={t["id"]:f'{t["subject"]} · {t["name"]}' for t in topics}
flash=st.session_state.pop("flash",None)
if flash: st.success(flash)
def done(msg):
    st.session_state["flash"]=msg
    st.rerun()
def label(id): return topic_map.get(id,str(id))
def topic_fields(prefix, existing=None):
    existing=existing or {}
    a,b=st.columns(2)
    subject=a.text_input("Subject",value=existing.get("subject",""),key=prefix+"subject",max_chars=80)
    name=b.text_input("Topic",value=existing.get("name",""),key=prefix+"topic",max_chars=120)
    difficulty=a.slider("Difficulty",1,5,value=existing.get("difficulty",3),key=prefix+"difficulty")
    exam=b.date_input("Exam date (optional)",value=date.fromisoformat(existing["exam_date"]) if existing.get("exam_date") else None,key=prefix+"exam")
    return subject,name,difficulty,exam.isoformat() if exam else None
def log_fields(prefix,minutes_default=30):
    a,b=st.columns(2)
    day=a.date_input("Study date",today,max_value=today,key=prefix+"day")
    minutes=b.number_input("Actual minutes studied",0,720,minutes_default,step=5,key=prefix+"minutes")
    assessed=st.checkbox("I took a quiz",key=prefix+"assessed")
    score=st.slider("Quiz score (%)",0,100,70,key=prefix+"score",disabled=not assessed)
    notes=st.text_area("Notes (optional)",key=prefix+"notes",max_chars=1000)
    return day.isoformat(),int(minutes),float(score) if assessed else None,notes

if page=="Overview":
    st.markdown('<div class="hero"><h1>Make every study session count.</h1><p>Plan with purpose, build consistent habits and focus on the topics that need you most.</p></div>',unsafe_allow_html=True)
    week_start=(today-timedelta(days=6)).isoformat()
    recent=[r for r in logs if week_start<=r["day"]<=today.isoformat()]
    assessed=[r["score"] for r in logs if r["score"] is not None]
    cols=st.columns(4)
    cols[0].metric("Topics",len(topics))
    cols[1].metric("Study time · 7 days",f'{sum(r["minutes"] for r in recent)/60:.1f} h')
    cols[2].metric("Quiz average",f'{sum(assessed)/len(assessed):.0f}%' if assessed else "—")
    cols[3].metric("Sessions completed",sum(p["completed"] for p in plans))
    left,right=st.columns([1.35,1])
    with left:
        st.subheader("Today's schedule")
        today_plans=[p for p in plans if p["day"]==today.isoformat()]
        if not today_plans: st.info("No sessions today. Create a plan from Study planner.")
        for p in today_plans:
            with st.container(border=True):
                st.markdown("**"+label(p["topic_id"])+"**")
                st.caption(f'{p["minutes"]} min · {p["action"]} · '+ ("Completed" if p["completed"] else "Planned"))
    with right:
        st.subheader("Focus next")
        if not ranked: st.info("Add your first topic in My topics.")
        for r in ranked[:3]:
            with st.container(border=True):
                st.markdown("**"+label(r["id"])+"**")
                st.caption(r["reason"])
                st.progress(r["priority"]/100,text=f'Priority: {r["priority"]:.0f}/100')
    st.subheader("Study activity")
    daily=pd.DataFrame({"Date":[(today-timedelta(days=i)).isoformat() for i in range(6,-1,-1)]})
    daily["Minutes"]=daily["Date"].map({d:sum(x["minutes"] for x in recent if x["day"]==d) for d in daily["Date"]})
    st.bar_chart(daily.set_index("Date"),color="#6458D9")

elif page=="My topics":
    st.title("My topics")
    st.caption("Create your syllabus and set difficulty and exam deadlines.")
    with st.container(border=True):
        st.subheader("Add a topic")
        with st.form("add"):
            fields=topic_fields("new")
            if st.form_submit_button("Add topic",type="primary"):
                try: db.add_topic(*fields); done("Topic added.")
                except (ValueError,sqlite3.IntegrityError) as exc: st.error("Topic already exists or is invalid." if isinstance(exc,sqlite3.IntegrityError) else str(exc))
    st.subheader("Your syllabus")
    if not topics: st.info("Start with one subject and topic.")
    for t in topics:
        with st.expander(f'{t["subject"]} / {t["name"]}'):
            with st.form(f'edit{t["id"]}'):
                fields=topic_fields(f'edit{t["id"]}',t)
                if st.form_submit_button("Save changes"):
                    try: db.update_topic(t["id"],*fields); done("Topic updated.")
                    except (ValueError,sqlite3.IntegrityError): st.error("Enter valid, unique subject and topic names.")
            confirm=st.checkbox("Also remove its study history and schedule",key=f'confirm{t["id"]}')
            if st.button("Delete topic",key=f'delete{t["id"]}',disabled=not confirm):
                db.delete_topic(t["id"]); done("Topic deleted.")

elif page=="Study planner":
    st.title("Study planner")
    st.caption("Build a realistic schedule based on your study time, exam dates and learning performance.")
    if not topics: st.info("Add your topics before creating a schedule.")
    else:
        with st.container(border=True):
            with st.form("plan"):
                c1,c2,c3=st.columns(3)
                start=c1.date_input("Start date",today,min_value=today)
                days=c2.number_input("Planning horizon (days)",1,30,7)
                budget=c3.number_input("Minutes per day",15,480,90,step=15)
                names=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
                available=st.multiselect("Available days",names,default=names)
                selected=st.multiselect("Topics",list(topic_map),default=list(topic_map),format_func=label)
                create=st.form_submit_button("Generate study plan",type="primary")
            if create:
                if not selected or not available: st.error("Select at least one topic and weekday.")
                else:
                    rows=make_schedule([t for t in topics if t["id"] in selected],logs,start,int(days),int(budget),{names.index(n) for n in available},[p for p in plans if p["completed"]])
                    if not rows: st.warning("No new study sessions fit the selected dates and available time.")
                    else:
                        db.replace_plan(rows,start.isoformat(),(start+timedelta(days=int(days)-1)).isoformat())
                        done(f"Created {len(rows)} study sessions. Completed sessions were preserved.")
        st.subheader("Your study sessions")
        view=st.selectbox("Show",["All sessions","Pending","Completed"])
        filtered=[p for p in plans if view=="All sessions" or bool(p["completed"])==(view=="Completed")]
        if not filtered: st.info("No sessions to display.")
        else:
            table=pd.DataFrame([{"Date":p["day"],"Slot":p["slot"],"Topic":label(p["topic_id"]),"Minutes":p["minutes"],"Activity":p["action"],"Status":"Completed" if p["completed"] else "Pending"} for p in filtered])
            st.dataframe(table,hide_index=True,use_container_width=True)
            st.download_button("Export schedule CSV",table.to_csv(index=False),"study-schedule.csv","text/csv")
        pending={p["id"]:p for p in plans if not p["completed"] and p["day"]<=today.isoformat()}
        if pending:
            with st.container(border=True):
                st.subheader("Complete a session")
                chosen=st.selectbox("Session",list(pending),format_func=lambda n:f'{pending[n]["day"]} · {label(pending[n]["topic_id"])} · Slot {pending[n]["slot"]}')
                with st.form(f"complete{chosen}"):
                    fields=log_fields(f"complete{chosen}",pending[chosen]["minutes"])
                    if st.form_submit_button("Mark completed",type="primary"):
                        try:
                            if db.complete(chosen,*fields): done("Session completed and progress saved.")
                            else: st.warning("Session already completed.")
                        except ValueError as exc: st.error(str(exc))

elif page=="Progress":
    st.title("Learning progress")
    if topics:
        with st.container(border=True):
            st.subheader("Record study or quiz results")
            with st.form("log"):
                chosen=st.selectbox("Topic",list(topic_map),format_func=label)
                fields=log_fields("manual")
                if st.form_submit_button("Save progress",type="primary"):
                    try: db.record(chosen,*fields); done("Progress recorded.")
                    except ValueError as exc: st.error(str(exc))
    else: st.info("Create a topic to start recording progress.")
    if logs:
        df=pd.DataFrame(logs)
        scores=df.dropna(subset=["score"])
        a,b=st.columns(2)
        with a:
            st.subheader("Study minutes by day")
            st.bar_chart(df.groupby("day")["minutes"].sum(),color="#6458D9")
        with b:
            st.subheader("Average quiz score by day")
            if scores.empty: st.info("Record a quiz result to see your trend.")
            else: st.line_chart(scores.groupby("day")["score"].mean(),color="#6458D9")
        st.subheader("Study history")
        export=df[["day","subject","name","minutes","score","notes"]]
        st.dataframe(export,hide_index=True,use_container_width=True)
        st.download_button("Download progress CSV",export.to_csv(index=False),"study-progress.csv","text/csv")
        with st.expander("Remove an incorrect record"):
            selected=st.selectbox("Record",list(df.id),format_func=lambda i: f'#{i} · {df.loc[df.id==i,"day"].iloc[0]} · {df.loc[df.id==i,"name"].iloc[0]}')
            if st.button("Delete selected record"): db.delete_log(int(selected)); done("Record removed.")
    else: st.info("Your charts will appear when you log your first study session.")

else:
    st.title("Smart recommendations")
    st.caption("Understand why each topic is prioritized and what to study next.")
    if trained: st.success(f"Adaptive ML is active · trained on {samples} historical learning examples.")
    else: st.info(f"Using transparent rules and quiz averages while learning your habits ({samples}/8 sequential examples collected; scores must vary).")
    if not ranked: st.info("Add topics to receive recommendations.")
    for r in ranked:
        with st.container(border=True):
            a,b=st.columns([3,1])
            a.markdown("### "+label(r["id"]))
            a.caption(r["reason"])
            b.metric("Priority",f'{r["priority"]:.0f}/100')
            st.progress(r["mastery"]/100,text=f"Mastery estimate: {r['mastery']:.0f}%" if r["assessed"] else "Not yet assessed · neutral planning assumption")
            st.write("**Next action:** "+r["action"])
            st.caption(r["method"])
    with st.expander("How recommendations work"):
        st.write("Priority combines estimated knowledge gap (48%), upcoming exam (25%), topic difficulty (17%) and time since review (10%). A ridge regression model predicts the next quiz result after sufficient recorded examples. The estimate blends the prediction with recent quiz performance. Scores are educational estimates, not validated grades.")
