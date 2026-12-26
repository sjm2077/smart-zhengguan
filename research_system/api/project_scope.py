"""Keep verified operations separate from the explicitly identified showcase dataset."""
from contextvars import ContextVar
from functools import wraps
from django.http import JsonResponse, HttpResponseRedirect
from django.views.decorators.http import require_GET
from django.conf import settings
from .models import Project, FundDetail, FundBudget, Cooperation, RiskWarning

QUARANTINE_SOURCE = 'legacy_quarantined'
SHOWCASE_SOURCE = 'project_showcase_v2'
_scope=ContextVar('research_project_scope',default='formal')

def showcase_active():
    return _scope.get()=='showcase'

def formal_projects():
    return Project.objects.filter(is_demo=False).exclude(data_source=QUARANTINE_SOURCE)

def display_mode(request):
    available=Project.objects.filter(is_demo=True,data_source=SHOWCASE_SOURCE).exists()
    default=getattr(settings,'RESEARCH_PROJECT_DEFAULT_MODE','showcase')
    return 'showcase' if available and default=='showcase' else 'formal'

@require_GET
def project_data_mode(request):
    available=Project.objects.filter(is_demo=True,data_source=SHOWCASE_SOURCE).exists()
    if request.GET.get('mode') is not None:
        # Legacy bookmarked entry points now converge on the single UI.
        response=HttpResponseRedirect('/')
    else:
        response=JsonResponse({'mode':display_mode(request),'available':available})
    response.delete_cookie('research_project_mode',path='/')
    response['Cache-Control']='private, no-store'
    return response

def formal_write(view):
    """A showcase browser cannot mutate either dataset, even by direct API requests."""
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        if request.method in ('POST','PUT','PATCH','DELETE') and display_mode(request)=='showcase':
            return JsonResponse({'error':'展示数据为只读，业务登记须在实际业务环境中进行'},status=403)
        return view(request,*args,**kwargs)
    return wrapped

def display_read(view, *, scope=None):
    """Only explicitly wrapped UI reads may see showcase data, never write APIs."""
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        mode=(scope or display_mode(request)) if request.method=='GET' else 'formal'
        token=_scope.set(mode)
        try:
            response=view(request,*args,**kwargs)
            response['X-Research-Project-Mode']=mode
            response['Cache-Control']='private, no-store'
            if mode=='showcase' and response.get('Content-Disposition'):
                response['Content-Disposition']='attachment; filename="showcase_funds.csv"'
            return response
        finally:
            _scope.reset(token)
    return wrapped

def project_identity_read(view):
    """Resolve a project by its actual source, independent of the dashboard dataset."""
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        raw=request.GET.get('id','')
        try:
            pid=int(raw)
        except (TypeError,ValueError):
            return display_read(view)(request,*args,**kwargs)
        mode='showcase' if Project.objects.filter(pk=pid,is_demo=True,data_source=SHOWCASE_SOURCE).exists() else 'formal'
        return display_read(view,scope=mode)(request,*args,**kwargs)
    return wrapped

def business_projects():
    return Project.objects.filter(is_demo=True,data_source=SHOWCASE_SOURCE) if showcase_active() else formal_projects()

def _related(model):
    qs=model.objects.filter(project__in=business_projects())
    return qs.filter(is_demo=True,data_source=SHOWCASE_SOURCE) if showcase_active() else qs.filter(is_demo=False).exclude(data_source=QUARANTINE_SOURCE)

def business_funds(): return _related(FundDetail)
def business_budgets(): return _related(FundBudget)
def business_cooperations(): return _related(Cooperation)
def business_warnings(): return RiskWarning.objects.filter(project__in=business_projects())

def public_awards_for(dept=None,teacher=None,year=None):
    from django.db.models import Q
    from .models import ProjectAwardArchive
    qs=ProjectAwardArchive.objects.select_related('teacher','teacher__dept','project').all()
    if dept is not None: qs=qs.filter(teacher__dept=dept)
    if teacher is not None: qs=qs.filter(teacher=teacher)
    if year not in (None,'all',''):
        qs=qs.filter(Q(award_year=int(year))|Q(award_year__isnull=True,announcement_year=int(year)))
    return qs
