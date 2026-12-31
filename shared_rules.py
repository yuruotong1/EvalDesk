"""Workspace rules. Each plan revision embeds only its linked rule definitions."""
import re
import core
from core import check, text, uid, nodes

def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS shared_rules(id TEXT PRIMARY KEY,name TEXT,body TEXT,revision INTEGER)')

def definitions(db):
    return {r['id']:dict(r) for r in db.execute('SELECT * FROM shared_rules ORDER BY name COLLATE NOCASE')}

def targets(plan):
    yield plan['settings'],'All questions'
    for node in nodes(plan['groups']):yield node,node['name']
    for question in plan['questions']:yield question,question['id']

def refs(target):
    ids=target.get('ruleIds',[])
    check(isinstance(ids,list) and all(isinstance(k,str) and re.fullmatch('[a-f0-9]{12}',k) for k in ids)
          and len(ids)==len(set(ids)),'Invalid or duplicate shared rule link.')
    return ids

def linked(plan):
    return list(dict.fromkeys(k for t,_ in targets(plan) for k in refs(t)))

def snapshot(db,plan):
    ids=linked(plan)
    if not ids:
        plan.pop('sharedRules',None)
        return
    library=definitions(db)
    check(all(k in library for k in ids),'A shared rule was removed. Refresh and select rules again.')
    plan['sharedRules']={k:library[k] for k in ids}

def create(db,name,body):
    key=uid()
    db.execute('INSERT INTO shared_rules VALUES (?,?,?,1)',(key,name,body))
    return key

def restore(db,plan):
    # Never overwrite a workspace rule while restoring or importing a plan.
    library=definitions(db)
    saved=plan.get('sharedRules',{})
    check(isinstance(saved,dict),'Invalid shared rules.')
    mapping={}
    names={v['name'].casefold() for v in library.values()}
    for k in linked(plan):
        rule=saved.get(k)
        check(isinstance(rule,dict),'The plan is missing a linked rule definition.')
        name=text(rule.get('name'),80).strip()
        body=text(rule.get('body'),6000).strip()
        match=library.get(k)
        if match and (match['name'],match['body'])==(name,body):continue
        copy=name
        n=2
        while copy.casefold() in names:
            copy=name[:64]+' ('+str(n)+')'
            n+=1
        names.add(copy.casefold())
        mapping[k]=create(db,copy,body)
    for target,_ in targets(plan):
        if 'ruleIds' in target:target['ruleIds']=[mapping.get(k,k) for k in refs(target)]
    return plan

def plans(db):
    for row in db.execute('SELECT * FROM history WHERE rev IN (SELECT MAX(rev) FROM history GROUP BY sid) AND removed=0'):
        yield core.unpack(row)

def catalog():
    with core.connect() as db:
        library=definitions(db)
        for rule in library.values():rule['uses']=[]
        if library:
            for plan in plans(db):
                for target,label in targets(plan):
                    for k in refs(target):
                        library[k]['uses'].append(dict(plan=plan['name'],sid=plan['id'],scope=label))
        return list(library.values())

def change(req):
    with core.connect(True) as db:
        action=req['action']
        check(action in ('add','edit','delete'),'Invalid shared rule operation.')
        key=req.get('id')
        library=definitions(db)
        affected=[]
        if action!='add':
            check(key in library and req.get('revision')==library[key]['revision'],'Rule changed. Refresh before editing.')
            affected=[p for p in plans(db) if key in p.get('sharedRules',{})]
        if action=='delete':
            check(not affected,'Unlink this rule from its plans before deleting it.')
            db.execute('DELETE FROM shared_rules WHERE id=?',(key,))
            return dict(message='Rule deleted')
        name=text(req.get('name'),80).strip()
        body=text(req.get('body'),6000).strip()
        check(not any(v['name'].casefold()==name.casefold() and (action=='add' or k!=key)
                      for k,v in library.items()),'Choose a unique rule name.')
        if action=='add':
            return dict(id=create(db,name,body),message='Rule created')
        db.execute('UPDATE shared_rules SET name=?,body=?,revision=revision+1 WHERE id=?',(name,body,key))
        for plan in affected:
            core.save(db,plan,'EvalDesk','Updated shared rule · '+name)
        return dict(id=key,message='Rule saved · '+str(len(affected))+' plans updated')

def for_question(plan,q):
    """Deduplicate by rule ID while retaining the criteria each rule applies to."""
    if not plan.get('sharedRules'):return []
    scopes={}
    for target in (plan['settings'],q):
        for key in refs(target):scopes[key]=[]
    def visit(items,inherited):
        for n in items:
            keys=inherited+refs(n)
            if n['id'] in q['criteria']:
                for k in dict.fromkeys(keys):
                    if k not in scopes:scopes[k]=[n['id']]
                    elif scopes[k]:scopes[k].append(n['id'])
            if 'items' in n:visit(n['items'],keys)
    visit(plan['groups'],[])
    return [dict(name=plan['sharedRules'][k]['name'],requirement=plan['sharedRules'][k]['body'],
                 applies_to=ids or 'whole question') for k,ids in scopes.items()]
