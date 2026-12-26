"""Python 3.8+. Checks the teaching instance and the two local proxies."""
import json,sys
from urllib.request import build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.parse import quote
class Strict(HTTPRedirectHandler):
    def redirect_request(self,*args): return None
client=build_opener(ProxyHandler({}),Strict())
def get(port,path):
    with client.open('http://127.0.0.1:'+str(port)+path,timeout=6) as r:
        return json.loads(r.read(1000000).decode('utf-8'))
def require(ok,msg):
    if not ok: raise ValueError(msg)
def run(port):
    base=('/api-teaching' if port==3000 else '')+'/api/platform/'
    o=get(port,base+'overview/')
    require(o.get('available') is not False,'缺少本地 undergrad_public.json')
    require(o.get('scope')=='政管学院本科教学公开资料' and o.get('is_demo') is False and o.get('sandbox') is False,'范围或来源不符')
    print(port,'公开目录、课程参考、通知',o['faculty_directory'],o['curriculum_titles'],o['notice_count'])
    n=get(port,base+'notices/?limit=8')
    require(n['count']==o['notice_count'] and n['items'] and all(i['sourceUrl'].startswith('https://pspa.sdu.edu.cn/') for i in n['items']),'学院通知异常')
    s=get(port,base+'search/?q='+quote('公共行政学'))
    require(any(x['title']=='公共行政学' and x['type']=='course' for x in s['items']),'缺少公开课程参考')
    w=get(port,base+'warnings/')
    require(w['meta'].get('available') is True or (w['meta'].get('available') is False and w['count'] is None and w['items']==[]),'预警状态异常')
    print(port,'OK', '预警已配置' if w['meta']['available'] else '预警尚无正式批次')
    return o,n,s
if __name__=='__main__':
    failures=[]
    ref=None
    for p in [8000,5174,3000]:
        try:
            result=run(p)
            if ref is None:ref=result
            require(result==ref,'概览、通知或搜索与后端不一致')
        except Exception as e:
            failures.append(p)
            print('FAIL',p,e)
    if failures:sys.exit('请检查端口 '+str(failures))
    print('PROXY OK | 仍需在主门户点击教学入口、搜索和通知')
