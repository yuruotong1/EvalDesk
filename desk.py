import studio,providers,shared_rules
import skill_chat
import catalog
import assessment
import regressions
import sys,webbrowser,threading,json,os,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from core import BASE,DB,init,check,get,history,overview,change,js
PORT=int(os.environ.get('EVALDESK_PORT',18767))
ADDR=f'127.0.0.1:{PORT}'
ORIGIN='http://'+ADDR
def config():
    args=['--mcp','--full'] if getattr(sys,'frozen',False) else ['-B',str(BASE/'bridge.py'),'--full']
    server=dict(command=sys.executable,args=args,
                env=dict(EVALDESK_HOME=str(DB.resolve().parent),EVALDESK_PORT=str(PORT)))
    return {'mcpServers':{'evodesk':server}}
static={'/regressions.js':('regressions.js','text/javascript'),'/regressions.css':('regressions.css','text/css'),'/rules.js':('rules.js','text/javascript'),'/rules.css':('rules.css','text/css'),'/studio.js':('studio.js','text/javascript'),'/studio.css':('studio.css','text/css'),'/catalog.js':('catalog.js','text/javascript'),'/catalog.css':('catalog.css','text/css'),'/evaluate.js':('evaluate.js','text/javascript'),'/evaluate.css':('evaluate.css','text/css'),'/structure.js':('structure.js','text/javascript'),'/structure.css':('structure.css','text/css'),'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript'),'/article':('article.html','text/html')}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,code=200,mime='application/json'):
        if not isinstance(data,bytes):data=js(data).encode()
        self.send_response(code)
        for k,v in {'Content-Type':mime+'; charset=utf-8','Content-Length':str(len(data)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Cross-Origin-Resource-Policy':'same-origin','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def dispatch(self):
        if self.headers.get('Host')!=ADDR or self.headers.get('Origin',ORIGIN)!=ORIGIN:return self.reply({'error':'Invalid origin'},403)
        url=urlsplit(self.path);p=url.path;params=parse_qs(url.query)
        try:
            if self.command=='POST' and p=='/api/skill-import':
                check(self.headers.get('Content-Type')=='application/octet-stream' and self.headers.get('X-EvalDesk')=='1' and self.headers.get('Origin')==ORIGIN,'Invalid request origin')
                n=int(self.headers.get('Content-Length',0));check(0<n<=catalog.MAX,'File size limit  16 MB')
                return self.reply(catalog.store(self.rfile.read(n),params['type'][0]))
            if self.command=='POST':
                check(p in ('/api/regressions','/api/rules','/api/studio','/api/change','/api/mcp/change','/api/evaluation','/api/library','/api/skill-chat') and self.headers.get('Content-Type')=='application/json' and self.headers.get('X-EvalDesk')=='1' and self.headers.get('Origin')==ORIGIN,'Invalid request origin')
                n=int(self.headers.get('Content-Length',0));check(0<n<=6000000,'Invalid request size')
                data=json.loads(self.rfile.read(n))
                if p=='/api/regressions':
                    if 'workspace' in data:
                        check(data.pop('workspace')==str(DB.resolve()),'Different workspace. Copy the current MCP config.')
                    return self.reply(regressions.action(data))
                if p=='/api/rules':return self.reply(shared_rules.change(data))
                if p=='/api/studio':return self.reply(studio.action(data))
                if p=='/api/mcp/change':
                    check(data.pop('workspace',None)==str(DB.resolve()),'Different workspace. Copy the current MCP config.')
                    return self.reply(change(data,'MCP'))
                if p=='/api/evaluation' and 'workspace' in data:
                    check(data.pop('workspace')==str(DB.resolve()),'Different workspace. Copy the current MCP config.')
                    if data['cmd']=='status':
                        return self.reply(assessment.status(data['sid'],data.get('job','')))
                if p=='/api/skill-chat':return self.reply(skill_chat.action(data))
                if p=='/api/library':return self.reply(catalog.library(data))
                return self.reply(assessment.action(data) if p=='/api/evaluation' else change(data))
            if p in static:
                file,mime=static[p];return self.reply((BASE/'static'/file).read_bytes(),mime=mime)
            if p=='/api/regressions':
                return self.reply(regressions.listing(params.get('skill',[''])[0],params.get('id',[''])[0]))
            if p=='/api/rules':return self.reply(shared_rules.catalog())
            if p=='/api/agents':return self.reply(assessment.ai.available())
            if p=='/api/models':return self.reply(providers.public())
            if p=='/api/health':return self.reply({'service':'evaldesk-community-1'})
            if p=='/api/evaluation':return self.reply(assessment.status(params['id'][0],params.get('job',[''])[0],params.get('detail',[''])[0]=='1',params.get('scores',[None])[0]))
            if p=='/api/skill':
                entry=catalog.detail(params['id'][0],params.get('file',['SKILL.md'])[0])
                entry['chat']=skill_chat.binding(entry['name'])
                return self.reply(entry)
            if p=='/api/skill-zip':return self.reply(catalog.export(params['id'][0]),mime='application/zip')
            if p=='/api/library':return self.reply(catalog.library())
            if p=='/api/skills':return self.reply(assessment.ai.installed())
            if p=='/api/list':return self.reply(overview())
            if p=='/api/config':return self.reply(dict(full=config(),db=str(DB)))
            if p in ('/api/suite','/api/history'):
                sid=params['id'][0];target=int(params['rev'][0]) if params.get('rev') else None
                return self.reply(get(sid,target) if p.endswith('suite') else history(sid))
            self.reply({'error':'Not found'},404)
        except (TypeError,AttributeError,KeyError,ValueError,IndexError,OverflowError,RecursionError) as e:self.reply({'error':str(e)},400)
        except Exception:self.reply({'error':'Local storage error'},500)
    do_GET=do_POST=dispatch
def main():
    init()
    try:server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    except OSError:
        if '--open' in sys.argv and json.load(urllib.request.urlopen(ORIGIN+'/api/health',timeout=2)).get('service')=='evaldesk-community-1':
            webbrowser.open(ORIGIN);return
        raise
    if '--open' in sys.argv:threading.Timer(.25,webbrowser.open,args=(ORIGIN,)).start()
    assessment.install()
    print('EvalDesk - '+ORIGIN+'   Press Ctrl+C to stop.',flush=True)
    with server:server.serve_forever()
if __name__=='__main__':main()
