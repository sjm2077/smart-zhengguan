"""Read-only undergraduate directory and explicit B-grade releases. No roster writes."""
import json
import os
import re
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from .models import Teacher, Semester, TeachingClass, Exam, AIWarningCase

ORG = "政治学与公共管理学院"
CODE = "SPPA"
DEMO = re.compile(r"^(?:演示|模拟|测试)?教师\d+$")
NO = re.compile(r"[A-Za-z0-9_-]{1,40}")
CANCEL = {"停开","已停开","已取消","取消"}
RULES = {
    "over_capacity": ("选课容量", "已选人数超过登记容量", "核查退补选和教室容量"),
    "missing_schedule": ("排课缺项", "上课时间为空", "补齐课表后重新核查"),
    "missing_exam_location": ("考场缺项", "考试地点为空", "核对并补齐考场"),
    "room_time_overlap": ("考场冲突", "同一教室的考试时段重叠", "核实考场及起止时间"),
}

def key(text):
    return sha256(text.encode("utf-8")).hexdigest()[:16].upper()

def directory():
    if getattr(settings,"SPPA_PRESENTATION",False):
        from show_catalog import CATALOG
        return CATALOG
    data = json.loads(Path(__file__).with_name("undergrad_public.json").read_text(encoding="utf-8"))
    if data["org"] != ORG or len(data["teachers"]) != 88 or len(data["courses"]) != 10 or len(data["notices"]) != 5:
        raise ValueError("Unexpected catalog version")
    return data

def record(kind, label, name, subtitle, url, code, **extra):
    return dict(id=code, type=kind, typeLabel=label, title=name, subtitle=subtitle,
                detailUrl=url, sourceUrl=url, **extra)

def items(d):
    for row in d["teachers"]:
        yield record("teacher","官网教师",row["name"],row["department"]+" · "+row["title"],d["source"],
                     "T"+key(row["name"]),department=row["department"],rank=row["title"])
    for row in d["courses"]:
        yield record("course","公开课程参考",row["name"], d["program"]+" · "+row["group"],d["course_source"],
                     "C"+key(d["program"]+row["name"]),group=row["group"])
    for row in d["notices"]:
        yield dict(row, type="notice", typeLabel="本科通知", subtitle=row["time"], read=False,
                   sourceUrl=row["url"],detailUrl=row["url"],id="N"+row["id"])

def reviewed(d):
    """The site custodian supplies an out-of-repo release, never guessed from names."""
    path=os.getenv("TEACHING_UG_RELEASE","").strip()
    if not path or getattr(settings,"TEACHING_SANDBOX",False):
        return None
    x=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if (x["org"]!=CODE or x["level"]!="本科" or x["grade"]!="B" or x["approved"] is not True
        or x["is_demo"] is not False or not x["batch"].strip() or date.fromisoformat(x["as_of"])>timezone.localdate()):
        raise ValueError("Unverified release")
    term=Semester.objects.get(pk=x["semester_id"],is_current=True)
    if Semester.objects.filter(is_current=True).count()!=1:
        raise ValueError("Unclear semester")
    org={"college__code":CODE,"college__name":ORG,"college__is_active":True}
    names={t["name"] for t in d["teachers"]}
    staff={}
    ids=set()
    for row in x["staff"]:
        no=row["employee_no"]
        if not NO.fullmatch(no) or no.upper().startswith(("DIR-","DEMO","TEST")) or no.casefold() in ids:
            raise ValueError("Invalid HR mapping")
        t=Teacher.objects.get(teacher_no=row["teacher_no"],is_active=True,**org)
        if (t.teacher_no!=row["teacher_no"] or t.pk in staff or t.name not in names or
            "T"+key(t.name)!=row["public_id"] or DEMO.fullmatch(t.name)):
            raise ValueError("Ambiguous teacher")
        ids.add(no.casefold())
        staff[t.pk]=(no,t.name)
    cs={}
    classes={}
    for row in x["classes"]:
        c=TeachingClass.objects.select_related("course","teacher").get(pk=row["id"],semester=term,
            course__college__code=CODE,course__college__name=ORG,course__college__is_active=True,course__is_active=True)
        if (c.pk in classes or c.teacher_id not in staff or c.teacher.teacher_no!=row["teacher_no"]
            or c.status in CANCEL or c.course.code!=row["course_code"] or c.course.name!=row["course_name"]
            or not c.course.code.strip() or c.course.code.upper().startswith(("SPPA","DEMO","TEST"))
            or re.search("研究生|硕士|博士|MPA|演示|模拟|测试",c.course.name+c.class_name,re.I)):
            raise ValueError("Invalid UG class")
        classes[c.pk]=c
        cs[c.course_id]=c.course
    exams=set()
    for pk in x["exam_ids"]:
        if type(pk)!=int or pk in exams or not Exam.objects.filter(pk=pk,semester=term,course_id__in=cs).exclude(
                name__regex="研究生|硕士|博士|MPA|演示|模拟|测试").exists():
            raise ValueError("Invalid UG exam")
        exams.add(pk)
    return dict(term=term,staff=staff,classes=classes,courses=cs,exams=exams,as_of=x["as_of"])

def warnings(r):
    if not r: return []
    term=r["term"]
    keys=set()
    for pk in r["classes"]:
        keys.update(prefix+":"+str(term.pk)+":"+str(pk) for prefix in ("TCHSCHED","TCHCAP"))
    for pk in r["exams"]:
        keys.add("EXMLOC:"+str(term.pk)+":"+str(pk))
    groups=Counter()
    stamps={}
    active=AIWarningCase.objects.filter(semester_key=term.name,source_active=True,rule_code__in=RULES)
    for a in active.only("event_key","rule_code","severity","status","updated_at").iterator():
        parts=a.event_key.split(":")
        if a.rule_code=="room_time_overlap":
            if (len(parts)!=4 or parts[:2]!=["EXMROOM",str(term.pk)] or not all(
                p.isdigit() and int(p) in r["exams"] for p in parts[2:]) or parts[2]==parts[3]):continue
        elif a.event_key not in keys or parts[0]!={"missing_schedule":"TCHSCHED","over_capacity":"TCHCAP",
            "missing_exam_location":"EXMLOC"}[a.rule_code]: continue
        if a.status not in {"pending","in_progress","resolved"} or a.severity not in {"high","medium","low"}:continue
        k=(a.rule_code,a.severity,a.status)
        groups[k]+=1
        stamps[k]=max(a.updated_at,stamps.get(k,a.updated_at))
    out=[]
    for k,n in groups.items():
        code,sev,status=k
        label,rule,action=RULES[code]
        out.append(dict(id=str(term.pk)+"-"+"-".join(k),typeLabel="教学运行 · "+label,severity=sev,
            object="本科教学运行",summary=label+"共"+str(n)+"项",currentValue=str(n)+"项",count=n,
            threshold=rule,triggeredAt=stamps[k].isoformat(),ruleId=code,ruleText=rule,status=status,
            ownerRole="教务管理人员",explanation="按核查台账中仍命中的事项分组，时间为本组最近更新。已排除事项不计。",
            actions=[action],detailUrl="/ai-warning#ai-risk-zone"))
    return sorted(out,key=lambda a:(a["status"]!="pending",["high","medium","low"].index(a["severity"]),a["id"]))

def summary(r,no):
    if r:
        for pk,(n,name) in r["staff"].items():
            if n==no:
                cs=[c for c in r["classes"].values() if c.teacher_id==pk]
                return dict(id="T"+key(name),name=name,employee_no=n,college_name=ORG,semester=r["term"].name,
                    class_count=len(cs) if cs else None,course_count=len({c.course_id for c in cs}) if cs else None,
                    source_grade="B",as_of=r["as_of"],is_demo=False,scope="本学期已核验本科教学班")
    return None
