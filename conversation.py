"""Read only public chat messages. Never persist transcript content."""
import re
from datetime import datetime
import mistune

markdown = mistune.create_markdown(renderer='ast', plugins=['table', 'strikethrough'])
IMAGE = re.compile(r'data:image/(?:png|jpeg|webp|gif);base64,', re.I)
CONTEXT = ('# AGENTS.md instructions for ', '<environment_context>', '<permissions instructions>',
           '<turn_aborted>', '<subagent_notification>', '<skill>', '<app-context>',
           '<collaboration_mode>', '<user_instructions>', '<local-command-caveat>', '<skill_instructions>', '<developer_instructions>',
           '<context_summary>', '<interrupted_turn>', '<request_interrupt>', '<user_action>')


def user_text(text):
    text = text.strip()
    if text.startswith(CONTEXT) or re.fullmatch(r'</?image(?: [^>]*)?>', text):
        return ''
    if text.startswith(('# Files mentioned by the user:', '# Files pasted by the user:', '# Context from my IDE setup:', '## My request')):
        match = re.search(r'^## My request(?: for Codex)?:\s*', text, re.M)
        if match:
            return text[match.end():].strip()
    return text


def timestamp(e):
    return int(datetime.fromisoformat(e['timestamp']).timestamp() * 1000)


class Transcript:
    def __init__(self):
        self.turns = []
        self.turn = None
        self.image_budget = 24 * 1024 * 1024

    def start(self, e):
        self.turn = dict(id=e['payload'].get('turn_id'), start=timestamp(e), end=None,
                         duration=None, users=[], notes=[], answer='', rows=[], state='')
        self.turns.append(self.turn)

    def feed(self, e, row=None):
        a = e['payload']
        typ = a.get('type')
        if e['type'] == 'event_msg' and typ == 'task_started':
            self.start(e)
            return
        if e['type'] == 'turn_context':
            tid = a.get('turn_id')
            if not self.turn or (tid and self.turn['id'] and self.turn['id'] != tid):
                self.start(e)
            elif tid:
                self.turn['id'] = tid
            return
        if row:
            if not self.turn:
                self.start(e)
            self.turn['rows'].append(row)
            return
        if e['type'] == 'event_msg' and typ in ('task_complete', 'turn_aborted'):
            t = self.turn
            if t:
                t['end'] = timestamp(e)
                t['duration'] = a.get('duration_ms')
                t['state'] = '已中止' if typ == 'turn_aborted' else ''
                if not t['answer'] and a.get('last_agent_message'):
                    t['answer'] = a['last_agent_message']
            self.turn = None
            return
        if e['type'] == 'response_item' and typ == 'message':
            role = a.get('role')
            if role not in ('user', 'assistant'):
                return
            blocks = a.get('content') or []
            parts = [b['text'] for b in blocks if b.get('type') in ('input_text','output_text','text')
                     and b.get('text')]
            if role == 'user':
                parts = [user_text(part) for part in parts]
            text = '\n'.join(filter(None, parts))
        elif e['type'] == 'event_msg' and typ in ('user_message','agent_message'):
            role = 'user' if typ == 'user_message' else 'assistant'
            blocks = []
            text = a.get('message') or ''
            if role == 'user':
                text = user_text(text)
        else:
            return
        if role == 'user':
            images = []
            for b in blocks:
                url = b.get('image_url')
                if b.get('type') == 'input_image' and isinstance(url,str) and IMAGE.match(url):
                    if len(url) <= self.image_budget:
                        self.image_budget -= len(url)
                        images.append(url)
                    else:
                        images.append(None)
            files = []
            for block in blocks:
                value = block.get('text','').strip()
                if value.startswith(('# Files pasted by the user:', '# Files mentioned by the user:')):
                    header = value.split('## My request', 1)[0]
                    for entry in re.findall(r'^## (.+)$', header, re.M):
                        name = re.split(r'[\\/]', entry)[-1].strip()
                        if name and not (images and name.lower().endswith(('.png','.jpg','.jpeg','.webp','.gif'))):
                            files.append(name[:90])
            if not text and not images and not files:
                return
            if not self.turn or (not self.turn['id'] and self.turn['answer']):
                self.start(e)
            users = self.turn['users']
            if users and users[-1]['text'] == text and users[-1]['source'] != e['type']:
                if files:
                    users[-1]['files'] = files
                if images:
                    users[-1]['images'] = images
            else:
                users.append(dict(text=text, images=images, files=files, source=e['type']))
        elif self.turn and text and a.get('phase') in (None, 'commentary', 'final_answer'):
            t = self.turn
            if text == t['answer'] or (t['notes'] and text == t['notes'][-1]):
                return
            if a.get('phase') == 'commentary':
                t['notes'].append(text)
            else:
                if t['answer']:
                    t['notes'].append(t['answer'])
                t['answer'] = text

    def finish(self):
        for t in self.turns:
            if not (t['users'] or t['rows'] or t['answer']):
                continue
            try:
                t['body'] = markdown(t['answer'])
            except (RecursionError, ValueError):
                t['body'] = [{'type':'text', 'raw':t['answer']}]
            yield t
