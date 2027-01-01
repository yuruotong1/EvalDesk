"""One-way distribution of saved canvas instructions to local agent directories."""
import re

import catalog
import core
from core import check


def bindings(db, key):
    return {r['target']: r for r in db.execute('SELECT * FROM skill_sync WHERE skill=?', (key,))}


def check_id(name):
    check(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) and len(name) <= 64
          and not re.fullmatch(r'con|prn|aux|nul|com[1-9]|lpt[1-9]', name),
          'Choose a valid skill ID before syncing.')


def check_name(body, links):
    if links:
        name = catalog.metadata(catalog.decode(body), 'name')
        check_id(name)
        check(all(row['name'] == name for row in links.values()),
              'Stop syncing before changing the skill ID. You can still change the title.')


def safe_path(path):
    try:
        check(not path.is_symlink() and path.resolve() == path,
              'Sync requires a regular folder and file without symbolic links.')
    except RuntimeError as error:
        raise ValueError('Check the symbolic links in this folder.') from error


def read_copy(path):
    safe_path(path)
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    return catalog.read_file(path, 120000)


def backup(target, name, data):
    folder = core.HOME.resolve() / 'skill-backups'
    safe_path(folder)
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / f'{target}-{name}-{core.uid()}.md'
    core.atomic(path, data, create=True)
    return str(path)


def destination(target, name, enabled):
    _, label, directory = catalog.AGENTS[target]
    return dict(id=target, label=label, path=f'~/{directory}/skills/{name}/SKILL.md', enabled=enabled)


def inspect_target(db, key, name, target, body, digest, link, publish, confirmed):
    """Read current state and optionally write this target. Never take over another binding."""
    path = catalog.agent_root(target) / name / catalog.MAIN
    result = destination(target, name, link is not None)
    owner = db.execute('SELECT skill FROM skill_sync WHERE target=? AND name=?',
                       (target, name)).fetchone()
    if owner and owner['skill'] != key:
        return dict(result, state='blocked', message='Linked to another canvas. Choose a different skill ID.')
    try:
        current = read_copy(path)
        actual = catalog.digest(current) if current is not None else None
        conflict = current is not None and actual != digest and (not link or link['digest'] != actual)
        if conflict and (not publish or confirmed != actual):
            return dict(result, state='conflict', localDigest=actual,
                        message='Changed locally' if link else 'Different local file')
        if not publish:
            if actual == digest:
                return dict(result, state='synced' if link else 'identical')
            return dict(result, state='pending' if link else 'ready')
        if actual != digest:
            if conflict:
                result['backup'] = backup(target, name, current)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

            def verify():
                check(read_copy(path) == current, 'The local file just changed. Check again.')

            core.atomic(path, body, create=current is None, verify=verify)
        if not link or link['digest'] != digest:
            db.execute('''INSERT INTO skill_sync(skill,target,name,digest) VALUES(?,?,?,?)
                          ON CONFLICT(skill,target) DO UPDATE SET digest=excluded.digest''',
                       (key, target, name, digest))
        return dict(result, enabled=True, state='synced')
    except ValueError as error:
        return dict(result, state='error', message=str(error))
    except OSError:
        return dict(result, state='error', message='Check the folder, disk space and write permissions.')


def selection(settings, links):
    ids, previous = settings.get('targets'), settings.get('previous')
    check(isinstance(ids, list) and all(isinstance(t, str) and t in catalog.AGENTS for t in ids)
          and len(set(ids)) == len(ids), 'Choose valid sync destinations.')
    check(isinstance(previous, list) and all(isinstance(t, str) for t in previous)
          and set(previous) == set(links), 'Sync settings changed. Close and reopen Sync.')
    replace = settings.get('replace', {})
    check(isinstance(replace, dict) and all(t in ids and isinstance(v, str)
          and re.fullmatch('[a-f0-9]{64}', v) for t, v in replace.items()), 'Invalid replacement.')
    return set(ids), replace


def run(db, key, body, links, *, publish=False, settings=None):
    """Automatic saves only visit linked agents. The settings dialog can inspect all agents."""
    if not links and settings is None:
        return []
    selected, replace = set(links), {}
    if settings is not None and publish:
        selected, replace = selection(settings, links)
        for target in set(links) - selected:
            db.execute('DELETE FROM skill_sync WHERE skill=? AND target=?', (key, target))
            del links[target]
        if not selected:
            return []
    # A manual edit to the canvas file must not redirect existing links or lock the editor.
    name = catalog.metadata(catalog.decode(body), 'name')
    if any(row['name'] != name for row in links.values()):
        return [dict(destination(t, row['name'], True), state='error',
                     message='The skill ID changed on disk. Stop sync before choosing new destinations.')
                for t, row in links.items()]
    check_id(name)
    digest = catalog.digest(body)
    return [inspect_target(db, key, name, target, body, digest, links.get(target),
                           publish and target in selected, replace.get(target))
            for target in catalog.AGENTS if settings is not None or target in links]
