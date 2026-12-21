"""Aggregate only, fixed trial rubric; never infer evaluation from grades."""
from collections import defaultdict

MAJORS = ('行政管理','政治学与行政学','国际政治','科学社会主义','行政管理+电子科学与技术双学位','国际政治＋英语双学位')
COURSES = ('SPPA101','SPPA102','SPPA201','SPPA202','SPPA203','SPPA204','SPPA301','SPPA302','SPPA303','SPPA304')
DIMENSIONS = ('content','method','organization','assessment','guidance','resources')
LABELS = ('教学内容','教学方法','课堂组织','考核合理性','课后指导','教学资源')
KEYS = ('overall', *DIMENSIONS)
LEVELS = ('非常满意','满意','一般','不满意')
WEIGHTS = (100,75,50,25)
SCOPE = 'SPPA学院现有10门已规范化课程；仅纳入人工核实为本科的教学班—专业评价组。非完整学院评教名册。'


def validate(planned, ratings):
    if type(planned) is not int or not 1 <= planned <= 65535:
        raise ValueError('应评人数须为1至65535的整数。')
    if not isinstance(ratings, dict) or set(ratings) != set(KEYS):
        raise ValueError('必须提供总体满意度与六个维度的四级评价人数。')
    for key in KEYS:
        counts = ratings[key]
        if not isinstance(counts,list) or len(counts)!=4 or any(type(n) is not int or n<0 or n>planned for n in counts):
            raise ValueError('各等级人数必须为非负整数，且不得超过应评人数。')
    n = sum(ratings['overall'])
    if n > planned or any(sum(ratings[k]) != n for k in DIMENSIONS):
        raise ValueError('七项评价的有效人数必须一致，且不得超过应评人数。')
    return n


def pct(a,b): return round(a*100/b,2) if b else None


def summarize(rows):
    totals={k:[0]*4 for k in KEYS}; planned=0; n=0; courses=set(); classes=set(); covered_courses=set(); covered_classes=set()
    for row in rows:
        count=validate(row['planned'],row['ratings']); planned+=row['planned']; n+=count
        courses.add(row['course_id']); classes.add(row['class_id'])
        if count: covered_courses.add(row['course_id']); covered_classes.add(row['class_id'])
        for key in KEYS:
            totals[key]=[a+b for a,b in zip(totals[key],row['ratings'][key])]
    def score(counts): return round(sum(a*b for a,b in zip(counts,WEIGHTS))/sum(counts),2) if sum(counts) else None
    # Aggregate counts first, then calculate weighted mean; never average class percentages.
    dimension_total=[sum(totals[key][i] for key in DIMENSIONS) for i in range(4)]
    return {'planned':planned,'responses':n,'groups':len(rows),'classes':len(classes),'courses':len(courses),
            'covered_classes':len(covered_classes),'covered_courses':len(covered_courses),
            'class_coverage':pct(len(covered_classes),len(classes)),'course_coverage':pct(len(covered_courses),len(courses)),
            'response_rate':pct(n,planned),'score':score(dimension_total),'satisfaction':pct(sum(totals['overall'][:2]),n),
            'dimensions':[{'key':key,'label':label,'counts':totals[key],'score':score(totals[key]),'rates':[pct(x,n) for x in totals[key]]} for key,label in zip(DIMENSIONS,LABELS)]}


def group_by_major(rows):
    groups=defaultdict(list)
    for row in rows: groups[row['major']].append(row)
    return [{'major':m,**summarize(groups[m])} for m in MAJORS if m in groups]
