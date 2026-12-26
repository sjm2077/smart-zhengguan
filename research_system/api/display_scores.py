"""Presentation-only scores. Never write generated values to TeacherScore."""
from types import SimpleNamespace
from hashlib import sha256

from .models import TeacherScore, User
from .year_scope import DISPLAY_YEARS


def display_score_rows(teacher=None, dept=None):
    qs = TeacherScore.objects.filter(teacher__role="teacher").select_related("teacher", "teacher__dept")
    if teacher is not None:
        qs = qs.filter(teacher=teacher)
    if dept is not None:
        qs = qs.filter(teacher__dept=dept)
    # Do not mix performance series from different evidence bases.
    real = list(qs.filter(is_demo=False).order_by("year", "id"))
    if real:
        return list({(s.teacher_id,s.year):s for s in real}.values()), False
    teachers = User.objects.filter(role="teacher", employee_no__isnull=False).exclude(employee_no="")
    if teacher is not None:
        teachers = teachers.filter(pk=teacher.pk)
    if dept is not None:
        teachers = teachers.filter(dept=dept)
    rows = []
    years = sorted(DISPLAY_YEARS)
    for t in teachers.select_related("dept"):
        for year in years:
            # Stable fictional scenario, unrelated to the teacher's actual merit.
            b = sha256(f"research-scenario-v2:{t.pk}".encode()).digest()
            noise = sha256(f"research-scenario-v2:{t.pk}:{year}".encode()).digest()
            # Independent dimensions with a stable baseline and modest annual change.
            base = 62 + b[0] / 255 * 28
            r, te, s = (round(max(50, min(98, base + (b[i+1]/255-.5)*30 + (noise[i]/255-.5)*12)), 1) for i in range(3))
            rows.append(SimpleNamespace(teacher=t, teacher_id=t.pk, year=year,
                         research_score=r, teaching_score=te, service_score=s,
                         comprehensive_score=round(.5*r+.3*te+.2*s,1),
                         is_demo=True, data_source="presentation_scenario"))
    return rows, True
