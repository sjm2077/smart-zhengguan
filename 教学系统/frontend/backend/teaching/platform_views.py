"""Public projection only. Never serialize internal models or student records."""
import logging
from django.http import JsonResponse
from django.conf import settings
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from django.urls import path
from .platform_data import directory,items,reviewed,warnings,summary,key,NO

def response(data,status=200):
    return JsonResponse(data,status=status,content_type="application/json; charset=utf-8",
                        json_dumps_params={"ensure_ascii":False})

@never_cache
@require_GET
def publish(request,kind,employee_no=""):
    try:
        try: limit=int(request.GET.get("limit",{"warnings":20,"notices":8}.get(kind,10)))
        except ValueError: limit=0
        q=request.GET.get("q","").strip().casefold()
        if not 1<=limit<=150 or len(q)>80 or (kind=="search" and not q):
            return response({"detail":"请提供1至80字的检索词，limit 范围为1至150。"},400)
        try:
            d=directory()
        except FileNotFoundError:
            msg="尚未安装政管学院本科公开资料"
            unavailable={"available":False,"reason":msg,"scope":"政管学院本科教学公开资料",
                         "as_of":None,"source_grade":None,"is_demo":False,"sandbox":False}
            if kind=="overview":
                return response(dict(unavailable,faculty_directory=None,curriculum_titles=None,
                    notice_count=None,verified_term=None,verified_class_count=None,verified_as_of=None))
            if kind=="summary":
                return response({"detail":msg},404)
            return response({"items":[],"count":None,"meta":unavailable})
        all_items=list(items(d))
        meta={"scope":"政管学院本科教学公开资料","source_grade":"A","as_of":d["as_of"],
              "is_demo":False,"sandbox":getattr(settings,"TEACHING_SANDBOX",False)}
        if kind=="notices":
            rows=[a for a in all_items if a["type"]=="notice"]
        elif kind=="directory":
            rows=all_items
        else:
            r=reviewed(d)
            if kind=="summary":
                obj=summary(r,employee_no) if NO.fullmatch(employee_no) else None
                return response(obj or {"detail":"暂无核验记录"},200 if obj else 404)
            if kind=="warnings":
                if not r: return response({"items":[],"count":None,"meta":{"available":False,"reason":"尚未接入经核验的本科教学批次","is_demo":False}})
                rows=warnings(r)
                meta.update(available=True,scope="本学期已核验本科排课与考试台账",source_grade="B",as_of=r["as_of"],
                            event_count=sum(w["count"] for w in rows))
            elif kind=="search":
                exact={("T"+key(name)):no for no,name in r["staff"].values()} if r else {}
                rows=[a for a in all_items if q in a["title"].casefold()
                      or exact.get(a["id"],"").casefold()==q]
                if r:
                    for c in r["courses"].values():
                        if q!=c.code.casefold() and q not in c.name.casefold():continue
                        rows.append(dict(id="B"+str(c.pk),type="course",typeLabel="核验开课",title=c.name,
                            subtitle=r["term"].name+" · "+c.code,detailUrl="/course",
                            source_grade="B",as_of=r["as_of"]))
                for a in rows:
                    if a["id"] in exact and exact[a["id"]].casefold()==q:
                        a.update(source_grade="A+B",as_of=r["as_of"])
            else:
                return response(dict(meta,faculty_directory=len(d["teachers"]) or None,curriculum_titles=len(d["courses"]),
                    notice_count=len(d["notices"]),verified_term=r["term"].name if r else None,
                    verified_class_count=len(r["classes"]) if r and r["classes"] else None,
                    verified_as_of=r["as_of"] if r else None))
        return response({"items":rows[:limit],"count":len(rows),"meta":meta})
    except Exception as exc:
        logging.getLogger(__name__).error("Teaching projection unavailable (%s)",type(exc).__name__)
        return response({"detail":"教学数据暂不可用，请检查本科核验批次或数据源。"},503)

urlpatterns=[path(kind+"/",publish,{"kind":kind}) for kind in
             ("search","notices","warnings","overview","directory")]
urlpatterns.append(path("teachers/<str:employee_no>/summary/",publish,{"kind":"summary"}))
