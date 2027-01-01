"""Extract visible instructions as a read-only flow with Markdown line ranges.

No model, shell, network, code execution or Markdown HTML renderer is involved.
Only an explicit concurrency marker may create a parallel region. A list of
topics is an outline, not a set of execution dependencies.
"""
from dataclasses import dataclass
import re

NUMBER = r'(?:\d{1,3}(?:\.\d{1,3}){0,3}|[一二三四五六七八九十百〇零两]{1,5})'
MARKER = re.compile(
    r'^(?:(?:step|phase|stage|task)\s*#?\s*' + NUMBER + r'(?:[a-z]\b)?'
    r'|第\s*' + NUMBER + r'\s*(?:步|阶段|部分|环节)'
    r'|(?:步骤|阶段|环节|任务)\s*' + NUMBER +
    r'|[（(]' + NUMBER + r'[)）]'
    r'|' + NUMBER + r'[、.．)）](?!\d)'
    r'|\d{1,3}(?:\.\d{1,3})*[a-z](?=[.:：、)）\s])'
    r'|\d{1,3}(?:\.\d{1,3})+(?=\s)'
    r'|' + NUMBER + r'(?=[:：]))[\t .:：、．\-–—]*', re.I)
BULLET = re.compile(r'^(?:[-+*•▪]\s+|[a-zA-Z][.)、]\s+)(?:\[[ xX]\]\s*)?')
WORK = re.compile(r'^(?:执行|主要|核心|操作|处理|具体|标准|工作|任务|完整|主|运行|基本|制作|生成|审核|使用|实施|业务|推荐|详细|自动化|默认|整体|常规|通用)*(?:步骤|流程|工作流|顺序|方法|阶段|流程图)(?:$|[：:\s（(]|如下)|^(?:the |main |default |execution |process |recommended |core |ordered )*(?:how to (?:run|use)|workflow|work flow|process|procedure|instructions|steps|pipeline|execution|stages|sequence|runbook)(?:$|\W)', re.I)
NONSTEP = re.compile(r'^(?:references?|see also|appendix|examples?|sample (?:input|output)|usage examples?|notes?|changelog|metadata|configuration|limitations|glossary|resources?|tools?|constraints?|rules?|prerequisites?|overview|description|inputs?|output format|triggers?|when to use|safety|requirements|dependencies|faq|parameters|tips)(?:\b|$)|^(?:概述|说明|背景|配置|前置条件|示例|例子|案例|适用范围|触发条件|常见问题|参考资料|参考文件|输入要求|输入参数|输出格式|文件索引|本地索引|更新记录|版本记录|注意事项|约束|禁忌|工具清单|附录|资源目录)(?:$|[：:（( ])',re.I)
PARALLEL = re.compile(r'并行|并发(?:执行|运行|启动|处理|调用|发起|完成|开展|下载)|同时(?:进行|执行|启动|处理|开展|运行|完成|发起|检查|生成|收集|读取|获取|校验|调用)|\b(?:parallel(?:ly|ize[ds]?)?|concurrent(?:ly)?|simultaneously|in tandem|at the same time)\b', re.I)
NEGATED = re.compile(r'(?:不能|不应|不许|不允许|不得|禁止|避免|不要|不可|无需|不|严禁|请勿)(?:使用|采用|进行|开启|做)?(?:并行|并发|同时|异步)|(?:禁止|不得).{0,8}并行|\b(?:never|cannot|avoid|not|no|disable|without|don.t|mustn.t)\b.{0,26}\b(?:parallel|concurrent|simultaneous|async|background)',re.I)
TOPIC = re.compile(r'并行(?:度|性|口|架构|能力|计算|参数|效率|性能|配置|模式|测试指标)|\bparallel (?:port|performance|speedup|parameter|settings|computing)\b', re.I)
BACKGROUND = re.compile(r'^(?:先|然后|再|可|请|开始|启动|在)?(?:异步(?!接口|模式|参数|任务数)|后台(?:启动|处理|执行|运行|生成|准备|调用|提交|导出|下载|上传|收集|保存|完成|发送|同步|任务|计算|构建))|(?:转入|放到|在)后台(?:执行|运行|处理|生成|进行|继续|等待)|无需等待|不阻塞|(?:(?:\bin the |\bas a )background\b|\basync(?:hronous(?:ly)?)?\b|\bnon[- ]blocking\b|\bfire[- ]and[- ]forget\b)',re.I)
WAIT = re.compile(r'^(?:等待|等到|待.{1,18}(?:完成|结束)|汇合|同步等待|收齐|全部完成|wait\b|await\b|join\b|once (?:all|both)\b|after (?:all|both)\b)',re.I)
IF = re.compile(r'^(?:如果|若|当.{1,45}时|只要|如遇|如有|未通过时|通过时|需要.{1,16}时|用户要求.{1,20}时|if\b|when\b|unless\b|on (?:success|failure)\b)',re.I)
ELSE = re.compile(r'^(?:否则|如不满足|其余情况|反之|若不|else\b|otherwise\b|if not\b|on failure\b)',re.I)
CHOICE = re.compile(r'^(?:按.{0,12}(?:分支|选择其一|选择一条)|条件分支|分情况处理|二选一|选择一条路径|根据.{0,15}(?:选择|分支)|choose (?:one|a path)|branches\b|conditional branches\b|if .{1,35}\bthen\b)',re.I)
PREP = re.compile(r'^(?:按(?:照)?(?:以下|下列|如下)|(?:工作)?流程如下|依次(?:执行|完成|处理|进行)|follow (?:these|the) steps|do the following|proceed as follows)',re.I)
ORDER = re.compile(r'^(?:首先|先(?!生)|接着|之后|然后|最后|再(?!次)|第一步|下一步|最终|first(?:ly)?\b|next\b|then\b|after that\b|finally\b)',re.I)
JOIN_TEXT = re.compile(r'(?:[，,;；。]\s*|\s+)(?=(?:全部完成后|两项完成后|待两项|待全部|完成后再|汇总后|最后|然后|再(?:合并|汇总|生成|输出|提交|发布)|(?:and )?then\b|finally\b|once (?:all|both)\b))',re.I)
MAX_NODES=160
MAX_DEPTH=5


def plain(value):
    """Keep meaningful content including identifiers, drop formatting markers."""
    s=re.sub(r'!?\[([^\]\n]{0,300})\]\([^)\n]{0,600}\)',r'\1',value)
    s=re.sub(r'<(?:br\s*/?|/?(?:b|strong|i|em|code|span|p|small|u|kbd))>', ' ',s,flags=re.I)
    s=re.sub(r'(\*\*|__|~~|\x60+)', '',s)
    s=re.sub(r'(?<!\w)\*([^*\n]+)\*(?!\w)',r'\1',s)
    return ' '.join(s.split()).strip()


def parallel(text):
    lead=re.split(r'[。！？\n;；]',text,1)[0][:165]
    return bool(PARALLEL.search(lead) and not NEGATED.search(text[:200]) and not TOPIC.search(lead))


def first_sentence(s, limit=110):
    s=s.strip()
    if not s:return ''
    v=re.split(r'(?<=[。！？；])|(?<=[.!?;])\s+',s,1)[0]
    if len(v)<=limit:return v
    cut=v.rfind(' ',limit//2,limit)
    return v[:cut if cut>0 else limit].rstrip(' ,，;；')+'…'


def name_and_note(text,detail='',heading=False):
    s=plain(text).rstrip('：:')
    if heading:
        label=s
        note=first_sentence(detail)
    else:
        parts=re.split(r'(?<=[。！？；])|(?<=[.!?;])\s+|(?<!https)(?<!http)[:：](?!/)',s,1)
        label=parts[0].strip()
        note=' '.join(p for p in [parts[1].strip() if len(parts)>1 else '',detail] if p)
        if len(label)>42:
            clauses=re.split(r'(?:[，,；;]\s+|[，；])',label,1)
            if len(clauses)>1 and 5<=len(clauses[0])<=65:
                label=clauses[0]
                note=clauses[1]+(' '+note if note else '')
    if len(label)>89:
        note=label[88:]+' '+note
        label=label[:88]+'…'
    return label.rstrip('。；，;').removesuffix('.').strip() or s[:80],first_sentence(note.strip())


@dataclass
class Line:
    n:int
    text:str
    indent:int=0
    level:int=0
    mark:str=''
    raw:str=''


def read_lines(body,tables=None):
    raw=body.replace('\r\n','\n').replace('\r','\n').split('\n')
    start=0
    if raw and raw[0].strip().lstrip('\ufeff')=='---':
        start=next((i+1 for i in range(1,len(raw)) if raw[i].rstrip() in ('---','...')),0)
    rows=[]
    fence=''
    comment=False
    for n,value in enumerate(raw[start:],start+1):
        text=value.strip()
        if fence:
            if re.fullmatch(re.escape(fence[0])+'{'+str(len(fence))+r',}\s*',text):fence=''
            continue
        if comment:
            if '-->' in text:comment=False
            continue
        if text.startswith('<!--'):
            comment='-->' not in text
            continue
        code=re.match(r'^(\x60{3,}|~{3,})',text)
        if code:
            fence=code[1]
            continue
        if text.startswith('|') and tables is not None:tables.add(n)
        if not text or text.startswith(('>','|')) or re.fullmatch(r'[-*_= ]{3,}',text):continue
        indent=len(value.expandtabs(4))-len(value.expandtabs(4).lstrip())
        h=re.match(r'^(#{1,6})\s+(.+)',text)
        level=len(h[1]) if h else 0
        if h:text=re.sub(r'\s+#+$','',h[2])
        dash=BULLET.match(text)
        if dash:text=text[dash.end():]
        s=plain(text)
        marker=MARKER.match(s)
        mark=''
        if marker and s[marker.end():].strip():
            mark='number'
            s=s[marker.end():].strip()
        elif dash:mark='bullet'
        if s:rows.append(Line(n,s,indent,level,mark,value))
    return rows,raw


def spans(rows,indices,last):
    """Source ranges are one-based and inclusive."""
    for index,i in enumerate(indices):
        nxt=indices[index+1] if index+1<len(indices) else len(rows)
        end=rows[nxt].n-1 if nxt<len(rows) else last
        yield rows[i],rows[i+1:nxt],end


def main_headers(rows):
    depth=min((r.level for r in rows if r.level),default=0)
    if not depth:return []
    return [i for i,r in enumerate(rows) if r.level==depth]


def split_steps(t):
    """Only expand an inline sequence if its order is actually signalled."""
    if '→' in t and not re.search(r'(?:示例|例如|如：|比如|e\.g\.|example|sample|such as)',t,re.I):
        terms=[x.strip() for x in t.strip('。').split('→')]
        if 2<=len(terms)<=12 and all(1<len(x)<85 for x in terms):return terms
    if not (ORDER.match(t) or parallel(t) or BACKGROUND.search(t)):return [t]
    terms=[x.strip() for x in re.split(
        r'(?:[，,;；。]\s*|[.]\s+|\s+(?=then\b))(?=(?:然后|最后|接着|随后|再(?!次)|接下来|并行(?:执行|处理|完成|进行)|同时(?:执行|启动|处理)|异步(?:执行|启动|处理)|(?:and )?then\b|next\b|finally\b|in parallel\b|after that\b))',t,flags=re.I)]
    return [x for x in terms if x] or [t]


def inline_branches(s):
    if not parallel(s):return []
    match=PARALLEL.search(s)
    before=s[:match.start()].strip(' ,，:：;；。')
    terms=s[match.end():].strip(' ,，:：;；。.')
    terms=re.sub(r'^(?:执行|进行|处理|开展|启动|完成|运行|展开|发起|运行以下任务|execute|perform|run|start)\s*','',terms,flags=re.I)
    if not terms and before:
        terms=re.sub(r'^(?:run|execute|perform|start|do)\s+','',before,flags=re.I)
        terms=re.sub(r'\s+in$','',terms,flags=re.I)
    if ':' in terms or '：' in terms:
        terms=re.split('[:：]',terms,1)[1]
    terms=JOIN_TEXT.split(terms,maxsplit=1)[0]
    values=[v.strip(' -。,.，') for v in re.split(r'[、，,;；+]|(?<![组总共和])和(?!平)|以及|与|及(?!时)|并且|\s+(?:and|&)\s+',terms,flags=re.I)]
    values=[v for v in values if v]
    if len(values)<2 or len(values)>16 or any(len(x)>150 or WAIT.search(x) for x in values):return []
    return values

def anchors(rows,mark=''):
    """Find the outermost level of a Markdown list."""
    lv=min((x.indent for x in rows if x.mark and (not mark or x.mark==mark)),default=None)
    return [i for i,x in enumerate(rows) if x.indent==lv and x.mark and (not mark or x.mark==mark)]


class Reader:
    def __init__(self,body):
        self.tables=set()
        self.rows,self.raw=read_lines(body,self.tables)
        self.budget=MAX_NODES
        self.limited=False
        self.heading=''
        self.intro=''
        self.mode='ordered'
        self.reason='numbered'

    def span_end(self,n,finish):
        finish=min(finish,len(self.raw))
        while finish>n and not self.raw[finish-1].strip():finish-=1
        return max(n,finish)

    def make(self,r,end,tail=(),kind='step',branches=None,children=None):
        if self.budget<1:
            self.limited=True
            return None
        self.budget-=1
        info=next((x.text for x in tail if not x.level), '')
        title,note=name_and_note(r.text,info,bool(r.level))
        if not title:title=r.text[:80]
        label=r.text[:160]
        if kind=='step' and not NEGATED.search(label):
            if WAIT.match(label):
                kind='wait'
            elif BACKGROUND.search(label) and not re.search(r'^(?:check|do not|核对|检查|是否|支持|查看|测试|禁止|不要|配置|选择)',label,re.I):
                kind='async'
            elif IF.match(label) or ELSE.match(label):
                kind='conditional'
        if kind=='step' and parallel(label):kind='concurrent'
        node=dict(kind=kind,title=title,note=note,start=r.n,end=self.span_end(r.n,end))
        if branches:node['branches']=branches
        if children:node['children']=children
        return node

    def group(self,r,tail,end,children,depth):
        """Group only an explicitly introduced fork. Siblings remain siblings."""
        label=r.text
        header=(tail[0] if tail and not tail[0].level and not tail[0].mark else None)
        fork_type=lambda t:'parallel' if parallel(t) else 'choice' if CHOICE.search(t) else ''
        head=r if fork_type(label) else (header if header and fork_type(header.text) else None)
        kind=fork_type(head.text) if head else ''
        if len(children)>1 and kind:
            if self.budget<1:
                self.limited=True
                return children
            return [self.make(r,end,tail,kind,branches=children)]
        words=inline_branches(head.text) if head and kind=='parallel' else []
        if words and not children and self.budget>=len(words)+1:
            branches=[self.make(Line(head.n,v),head.n) for v in words]
            return [self.make(r,end,tail,'parallel',branches=branches)]
        if r.level and not r.mark and (WORK.search(label) or label.lower() in ('steps','工作流')) and children:
            return children
        if self.budget<1:
            self.limited=True
            return children
        return [self.make(r,end,tail,children=children)]

    def pieces(self,r,tail,end,depth=0):
        if self.budget<=0:
            self.limited=True
            return []
        if depth>=MAX_DEPTH:
            if tail:self.limited=True
            return [self.make(r,end,tail)]
        if not r.level and not tail:
            bits=split_steps(r.text)
            if len(bits)>1:
                nodes=[]
                for bit in bits:
                    if not self.budget:
                        self.limited=True
                        break
                    nodes.extend(self.group(Line(r.n,bit),[],end,[],depth))
                return nodes
        children=[]
        if tail:
            lead=tail[0].text if not tail[0].level and not tail[0].mark else ''
            split=parallel(r.text) or CHOICE.match(r.text) or parallel(lead) or CHOICE.match(lead)
            subheads=main_headers(tail)
            if subheads and (split or all(tail[i].mark=='number' for i in subheads)):
                children=self.collect(tail,subheads,end,depth+1)
            else:
                indices=anchors(tail,'' if split or WORK.match(r.text) else 'number')
                if len(indices)>=2 and (split or r.level or all(tail[j].indent>r.indent for j in indices)):
                    children=self.collect(tail,indices,end,depth+1)
            if split and not children:
                simple=[x for x in tail if x.text and not x.level and not x.mark and not PREP.match(x.text)]
                if 2<=len(simple)<=8 and r.level and all(len(x.text)<90 and not WAIT.match(x.text) for x in simple):
                    children=[self.make(x,x.n) for x in simple[:max(0,self.budget-1)]]
        return self.group(r,tail,end,children,depth)

    def collect(self,rows,idx,end,depth=0):
        result=[]
        for row,tail,last in spans(rows,idx,end):
            if not self.budget:
                self.limited=True
                break
            result.extend(self.pieces(row,tail,last,depth))
        return result

    def chunk(self,rows,end,explicit=False):
        if not rows:return []
        # A marked introduction followed by a list means branches, not three
        # sequential steps. Separate any explicit following join.
        key=next((i for i,r in enumerate(rows) if not r.mark and (parallel(r.text) or CHOICE.match(r.text)) and
                  i+1<len(rows) and rows[i+1].mark),None)
        if key is not None:
            j=key+1
            while j<len(rows) and (rows[j].mark and not WAIT.match(rows[j].text) and not ORDER.match(rows[j].text)):j+=1
            if j-key>2:
                before=self.chunk(rows[:key],rows[key-1].n,explicit) if key else []
                mid=self.pieces(rows[key],rows[key+1:j],rows[j-1].n)
                self.reason='explicit'
                return before+mid+self.chunk(rows[j:],end,explicit)
        numbered=anchors(rows,'number')
        bullets=anchors(rows)
        if len(numbered)>=2 or (numbered and len(bullets)==1):
            self.reason='numbered'
            return self.collect(rows,numbered,end)
        if bullets and (explicit or rows[0].mark or len(bullets)>=2):
            if not explicit and not ORDER.match(rows[bullets[0]].text) and not PREP.match(rows[0].text):
                self.mode='outline'
                self.reason='list'
            return self.collect(rows,bullets,end)
        prose=[r for r in rows if not r.level and not re.match(r'^(?:资源根目录|文件路径|version:|description:|name:)',r.text,re.I)]
        if not prose:prose=[r for r in rows if not r.level]
        inferred=any(ORDER.match(x.text) or len(split_steps(x.text))>1 or parallel(x.text) for x in prose)
        if not explicit and not inferred:
            self.mode='outline'
            self.reason='paragraphs'
        else:self.reason='explicit'
        idx=[i for i,x in enumerate(prose) if not PREP.match(x.text) or len(prose)==1]
        return self.collect(prose,idx,end)

    def table(self):
        """A table with a step column can be the entire procedure."""
        output=[]
        header=None
        for i,v in enumerate(self.raw,1):
            line=v.strip()
            if i not in self.tables:
                header=None
                continue
            cells=[plain(x.strip()) for x in line.strip('|').split('|')]
            if not header:
                step=next((j for j,c in enumerate(cells) if re.fullmatch(r'(?:步骤|阶段|step|stage|step #|step no\.?)',c,re.I)),None)
                if step is not None:
                    header=(step,len(cells))
                continue
            step,width=header
            if len(cells)!=width or all(re.fullmatch(':?-+:?',c) for c in cells):continue
            if not self.budget:
                self.limited=True
                break
            rest=[v for j,v in enumerate(cells) if j!=step and v]
            if not rest:continue
            title=cells[step]
            if re.fullmatch(r'(?:第|step\s*)?'+NUMBER+'步?',title,re.I):title=rest.pop(0)
            node=self.make(Line(i,title),i)
            if rest:node['note']=first_sentence(' · '.join(rest))
            output.append(node)
        return output

    def read(self):
        rows=self.rows[:]
        if rows and rows[0].level==1 and not rows[0].mark and not any(r.level==1 for r in rows[1:]):
            self.heading=rows[0].text
            rows=rows[1:]
        heads=main_headers(rows)
        last=len(self.raw)
        if not heads:
            if not any(r.mark for r in rows):
                table=self.table()
                if table:
                    self.reason='table'
                    return table
            return self.chunk(rows,last,bool(WORK.search(self.heading)))
        sections=list(spans(rows,heads,last))
        ordered=[i for i in heads if rows[i].mark=='number']
        lead=rows[:heads[0]]
        self.intro=first_sentence(next((r.text for r in lead if not r.mark and not r.text.startswith('资源根目录')),''))
        if len(ordered)>=2:
            self.reason='numbered'
            return self.collect(rows,ordered,last)
        # Prefer a designated workflow over a neighboring requirements list.
        for r,tail,end in sections:
            if not WORK.match(r.text) or parallel(r.text) or not tail:continue
            sub=main_headers(tail)
            if sub:
                self.reason='explicit'
                return self.collect(tail,sub,end)
            seq=self.chunk(tail,end,True)
            if seq:return seq
        valid=[(r,t,e) for r,t,e in sections if not NONSTEP.match(r.text)]
        if not valid:valid=sections
        if len(valid)==1:
            r,t,e=valid[0]
            if not parallel(r.text) and not CHOICE.match(r.text) and len(anchors(t,'number'))>=2:
                return self.chunk(t,e,True)
        if not ordered and not any(parallel(r.text) or ORDER.match(r.text) or CHOICE.match(r.text) for r,t,e in valid):
            self.mode='outline'
            self.reason='headings'
        else:self.reason='explicit'
        result=[]
        if lead and not ordered:
            if len(anchors(lead,'number'))>=2:
                result.extend(self.chunk(lead,lead[-1].n))
            elif ORDER.match(lead[0].text) and len(lead[0].text)>4:
                for r in lead[:3]:
                    if r.mark or r.text.startswith(('资源根目录','参考资料')):break
                    result.extend(self.pieces(r,[],r.n))
        for r,t,e in valid:
            if not self.budget:
                self.limited=True
                break
            result.extend(self.pieces(r,t,e))
        return result


def extract(body):
    reader=Reader(body)
    items=reader.read()
    if not items:reader.mode='empty'
    return dict(heading=reader.heading,intro=reader.intro,mode=reader.mode,
                reason=reader.reason,items=items,limited=reader.limited)
