#!/usr/bin/env python3
# Prints JSON about the live sessions of the "claude remote-control" server of one folder,
# started by rc.sh in tmux.
#
#   rc-info.py FOLDER
#
# Called directly, not through rc.sh: wsl.exe -d Ubuntu -e /home/dima/projects/claude-remote-control-manager/rc-info.py FOLDER
#
#   Level 1: session of this server, by its title from the server window;
#            repeated titles get a number, like "Title (2)"
#   Level 2: plugins, skills, connectors, hooks, CLAUDE.md of the session.
#            Each list holds what is available; what was used is marked "✅" and listed first.
#
# How sessions are found: see CLAUDE.md.

import glob
import json
import os
import re
import subprocess
import sys

HOME = os.path.expanduser('~')
TMUX_SOCKET = 'rc'                                            # same socket as in rc.sh
SESSION_FILES = os.path.join(HOME, '.claude', 'sessions')     # <pid>.json of each running claude
SESSION_LOGS = os.path.join(HOME, '.claude', 'projects')      # <folder>/<session id>.jsonl
PROJECTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # project folders are one level above the scripts folder
USER_SETTINGS = os.path.join(HOME, '.claude', 'settings.json')
PERSONAL_SKILLS = os.path.join(HOME, '.claude', 'skills')      # <skill>/SKILL.md of the user
INSTALLED_PLUGINS = os.path.join(HOME, '.claude', 'plugins', 'installed_plugins.json')

USED = ' ✅'
FAILED = ' (ошибка)'
NEED_LOGIN = ' (нужен вход)'
REPEAT = ' ({})'               # added to a repeated session title, {} is its number

# In the server window the session titles are the lines between these two
TITLES_START = 'Capacity:'
TITLES_END = 'Continue coding'


def tmux_servers():
    """Folder name -> pid of the process in its tmux pane (the remote-control server)."""
    result = subprocess.run(['tmux', '-L', TMUX_SOCKET, 'list-panes', '-a',
                             '-F', '#{session_name} #{pane_pid}'], capture_output=True, text=True)
    servers = {}
    for line in result.stdout.splitlines():
        folder, pid = line.rsplit(' ', 1)
        servers[folder] = pid
    return servers


def child_processes(pid):
    result = subprocess.run(['pgrep', '-P', pid], capture_output=True, text=True)
    return result.stdout.split()


def read_session_file(pid):
    path = os.path.join(SESSION_FILES, pid + '.json')
    if not os.path.exists(path):
        return None
    return json.load(open(path))


def log_records(path):
    """Records of a session log; an unfinished line (the log is being written) is skipped."""
    for line in open(path, encoding='utf-8'):
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def find_session_log(session_id):
    """A resumed session can have logs in two folders; the last changed one is current."""
    found = glob.glob(os.path.join(SESSION_LOGS, '*', session_id + '.jsonl'))
    return max(found, key=os.path.getmtime) if found else None


def tmux_session_name(folder):
    """Same as session() in rc.sh: tmux does not allow "." and ":" in session names."""
    return folder.replace('.', '_').replace(':', '_')


def titles_in_server_window(folder):
    """Session titles from the server window text, top to bottom."""
    result = subprocess.run(['tmux', '-L', TMUX_SOCKET, 'capture-pane', '-p', '-t', f'={tmux_session_name(folder)}:'],
                            capture_output=True, text=True)
    titles, inside = [], False
    for line in result.stdout.splitlines():
        if TITLES_START in line:
            inside = True
        elif line.startswith(TITLES_END):
            break
        elif inside and line.strip():
            titles.append(line.strip())
    return titles


def configured_hooks(folder):
    """Hooks from user settings and folder settings, as pairs ("Event:matcher", "command")."""
    files = [USER_SETTINGS,
             os.path.join(PROJECTS, folder, '.claude', 'settings.json'),
             os.path.join(PROJECTS, folder, '.claude', 'settings.local.json')]
    lines = []
    for path in files:
        if not os.path.exists(path):
            continue
        for event, groups in json.load(open(path)).get('hooks', {}).items():
            for group in groups:
                matcher = group.get('matcher')
                name = event + (':' + matcher if matcher else '')
                for hook in group.get('hooks', []):
                    lines.append((name, hook.get('command', hook.get('type'))))
    return lines


def skill_names_in_files(paths):
    """Values of "name:" (with or without quotes) in the SKILL.md files; a file without it is skipped."""
    found = (re.search(r'^name:\s*["\']?([^"\'\s]+)', open(path, encoding='utf-8').read(), re.M) for path in paths)
    return {match.group(1) for match in found if match}


def personal_skill_names():
    """Names of the user's own skills, from ~/.claude/skills/<skill>/SKILL.md."""
    return skill_names_in_files(glob.glob(os.path.join(PERSONAL_SKILLS, '*', 'SKILL.md')))


def enabled_plugins():
    """Enabled plugins: plugin name -> full names of its skills ("plugin:skill")."""
    enabled = json.load(open(USER_SETTINGS)).get('enabledPlugins', {})
    installed = json.load(open(INSTALLED_PLUGINS)).get('plugins', {}) if os.path.exists(INSTALLED_PLUGINS) else {}
    plugins = {}
    for key, is_on in enabled.items():
        if not is_on or key not in installed:
            continue
        folder = installed[key][0]['installPath']
        name = json.load(open(os.path.join(folder, '.claude-plugin', 'plugin.json')))['name']
        files = glob.glob(os.path.join(folder, 'skills', '**', 'SKILL.md'), recursive=True)
        plugins[name] = {name + ':' + skill for skill in skill_names_in_files(files)}
    return plugins


def connector_of_tool(tool):
    """Tool mcp__claude_ai_Gmail__search belongs to connector "claude.ai Gmail"."""
    if not tool.startswith('mcp__'):
        return None
    name = tool.split('__')[1]
    if name.startswith('claude_ai_'):
        name = 'claude.ai ' + name[len('claude_ai_'):].replace('_', ' ')
    return name


def connector_key(name):
    """Both sources write the same connector differently; the key is the same for both."""
    return re.sub(r'\W', '_', name).lower()


def merge_connectors(*groups):
    """Connector names from all sources, each connector once."""
    return list({connector_key(name): name for group in groups for name in group}.values())


def used_first(lines):
    """Lines in alphabetical order, the ones marked as used first."""
    return sorted(sorted(lines), key=lambda line: not line.endswith(USED))


def mark_used(available, used):
    """Available items, with used ones marked; used items missing from the available list are added.
    Used items come first, each group in alphabetical order."""
    return used_first([item + USED if item in used else item for item in set(available) | set(used)])


def belongs_to_hook(fired_name, configured_name):
    """A fired name like "SessionStart:startup" belongs to the configured hook "SessionStart"."""
    return fired_name == configured_name or fired_name.startswith(configured_name + ':')


def hook_lines(configured, fired, failed):
    """Configured hooks, marked if they fired or failed; fired hooks not in settings are added."""
    lines = []
    for name, command in configured:
        line = f"{name} → {command}"
        if any(belongs_to_hook(f, name) for f in failed):
            line += FAILED
        elif any(belongs_to_hook(f, name) for f in fired):
            line += USED
        lines.append(line)
    known = [name for name, _ in configured]
    lines += [f + USED for f in fired if not any(belongs_to_hook(f, k) for k in known)]
    lines += [f + FAILED for f in failed if not any(belongs_to_hook(f, k) for k in known)]
    return used_first(lines)


def plugin_skills(name, skill_names, available, used):
    """Skills of one plugin that the session has, with the plugin name cut off, used ones marked."""
    prefix = name + ':'
    mine = [skill for skill in available if skill in skill_names]
    return mark_used([skill.removeprefix(prefix) for skill in mine],
                     [skill.removeprefix(prefix) for skill in mine if skill in used])


def plugin_tree(plugins, available, used):
    """Plugin -> its skills; a plugin is marked as used if any of its skills was used."""
    names = mark_used(sorted(plugins), [name for name, skill_names in plugins.items() if skill_names & used])
    return {name: plugin_skills(name.removesuffix(USED), plugins[name.removesuffix(USED)], available, used)
            for name in names}


def is_used(line):
    return line.endswith(USED)


def ratio(used, total):
    """" (used/total)" for a section."""
    return f" ({used}/{total})"


def ratio_of_lines(lines):
    """Ratio of a section whose items are lines; used ones end with the mark."""
    return ratio(sum(map(is_used, lines)), len(lines))


def count_in_titles(plugin_skills_by_name):
    """Plugin titles with their own count of skills."""
    return {name + ratio_of_lines(skills): skills for name, skills in plugin_skills_by_name.items()}


def plugin_section_title(plugin_skills_by_name):
    """Title of the plugins section: each plugin is one item, used if any of its skills is used."""
    return 'Плагины' + ratio_of_lines(list(plugin_skills_by_name))


def skill_section(skill_lines, personal):
    """Personal skills stand directly in the section (as nodes without children, a JSON array
    cannot mix strings and nodes); the other skills are nested in "Встроенные".
    The section counts its personal skills and the "Встроенные" subsection as one item, used if any skill in it is used."""
    mine = [line for line in skill_lines if line.removesuffix(USED) in personal]
    built_in = [line for line in skill_lines if line not in mine]
    content = {line: {} for line in mine}
    content['Встроенные' + ratio_of_lines(built_in)] = built_in
    used = sum(map(is_used, mine)) + any(map(is_used, built_in))
    return {'Скиллы' + ratio(used, len(mine) + 1): content}


def read_session_log(path, hooks, plugins):
    """Collects from the log what was available and what was used."""
    skills, server_names, tool_connectors, need_login, failed, claude_md = set(), set(), set(), set(), set(), []
    model = ''
    skills_used, connectors_used, hooks_fired, hook_errors = set(), set(), set(), set()

    for record in log_records(path):
        info = record.get('attachment') or {}
        kind = info.get('type')

        if kind == 'model':
            model = info.get('identity', {}).get('modelId', model)
        elif kind == 'skill_listing':
            skills |= set(re.findall(r'^- (\S+?): ', info['content'], re.M))
        elif kind == 'mcp_instructions_delta':
            server_names |= set(info.get('addedNames', []))
        elif kind in ('deferred_tools_delta', 'deferred_tools_record'):
            tool_connectors |= {connector_of_tool(t) for t in info.get('addedNames', []) if connector_of_tool(t)}
            need_login |= {s if isinstance(s, str) else s['name'] for s in info.get('needsAuthMcpServers', [])}
            failed |= {s if isinstance(s, str) else f"{s['name']} ({s.get('errorCode', '')})"
                       for s in info.get('failedMcpServers', [])}
        elif kind == 'instructions':
            claude_md += [f['path'] for f in info['files'] if f['path'] not in claude_md]
        elif kind == 'nested_memory' and info['path'] not in claude_md:
            claude_md.append(info['path'])
        elif kind == 'hook_success':
            hooks_fired.add(info['hookName'])
        elif kind == 'hook_non_blocking_error':
            hook_errors.add(info['hookName'])

        if record.get('type') == 'assistant':
            for part in record['message'].get('content', []):
                if part.get('type') != 'tool_use':
                    continue
                if part['name'] == 'Skill':
                    skills_used.add(part['input'].get('skill', '?'))
                if connector_of_tool(part['name']):
                    connectors_used.add(connector_of_tool(part['name']))

    connectors = merge_connectors(tool_connectors, server_names)
    used_keys = {connector_key(name) for name in connectors_used}
    connector_lines = mark_used(sorted(connectors), [name for name in connectors if connector_key(name) in used_keys])
    connector_lines += [name + NEED_LOGIN for name in sorted(need_login)]
    connector_lines += [name + FAILED for name in sorted(failed)]

    plugin_skill_names = set().union(*plugins.values())
    other_skills = skills - plugin_skill_names
    other_used = skills_used - plugin_skill_names

    plugin_skills_by_name = plugin_tree(plugins, skills, skills_used)
    skill_lines = mark_used(sorted(other_skills), sorted(other_used))
    hook_list = hook_lines(hooks, sorted(hooks_fired), sorted(hook_errors))

    return model, {
        plugin_section_title(plugin_skills_by_name): count_in_titles(plugin_skills_by_name),
        **skill_section(skill_lines, personal_skill_names()),
        'Коннекторы' + ratio_of_lines(connector_lines): connector_lines,
        'Хуки' + ratio_of_lines(hook_list): hook_list,
        'CLAUDE.md': claude_md,
    }


def has_human_message(log):
    """True if a person has written at least one message in the session.
    Service sessions that the server keeps ready for the next connection have none."""
    for record in log_records(log):
        if record.get('type') == 'user' and not record.get('isMeta'):
            content = record['message']['content']
            if isinstance(content, str) or any(part.get('type') == 'text' for part in content):
                return True
    return False


def unique_title(title, taken):
    """Title, or "Title (2)", "Title (3)"... if it is already taken."""
    result, number = title, 2
    while result in taken:
        result = title + REPEAT.format(number)
        number += 1
    return result


def session_title(title, model):
    """Title with the model after it, like "Title (claude-opus-5-5)"."""
    return f"{title} ({model})"


def describe_session(log, folder):
    return read_session_log(log, configured_hooks(folder), enabled_plugins())


def describe_folder(folder):
    server_pid = tmux_servers().get(tmux_session_name(folder))
    if not server_pid:
        sys.exit(f'server is not running: {folder}')
    running = [read_session_file(pid) for pid in child_processes(server_pid)]
    running = sorted([s for s in running if s], key=lambda s: s['startedAt'])

    titles = titles_in_server_window(folder)
    if len(titles) != len(running):
        titles = [s['name'] for s in running]

    return describe_sessions(folder, [(s['sessionId'], title) for s, title in zip(running, titles)])


def describe_sessions(folder, sessions):
    """Tree of the sessions, given as pairs (session id, title) in the order of their start.
    rc-api.py calls it too."""
    result, titles_taken = {}, []
    for session_id, title in sessions:
        log = find_session_log(session_id)
        if log and has_human_message(log):
            model, details = describe_session(log, folder)
            unique = unique_title(title, titles_taken)
            titles_taken.append(unique)
            result[session_title(unique, model)] = details
    return result


if __name__ == '__main__':
    print(json.dumps(describe_folder(sys.argv[1]), ensure_ascii=False, indent=2))
