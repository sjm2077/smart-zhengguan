"""Read-only collector for public SDU staff directories; caches evidence locally."""
import json, re, time, hashlib, urllib.request, urllib.parse
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / 'data' / 'official'
CACHE.mkdir(parents=True, exist_ok=True)
DATE = '2026-11-20'
BASE = 'https://pspa.sdu.edu.cn/'

class Node:
    def __init__(self, tag='', attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs or []), parent, []
    def text(self, sep=' '):
        if self.tag in ('script','style','noscript'): return ''
        return sep.join(c if isinstance(c,str) else c.text(sep) for c in self.children)
    def nodes(self):
        yield self
        for c in self.children:
            if isinstance(c,Node): yield from c.nodes()

class Tree(HTMLParser):
    def __init__(self, html):
        super().__init__(); self.root=Node(); self.current=self.root; self.feed(html)
    def handle_starttag(self, tag, attrs):
        n=Node(tag,attrs,self.current);self.current.children.append(n)
        if tag not in ('br','img','input','meta','link','hr','source','area','wbr'):self.current=n
    def handle_endtag(self,tag):
        n=self.current
        while n.parent and n.tag!=tag:n=n.parent
        if n.parent:self.current=n.parent
    def handle_data(self,text):self.current.children.append(text)

def clean(text): return re.sub(r'\s+',' ',text).strip()
def norm_name(text):
    text=clean(text)
    return re.sub(r'\s+','',text) if re.search('[\u4e00-\u9fff]',text) else text
def fetch(url):
    url=url.replace('http://','https://')
    host=urllib.parse.urlparse(url).hostname or ''
    if not (host=='sdu.edu.cn' or host.endswith('.sdu.edu.cn')):raise ValueError('Non-SDU host')
    path=CACHE/(hashlib.sha256(url.encode()).hexdigest()[:16]+'.html')
    if path.exists():return path.read_text(encoding='utf-8'),url
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; AcademicDirectoryReview/1.0)'})
    with urllib.request.urlopen(req,timeout=22) as r:
        final=r.url
        if not (urllib.parse.urlparse(final).hostname or '').endswith('sdu.edu.cn'):raise ValueError('Non-SDU redirect')
        raw=r.read(); html=raw.decode('utf-8',errors='replace')
    path.write_text(html,encoding='utf-8');time.sleep(.25);return html,final

def article(root):
    return next((n for n in root.nodes() if n.attrs.get('id','') in ('vsb_content','vsb_content_2','vsb_content_3')),root)

def collect():
    index=BASE+'jytd/qzjs.htm';html,_=fetch(index);root=Tree(html).root
    people=[];dept='';rank=''
    for n in root.nodes():
        cl=n.attrs.get('class','')
        if cl in ('h1_box','h1_box1'):dept=clean(n.text())
        if 'h2_box' in cl:rank=clean(n.text())
        if n.tag=='a' and n.parent and n.parent.tag=='li':
            ancestors=[];p=n.parent
            while p:ancestors.append(p.attrs.get('class',''));p=p.parent
            if dept and 'ul_box' in ancestors:
                name=norm_name(n.text());url=urllib.parse.urljoin(index,n.attrs.get('href',''))
                people.append(dict(name=name,department=dept,title=rank if rank!='博士后' else '未公开',category='博士后' if rank=='博士后' else '全职教师',url=url,index=index))
    postdoc=BASE+'jytd/bsh.htm';html,_=fetch(postdoc);post=Tree(html).root
    # The public postdoc directory currently has two entries; use anchors within the article list.
    for n in post.nodes():
        if n.tag=='a' and 'faculty.sdu.edu.cn/' in n.attrs.get('href',''):
            name=norm_name(n.text())
            if name and name not in [x['name'] for x in people]:people.append(dict(name=name,department='未公开',title='未公开',category='博士后',url=urllib.parse.urljoin(postdoc,n.attrs['href']),index=postdoc))
    admin=BASE+'info/1174/16153.htm';html,_=fetch(admin)
    (CACHE/'admin-text.txt').write_text(article(Tree(html).root).text('\n'),encoding='utf-8')
    leaders=BASE+'xygk/xrld.htm'
    home,_=fetch(BASE)
    link=next((n.attrs['href'] for n in Tree(home).root.nodes() if n.tag=='a' and clean(n.text())=='现任领导'),None)
    if link:leaders=urllib.parse.urljoin(BASE,link)
    h,_=fetch(leaders);(CACHE/'leaders-text.txt').write_text(article(Tree(h).root).text('\n'),encoding='utf-8')
    (CACHE/'directory.json').write_text(json.dumps(people,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Directory entries:',len(people),flush=True)
    def profile(p):
        try:
            h,url=fetch(p['url']);root=Tree(h).root;content=article(root)
            text=clean(content.text(' '));lines=[clean(x) for x in content.text('\n').splitlines() if clean(x)]
            return dict(**p,finalUrl=url,text=text,lines=lines,error='')
        except Exception as e:return dict(**p,text='',lines=[],error=str(e))
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(profile,p) for p in people]
        for i,f in enumerate(as_completed(jobs)):
            records.append(f.result())
            if (i+1)%10==0:print('Profiles:',i+1,'/',len(people),flush=True)
    records.sort(key=lambda x:next(i for i,p in enumerate(people) if p['name']==x['name']))
    (CACHE/'profiles.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Saved',len(records),'profiles; failed',sum(bool(p['error']) for p in records),flush=True)

if __name__=='__main__':collect()
