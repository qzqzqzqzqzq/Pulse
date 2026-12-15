import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import Pulse


class ChatTest(unittest.TestCase):
    def test_log_formats(self):
        events = []
        def add(kind, **p):
            events.append(dict(type=kind, timestamp=f'2026-01-01T12:00:{len(events):02d}Z', payload=p))
        def message(role, text, phase=None):
            add('response_item',type='message',role=role,phase=phase,
                content=[dict(type='input_text' if role=='user' else 'output_text', text=text)])
        def request(total):
            add('event_msg',type='token_count',info=dict(total_token_usage=dict(total_tokens=total),
                last_token_usage=dict(input_tokens=20,cached_input_tokens=8,output_tokens=3)))

        add('session_meta',id='example')
        add('event_msg',type='task_started',turn_id='a')
        message('user','# AGENTS.md instructions for private')
        message('user','<environment_context>private')
        message('developer','private')
        add('turn_context',model='test',turn_id='a')
        message('user','# Files pasted by the user:\n## test.txt: C:/private/test.txt\n## My request:\n你好')
        add('event_msg',type='user_message',message='你好')
        message('assistant','检查中','commentary')
        add('response_item',type='function_call_output',output='private')
        add('response_item',type='reasoning',summary='private')
        request(23)
        request(23)
        message('assistant','**完成**','final_answer')
        request(46)
        add('event_msg',type='task_complete',duration_ms=12000,last_agent_message='**完成**')
        add('event_msg',type='task_started',turn_id='b')
        add('turn_context',model='test',turn_id='b')
        add('event_msg',type='user_message',message='继续')
        request(69)
        add('event_msg',type='turn_aborted')
        raw=b''.join(json.dumps(e).encode()+b'\n' for e in events)
        with tempfile.TemporaryDirectory(dir='.') as folder, patch.object(Pulse,'cache',{}):
            for suffix in ('.jsonl','.jsonl.zst'):
                Pulse.cache.clear()
                path=Path(folder)/('fixture'+suffix)
                path.write_bytes(Pulse.zstd.compress(raw) if suffix.endswith('zst') else raw)
                _,rows,errors=Pulse.readlog(path)
                self.assertEqual((errors,len(rows)),(0,3))
                a,b=Pulse.conversation('example')
                self.assertNotIn('private',str([a,b]))
                self.assertEqual(a['rows'],rows[:2])
                self.assertEqual(b['rows'],rows[2:])
                self.assertEqual(b['state'],'已中止')
                self.assertEqual([u['text'] for u in a['users']],['你好'])
                self.assertEqual(a['users'][0]['files'],['test.txt'])
                self.assertEqual(a['notes'],['检查中'])
                self.assertEqual(a['body'][0]['children'][0]['type'],'strong')
                self.assertNotIn('你好',str(Pulse.cache))
                with self.assertRaises(FileNotFoundError):
                    Pulse.conversation(str(path))


if __name__ == '__main__':
    unittest.main()
